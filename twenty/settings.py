import json
import logging
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

APP_NAME = "TwentyQuestions"
APP_SLUG = "twenty-questions"
FROZEN = getattr(sys, "frozen", False)
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))

if not FROZEN and os.environ.get("TWENTY_NO_DOTENV") != "1":
    load_dotenv(ROOT / ".env")

logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

NAMES = (
    "OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_PRICE_INPUT_PER_M", "OPENAI_PRICE_OUTPUT_PER_M",
    "SMTP_EMAIL", "SMTP_PASSWORD", "SMTP_HOST", "SMTP_PORT",
)
DEFAULT_MODEL = "gpt-4o-mini"
PRACTICE_MODEL = "practice"


def data_dir() -> Path:
    custom = os.environ.get("TWENTY_DATA_DIR", "").strip()
    if custom:
        folder = Path(custom)
    elif sys.platform == "win32":
        folder = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_NAME
    else:
        folder = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_SLUG
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def settings_file() -> Path:
    return data_dir() / "settings.json"


def saved_settings() -> dict:
    try:
        data = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {key: str(value) for key, value in data.items() if key in NAMES and value is not None}


def save_settings(values: dict) -> None:
    current = saved_settings()
    for key, value in values.items():
        if key not in NAMES:
            raise ValueError(f"Unknown setting {key}")
        if value is None or str(value).strip() == "":
            current.pop(key, None)
        else:
            current[key] = str(value).strip()
    path = settings_file()
    temp = path.with_suffix(".tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    handle = os.open(temp, flags, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        json.dump(current, file, indent=2)
    os.replace(temp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def setting(name: str, default: str = "") -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value
    value = saved_settings().get(name, "").strip()
    return value or default


def model_name() -> str:
    return setting("OPENAI_MODEL", DEFAULT_MODEL)


def is_practice() -> bool:
    return model_name().lower() == PRACTICE_MODEL


def openai_settings() -> dict:
    model = model_name()
    if model.lower() == PRACTICE_MODEL:
        return {"api_key": "", "model": model}
    key = setting("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not set. Add it to .env (developers) or open the game and enter it in Settings.")
    return {"api_key": key, "model": model}


def is_configured() -> bool:
    return is_practice() or bool(setting("OPENAI_API_KEY"))


def prices() -> dict | None:
    try:
        return {"input": float(setting("OPENAI_PRICE_INPUT_PER_M")),
                "output": float(setting("OPENAI_PRICE_OUTPUT_PER_M"))}
    except ValueError:
        return None


def mask(secret: str) -> str | None:
    return ("•" * 8 + secret[-4:]) if secret else None


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)).strip()
