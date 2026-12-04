from __future__ import annotations

import hashlib
import logging
import os
import secrets
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from smtplib import SMTP
from typing import Literal

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END

from twenty import rules
from twenty.graph import build_graph

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("twenty-questions")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/twenty_questions")
JWT_SECRET = os.getenv("JWT_SECRET", "development-only-change-this-secret")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
password_hash = PasswordHash.recommended()

pool: ConnectionPool | None = None
checkpoint_pool: ConnectionPool | None = None
checkpointer: PostgresSaver | None = None
graph = None
locks: dict[str, threading.Lock] = {}
locks_guard = threading.Lock()

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TABLE IF NOT EXISTS players (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(), email TEXT NOT NULL UNIQUE,
 username VARCHAR(24) NOT NULL UNIQUE, password_hash TEXT NOT NULL,
 game_id VARCHAR(16) NOT NULL UNIQUE, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS games (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(), player_id UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
 langgraph_thread_id TEXT NOT NULL UNIQUE, secret_id TEXT NOT NULL, category TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'playing' CHECK (status IN ('playing','won','lost')),
 moves_used SMALLINT NOT NULL DEFAULT 0 CHECK (moves_used BETWEEN 0 AND 20),
 hint_used BOOLEAN NOT NULL DEFAULT FALSE, history JSONB NOT NULL DEFAULT '[]'::jsonb,
 started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), completed_at TIMESTAMPTZ,
 CHECK ((status='playing' AND completed_at IS NULL) OR (status<>'playing' AND completed_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS games_player_started_idx ON games(player_id, started_at DESC);
CREATE INDEX IF NOT EXISTS games_completed_status_idx ON games(status, completed_at DESC);
CREATE TABLE IF NOT EXISTS password_reset_tokens (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(), player_id UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
 token_hash TEXT NOT NULL UNIQUE, expires_at TIMESTAMPTZ NOT NULL, used_at TIMESTAMPTZ,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS password_reset_player_idx ON password_reset_tokens(player_id);
"""

@asynccontextmanager
async def lifespan(app: FastAPI):
    global pool, checkpoint_pool, checkpointer, graph
    pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=10, kwargs={"row_factory": dict_row}, open=True)
    with pool.connection() as conn:
        conn.execute(SCHEMA, prepare=False)
        conn.commit()
    checkpoint_pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=10, kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}, open=True)
    checkpointer = PostgresSaver(checkpoint_pool)
    checkpointer.setup()
    graph = build_graph(checkpointer)
    yield
    if checkpoint_pool:
        checkpoint_pool.close()
    if pool:
        pool.close()

app = FastAPI(title="Twenty Questions API", version="1.0.0", docs_url="/docs", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_URL, "http://127.0.0.1:3000", "http://localhost:3001",
    "http://127.0.0.1:3000", "http://127.0.0.1:3001",], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class RegisterBody(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=24, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(min_length=8, max_length=128)
class LoginBody(BaseModel):
    identity: str = Field(min_length=3, max_length=254)
    password: str
class ForgotBody(BaseModel):
    email: EmailStr
class ResetBody(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)
class ChangePasswordBody(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
class UsernameBody(BaseModel):
    username: str = Field(min_length=3, max_length=24, pattern=r"^[A-Za-z0-9_]+$")
class TextBody(BaseModel):
    text: str = Field(min_length=2, max_length=200)


def db():
    if pool is None:
        raise HTTPException(503, "Database is not ready")
    return pool

def make_token(player_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": player_id, "iat": now, "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES)}, JWT_SECRET, algorithm=JWT_ALGORITHM)

def player_public(conn, player_id):
    row = conn.execute("""SELECT p.id, p.email, p.username, p.game_id,
      COUNT(g.id)::int AS games_played,
      COUNT(g.id) FILTER (WHERE g.status='won')::int AS games_won,
      CASE WHEN COUNT(g.id)=0 THEN 0 ELSE ROUND(100.0*COUNT(g.id) FILTER (WHERE g.status='won')/COUNT(g.id),1) END AS win_rate
      FROM players p LEFT JOIN games g ON g.player_id=p.id AND g.status IN ('won','lost')
      WHERE p.id=%s GROUP BY p.id""", (player_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Player not found")
    row["id"] = str(row["id"])
    return row

def current_player(request: Request):
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(401, "Please sign in")
    try:
        payload = jwt.decode(header[7:], JWT_SECRET, algorithms=[JWT_ALGORITHM])
        player_id = payload.get("sub")
        if not player_id:
            raise ValueError()
    except (JWTError, ValueError):
        raise HTTPException(401, "Session expired. Please sign in again.")
    with db().connection() as conn:
        row = conn.execute("SELECT id FROM players WHERE id=%s", (player_id,)).fetchone()
    if not row:
        raise HTTPException(401, "Account no longer exists")
    return row["id"]

def auth_response(conn, player_id):
    return {"access_token": make_token(str(player_id)), "token_type": "bearer", "player": player_public(conn, player_id)}

def deliver_reset(email: str, token: str):
    link = f"{FRONTEND_URL}/auth/reset-password?token={token}"
    host = os.getenv("SMTP_HOST")
    if not host:
        log.warning("Password reset link for %s: %s", email, link)
        return
    message = EmailMessage()
    message["Subject"] = "Reset your Twenty Questions password"
    message["From"] = os.getenv("SMTP_FROM", os.getenv("SMTP_USERNAME", "noreply@example.com"))
    message["To"] = email
    message.set_content(f"Use this link within 30 minutes to reset your password:\n{link}\n\nIf you did not request this, ignore this email.")
    with SMTP(host, int(os.getenv("SMTP_PORT", "587"))) as smtp:
        smtp.starttls()
        if os.getenv("SMTP_USERNAME"):
            smtp.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)

def view_for(thread_id: str, secret_id: str):
    state = graph.get_state({"configurable": {"thread_id": thread_id}}).values
    secret = rules.BY_ID[secret_id]
    game_status = state.get("status", "playing")
    used = state.get("used", 0)
    return {"id": thread_id, "category": secret["category"], "history": state.get("history", []),
            "used": used, "max": rules.MAX_QUESTIONS, "status": game_status,
            "hint_ready": game_status == "playing" and used >= rules.HINT_AFTER and not state.get("hinted"),
            "answer": secret["name"] if game_status != "playing" else None}

def owned_game(conn, thread_id, player_id, for_update=False):
    suffix = " FOR UPDATE" if for_update else ""
    row = conn.execute("SELECT * FROM games WHERE langgraph_thread_id=%s AND player_id=%s" + suffix, (thread_id, player_id)).fetchone()
    if not row:
        raise HTTPException(404, "Game not found")
    return row

def save_view(conn, game_row, view):
    completed = view["status"] != "playing"
    conn.execute("""UPDATE games SET status=%s, moves_used=%s, hint_used=%s, history=%s,
      completed_at=CASE WHEN %s THEN COALESCE(completed_at,NOW()) ELSE NULL END WHERE id=%s""",
      (view["status"], view["used"], any(x.get("text", "").startswith("Hint:") for x in view["history"]),
       psycopg.types.json.Jsonb(view["history"]), completed, game_row["id"]))

@app.get("/health")
def health(): return {"status": "ok"}

@app.post("/auth/register", status_code=201)
def register(body: RegisterBody):
    with db().connection() as conn:
        try:
            with conn.transaction():
                # Unique ID is generated on the server; UNIQUE in PostgreSQL prevents duplicates.
                game_id = "TQ-" + secrets.token_hex(5).upper()
                row = conn.execute("INSERT INTO players(email,username,password_hash,game_id) VALUES(%s,%s,%s,%s) RETURNING id",
                    (body.email.lower(), body.username, password_hash.hash(body.password), game_id)).fetchone()
            return auth_response(conn, row["id"])
        except psycopg.errors.UniqueViolation as exc:
            constraint = getattr(exc.diag, "constraint_name", "")
            raise HTTPException(409, "Email, username or in-game ID is already in use")

@app.post("/auth/login")
def login(body: LoginBody):
    with db().connection() as conn:
        row = conn.execute("SELECT id,password_hash FROM players WHERE lower(email)=lower(%s) OR lower(username)=lower(%s)", (body.identity, body.identity)).fetchone()
        if not row or not password_hash.verify(body.password, row["password_hash"]):
            raise HTTPException(401, "Incorrect email/username or password")
        return auth_response(conn, row["id"])

@app.post("/auth/logout")
def logout(): return {"message": "Signed out"}

@app.post("/auth/forgot-password")
def forgot_password(body: ForgotBody):
    with db().connection() as conn:
        row = conn.execute("SELECT id FROM players WHERE lower(email)=lower(%s)", (body.email,)).fetchone()
        if row:
            raw = secrets.token_urlsafe(40)
            conn.execute("INSERT INTO password_reset_tokens(player_id,token_hash,expires_at) VALUES(%s,%s,NOW()+INTERVAL '30 minutes')",
                         (row["id"], hashlib.sha256(raw.encode()).hexdigest()))
            conn.commit()
            deliver_reset(body.email, raw)
    return {"message": "If that email is registered, a password reset link has been sent."}

@app.post("/auth/reset-password")
def reset_password(body: ResetBody):
    token_hash = hashlib.sha256(body.token.encode()).hexdigest()
    with db().connection() as conn:
        with conn.transaction():
            row = conn.execute("SELECT id,player_id FROM password_reset_tokens WHERE token_hash=%s AND used_at IS NULL AND expires_at>NOW() FOR UPDATE", (token_hash,)).fetchone()
            if not row: raise HTTPException(400, "This reset link is invalid or expired")
            conn.execute("UPDATE players SET password_hash=%s,updated_at=NOW() WHERE id=%s", (password_hash.hash(body.new_password), row["player_id"]))
            conn.execute("UPDATE password_reset_tokens SET used_at=NOW() WHERE player_id=%s AND used_at IS NULL", (row["player_id"],))
    return {"message": "Password updated. You can now sign in."}

@app.get("/players/me")
def me(player_id: str = Depends(current_player)):
    with db().connection() as conn: return player_public(conn, player_id)

@app.patch("/players/me")
def update_username(body: UsernameBody, player_id: str = Depends(current_player)):
    with db().connection() as conn:
        try:
            conn.execute("UPDATE players SET username=%s,updated_at=NOW() WHERE id=%s", (body.username, player_id)); conn.commit()
        except psycopg.errors.UniqueViolation:
            conn.rollback(); raise HTTPException(409, "That username is already taken")
        return player_public(conn, player_id)

@app.post("/auth/change-password")
def change_password(body: ChangePasswordBody, player_id: str = Depends(current_player)):
    with db().connection() as conn:
        row = conn.execute("SELECT password_hash FROM players WHERE id=%s", (player_id,)).fetchone()
        if not password_hash.verify(body.current_password, row["password_hash"]): raise HTTPException(400, "Current password is incorrect")
        conn.execute("UPDATE players SET password_hash=%s,updated_at=NOW() WHERE id=%s", (password_hash.hash(body.new_password), player_id)); conn.commit()
    return {"message": "Password changed successfully"}

@app.get("/players/me/stats")
def my_stats(player_id: str = Depends(current_player)):
    with db().connection() as conn:
        return conn.execute("""SELECT COUNT(*) FILTER (WHERE status IN ('won','lost'))::int games_played,
        COUNT(*) FILTER (WHERE status='won')::int games_won,
        CASE WHEN COUNT(*) FILTER (WHERE status IN ('won','lost'))=0 THEN 0 ELSE ROUND(100.0*COUNT(*) FILTER (WHERE status='won')/COUNT(*) FILTER (WHERE status IN ('won','lost')),1) END win_rate
        FROM games WHERE player_id=%s""", (player_id,)).fetchone()

@app.get("/players/me/games")
def my_games(limit: int = 4, player_id: str = Depends(current_player)):
    with db().connection() as conn:
        return conn.execute("SELECT id,category,status,started_at AS created_at FROM games WHERE player_id=%s ORDER BY started_at DESC LIMIT %s", (player_id, min(max(limit,1),50))).fetchall()

@app.post("/games", status_code=201)
def create_game(player_id: str = Depends(current_player)):
    secret = rules.pick_secret(); thread_id = uuid.uuid4().hex
    with db().connection() as conn:
        row = conn.execute("INSERT INTO games(player_id,langgraph_thread_id,secret_id,category) VALUES(%s,%s,%s,%s) RETURNING *",
                           (player_id, thread_id, secret, rules.BY_ID[secret]["category"])).fetchone(); conn.commit()
    with locks_guard: locks[thread_id] = threading.Lock()
    return view_for(thread_id, secret)

@app.get("/games/latest")
def latest_game(player_id: str = Depends(current_player)):
    with db().connection() as conn:
        row = conn.execute("SELECT * FROM games WHERE player_id=%s ORDER BY started_at DESC LIMIT 1", (player_id,)).fetchone()
        if not row: return None
        return view_for(row["langgraph_thread_id"], row["secret_id"])

@app.get("/games/{game_id}")
def get_game(game_id: str, player_id: str = Depends(current_player)):
    with db().connection() as conn:
        row = owned_game(conn, game_id, player_id)
        return view_for(row["langgraph_thread_id"], row["secret_id"])

def do_move(game_id: str, action: Literal["ask","guess","hint"], text: str | None, player_id: str):
    with db().connection() as conn:
        row = owned_game(conn, game_id, player_id, for_update=True)
        thread_id = row["langgraph_thread_id"]
        with locks_guard: lock = locks.setdefault(thread_id, threading.Lock())
        with lock:
            before = view_for(thread_id, row["secret_id"])
            if before["status"] != "playing": raise HTTPException(409, "Game over. Start a new one.")
            if action == "hint":
                if before["used"] < rules.HINT_AFTER: raise HTTPException(409, f"A hint unlocks after {rules.HINT_AFTER} questions.")
                if not before["hint_ready"]: raise HTTPException(409, "You have already used your hint.")
                turn = {"action":"hint"}
            else:
                try: clean = rules.clean_line(text or "")
                except rules.BadMove as exc: raise HTTPException(422, str(exc))
                turn = {"action":action,"text":clean}
            try:
                graph.invoke({"turn":turn,"secret_id":row["secret_id"]}, {"configurable":{"thread_id":thread_id}})
            except rules.BadMove as exc: raise HTTPException(409, str(exc))
            result = view_for(thread_id, row["secret_id"])
            save_view(conn, row, result); conn.commit()
            return result

@app.post("/games/{game_id}/ask")
def ask(game_id: str, body: TextBody, player_id: str = Depends(current_player)): return do_move(game_id,"ask",body.text,player_id)
@app.post("/games/{game_id}/guess")
def guess(game_id: str, body: TextBody, player_id: str = Depends(current_player)): return do_move(game_id,"guess",body.text,player_id)
@app.post("/games/{game_id}/hint")
def hint(game_id: str, player_id: str = Depends(current_player)): return do_move(game_id,"hint",None,player_id)

@app.get("/leaderboard")
def leaderboard(period: Literal["all-time","monthly","weekly"] = "all-time"):
    date_filter = {"all-time":"TRUE", "monthly":"g.completed_at >= date_trunc('month',NOW())", "weekly":"g.completed_at >= NOW()-INTERVAL '7 days'"}[period]
    with db().connection() as conn:
        return conn.execute(f"""SELECT ROW_NUMBER() OVER(ORDER BY COUNT(*) FILTER(WHERE g.status='won') DESC,
        COUNT(*) DESC, p.username ASC)::int AS rank, p.username,p.game_id,
        COUNT(g.id)::int games_played, COUNT(*) FILTER(WHERE g.status='won')::int games_won,
        ROUND(100.0*COUNT(*) FILTER(WHERE g.status='won')/NULLIF(COUNT(g.id),0),1) win_rate
        FROM players p JOIN games g ON g.player_id=p.id AND g.status IN ('won','lost') AND {date_filter}
        GROUP BY p.id HAVING COUNT(g.id)>0 ORDER BY games_won DESC,games_played DESC,p.username LIMIT 100""").fetchall()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8401, reload=True)
