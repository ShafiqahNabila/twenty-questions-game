import hashlib
import logging
import uuid
from contextlib import asynccontextmanager
import socket
import threading
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from twenty import accounts, db, mailer, rules
from twenty.game import Busy, Store, fresh_state
from twenty.llm import HostUnavailable, test_key
from twenty.settings import (DEFAULT_MODEL, FROZEN, PRACTICE_MODEL, ROOT, is_configured, is_practice, mask,
                             model_name, save_settings, setting)

log = logging.getLogger("twenty.api")
COOKIE = "tq_session"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}
DEFAULT_PORT = 8401
DIST = ROOT / "frontend_dist" if FROZEN else ROOT / "frontend" / ".output" / "public"



@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    yield


app = FastAPI(title="Twenty Questions", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
store = Store(load=accounts.load_game, save=accounts.save_game)
tested_keys: set[str] = set()
tested_lock = threading.Lock()


def hostname(value: str) -> str:
    try:
        return (urlsplit(value if "//" in value else "//" + value).hostname or "").lower()
    except ValueError:
        return ""


@app.middleware("http")
async def protect(request: Request, call_next):
    if hostname(request.headers.get("host", "")) not in LOCAL_HOSTS:
        return JSONResponse({"detail": "This game only answers on this computer."}, status_code=403)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin", "")
        if not origin or hostname(origin) not in LOCAL_HOSTS:
            return JSONResponse({"detail": "Requests must come from the game's own page."}, status_code=403)
    if request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "Requests must come from the game's own page."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.exception_handler(accounts.AccountError)
def account_error(_: Request, error: accounts.AccountError):
    return JSONResponse({"detail": error.message}, status_code=error.status)


@app.exception_handler(rules.BadMove)
def bad_move(_: Request, error: rules.BadMove):
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(Busy)
def busy(_: Request, error: Busy):
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(HostUnavailable)
def host_unavailable(_: Request, error: HostUnavailable):
    code = "key_rejected" if error.reason == "key" else error.reason
    return JSONResponse({"detail": str(error), "code": code}, status_code=503)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, error: RequestValidationError):
    first = error.errors()[0] if error.errors() else {}
    field = ".".join(str(part) for part in first.get("loc", [])[1:]) or "request"
    return JSONResponse({"detail": f"Check {field}: {first.get('msg', 'invalid value')}."}, status_code=422)


class RegisterBody(BaseModel):
    email: str = Field(max_length=254)
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)


class LoginBody(BaseModel):
    identity: str = Field(max_length=254)
    password: str = Field(max_length=256)


class EmailBody(BaseModel):
    email: str = Field(max_length=254)


class ResetBody(BaseModel):
    token: str = Field(max_length=200)
    password: str = Field(max_length=256)


class UsernameBody(BaseModel):
    username: str = Field(max_length=64)


class PasswordBody(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


class ConfirmBody(BaseModel):
    password: str = Field(max_length=256)


class TextBody(BaseModel):
    text: str = Field(max_length=1000)


class KeyBody(BaseModel):
    api_key: str = Field(default="", max_length=400)
    model: str = Field(default="", max_length=80)


class MailBody(BaseModel):
    email: str = Field(default="", max_length=254)
    app_password: str = Field(default="", max_length=200)
    smtp_host: str = Field(default="", max_length=200)
    smtp_port: int | None = Field(default=None, ge=1, le=65535)


class SaveBody(KeyBody, MailBody):
    skip_email: bool = False


def set_session(response: Response, token: str) -> None:
    response.set_cookie(COOKIE, token, max_age=accounts.SESSION_DAYS * 86400, httponly=True, samesite="lax",
                        secure=False, path="/")


def current_player(request: Request) -> int:
    player_id = accounts.player_for(request.cookies.get(COOKIE))
    if player_id is None:
        raise HTTPException(401, "Please sign in.")
    return player_id


def need_setup() -> None:
    if not is_configured():
        raise HTTPException(428, "Add your OpenAI key in Settings first.")


def local_only(request: Request) -> None:
    client = request.client.host if request.client else ""
    if client not in ("127.0.0.1", "::1", "localhost"):
        raise HTTPException(403, "Settings can only be changed on this computer.")


def page_address(request: Request) -> str:
    origin = request.headers.get("origin", "")
    if origin and hostname(origin) in LOCAL_HOSTS:
        return origin.rstrip("/")
    return str(request.base_url).rstrip("/")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/register", status_code=201)
def register(body: RegisterBody, response: Response):
    player, token = accounts.register(body.email, body.username, body.password)
    set_session(response, token)
    return player


@app.post("/api/auth/login")
def login(body: LoginBody, response: Response):
    player, token = accounts.login(body.identity, body.password)
    set_session(response, token)
    return player


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    accounts.logout(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/")
    return {"message": "Signed out."}


@app.post("/api/auth/forgot")
def forgot(body: EmailBody, request: Request):
    if not mailer.mail_enabled():
        raise HTTPException(409, "Password reset is off. Add an email in Settings.")
    found = accounts.request_reset(body.email)
    if found:
        token, email = found
        link = f"{page_address(request)}/auth/reset-password?token={token}"
        try:
            mailer.send(email, "Reset your Twenty Questions password",
                        f"Open this link within {accounts.RESET_MINUTES} minutes to choose a new password:\n\n{link}\n\n"
                        "If you did not ask for this, ignore this email.")
        except mailer.MailError as error:
            log.warning("Reset mail failed: %s", error)
            raise HTTPException(502, "The reset email could not be sent. Check the email settings.")
    return {"message": "If that email has an account, a reset link is on its way."}


@app.post("/api/auth/reset")
def reset(body: ResetBody):
    accounts.reset_password(body.token, body.password)
    return {"message": "Password changed. You can sign in now."}


@app.get("/api/me")
def me(player_id: int = Depends(current_player)):
    return accounts.me(player_id)


@app.get("/api/me/games")
def my_games(limit: int = 5, player_id: int = Depends(current_player)):
    return accounts.recent_games(player_id, limit)


@app.post("/api/me/username")
def change_username(body: UsernameBody, player_id: int = Depends(current_player)):
    return accounts.change_username(player_id, body.username)


@app.post("/api/me/password")
def change_password(body: PasswordBody, request: Request, player_id: int = Depends(current_player)):
    accounts.change_password(player_id, body.current_password, body.new_password, request.cookies.get(COOKIE))
    return {"message": "Password changed."}


@app.post("/api/me/delete")
def delete_me(body: ConfirmBody, response: Response, player_id: int = Depends(current_player)):
    accounts.delete_account(player_id, body.password)
    response.delete_cookie(COOKIE, path="/")
    return {"message": "Account deleted."}


def owned(game_id: str, player_id: int) -> str:
    if not accounts.owns(player_id, game_id):
        raise HTTPException(404, "Game not found.")
    return game_id


@app.post("/api/games", status_code=201)
def new_game(player_id: int = Depends(current_player)):
    need_setup()
    game_id = uuid.uuid4().hex
    accounts.add_game(player_id, game_id, fresh_state(rules.pick_secret()))
    return store.view(game_id)


@app.get("/api/games/latest")
def latest(player_id: int = Depends(current_player)):
    game_id = accounts.latest_game(player_id)
    return store.view(game_id) if game_id else None


@app.get("/api/games/{game_id}")
def get_game(game_id: str, player_id: int = Depends(current_player)):
    return store.view(owned(game_id, player_id))


def move(game_id: str, player_id: int, turn: dict):
    need_setup()
    return store.play(owned(game_id, player_id), turn)


@app.post("/api/games/{game_id}/ask")
def ask(game_id: str, body: TextBody, player_id: int = Depends(current_player)):
    return move(game_id, player_id, {"action": "ask", "text": body.text})


@app.post("/api/games/{game_id}/guess")
def guess(game_id: str, body: TextBody, player_id: int = Depends(current_player)):
    return move(game_id, player_id, {"action": "guess", "text": body.text})


@app.post("/api/games/{game_id}/hint")
def hint(game_id: str, player_id: int = Depends(current_player)):
    return move(game_id, player_id, {"action": "hint"})


@app.get("/api/leaderboard")
def leaderboard(period: str = "all-time"):
    return accounts.leaderboard(period)


def key_mark(api_key: str, model: str) -> str:
    return hashlib.sha256(f"{model}\n{api_key}".encode()).hexdigest()


@app.get("/api/setup/status")
def setup_status():
    key = setting("OPENAI_API_KEY")
    config = mailer.mail_config()
    return {"configured": is_configured(), "practice": is_practice(), "key_masked": mask(key),
            "model": model_name(), "default_model": DEFAULT_MODEL, "mail_enabled": config is not None,
            "email": setting("SMTP_EMAIL") or None, "smtp_host": config["host"] if config else None,
            "smtp_port": config["port"] if config else None}


@app.post("/api/setup/test-key")
def setup_test_key(body: KeyBody, request: Request):
    local_only(request)
    model = body.model.strip() or model_name()
    api_key = body.api_key.strip() or setting("OPENAI_API_KEY")
    if model.lower() == PRACTICE_MODEL:
        return {"ok": True, "message": "Practice mode needs no key."}
    if not api_key:
        raise HTTPException(422, "Paste your OpenAI API key first.")
    try:
        test_key(api_key, model)
    except HostUnavailable as error:
        return JSONResponse({"ok": False, "detail": str(error)}, status_code=400)
    with tested_lock:
        tested_keys.add(key_mark(api_key, model))
    return {"ok": True, "message": "The key works."}


def mail_overrides(body: MailBody) -> dict:
    return {"email": body.email.strip(), "password": body.app_password, "host": body.smtp_host.strip(),
            "port": body.smtp_port}


@app.post("/api/setup/test-email")
def setup_test_email(body: MailBody, request: Request):
    local_only(request)
    config = mailer.mail_config(mail_overrides(body))
    if config is None:
        raise HTTPException(422, "Enter the email, the app password and (for other providers) the server.")
    try:
        mailer.send(config["email"], "Twenty Questions test email",
                    "Email works. Forgot password can now send reset links.", config)
    except mailer.MailError as error:
        return JSONResponse({"ok": False, "detail": str(error)}, status_code=400)
    return {"ok": True, "message": f"Test email sent to {config['email']}."}


@app.post("/api/setup/save")
def setup_save(body: SaveBody, request: Request):
    local_only(request)
    model = body.model.strip() or model_name()
    values: dict = {"OPENAI_MODEL": model}
    api_key = body.api_key.strip()
    if api_key:
        with tested_lock:
            if key_mark(api_key, model) not in tested_keys:
                raise HTTPException(409, "Press Test key first. Save and play unlocks when the test passes.")
        values["OPENAI_API_KEY"] = api_key
    elif not setting("OPENAI_API_KEY") and model.lower() != PRACTICE_MODEL:
        raise HTTPException(422, "An OpenAI API key is required.")
    if body.skip_email:
        values.update({"SMTP_EMAIL": "", "SMTP_PASSWORD": "", "SMTP_HOST": "", "SMTP_PORT": ""})
    elif body.email.strip():
        config = mailer.mail_config(mail_overrides(body))
        if config is None:
            raise HTTPException(422, "Enter the app password and, for other providers, the server and port.")
        values.update({"SMTP_EMAIL": config["email"], "SMTP_PASSWORD": config["password"],
                       "SMTP_HOST": config["host"], "SMTP_PORT": str(config["port"])})
    save_settings(values)
    return setup_status()


def page_file(path: str) -> Path | None:
    if not DIST.is_dir():
        return None
    base = DIST.resolve()
    target = (base / path).resolve()
    if target != base and base not in target.parents:
        return None
    if target.is_file():
        return target
    if (target / "index.html").is_file():
        return target / "index.html"
    for fallback in ("200.html", "index.html"):
        if (base / fallback).is_file():
            return base / fallback
    return None


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    if path.startswith("api/") or path == "api":
        raise HTTPException(404, "Not found.")
    found = page_file(path)
    if found is None:
        return JSONResponse({"detail": "The page is not built. Run the Nuxt page from frontend/ (npm run dev)."},
                            status_code=404)
    return FileResponse(found)


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def pick_port(preferred: int, allow_other: bool) -> int:
    if port_free(preferred):
        return preferred
    if not allow_other:
        raise SystemExit(f"Port {preferred} is already in use. Close the other copy of the game and try again.")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def run(port: int | None = None, allow_other: bool = False) -> None:
    import uvicorn
    chosen = pick_port(port or int(setting("TWENTY_PORT", str(DEFAULT_PORT))), allow_other)
    uvicorn.run(app, host="127.0.0.1", port=chosen, log_level="warning")


if __name__ == "__main__":
    run()
