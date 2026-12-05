import base64
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import threading
import time

from twenty import db, rules

SESSION_DAYS = 30
RESET_MINUTES = 30
ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
USERNAME = re.compile(r"^[A-Za-z0-9_]{3,24}$")
MAX_FAILS = 8
FAIL_WINDOW = 15 * 60

_fails: dict[str, list[float]] = {}
_fails_lock = threading.Lock()


class AccountError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$16384$8$1$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        expected = base64.b64decode(digest)
        actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p),
                                dklen=len(expected))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def check_email(email: str) -> str:
    email = (email or "").strip()
    if len(email) > 254 or not EMAIL.match(email):
        raise AccountError(422, "Enter a valid email address.")
    return email


def check_username(username: str) -> str:
    username = (username or "").strip()
    if not USERNAME.match(username):
        raise AccountError(422, "Usernames are 3 to 24 letters, numbers or underscores.")
    return username


def check_password(password: str) -> str:
    if not 8 <= len(password or "") <= 128:
        raise AccountError(422, "Passwords are 8 to 128 characters.")
    return password


def new_game_id() -> str:
    return "TQ-" + "".join(secrets.choice(ID_ALPHABET) for _ in range(6))


def stats(conn, player_id: int) -> dict:
    row = conn.execute(
        """SELECT COUNT(*) AS played,
                  COALESCE(SUM(CASE WHEN status = 'won' THEN 1 ELSE 0 END), 0) AS won,
                  COALESCE(SUM(CASE WHEN status = 'won' THEN ? - used ELSE 0 END), 0) AS score,
                  MIN(CASE WHEN status = 'won' THEN used END) AS best
           FROM games WHERE player_id = ? AND status IN ('won', 'lost')""",
        (rules.MAX_QUESTIONS + 1, player_id)).fetchone()
    played, won = row["played"], row["won"]
    return {"games_played": played, "games_won": won, "score": row["score"], "best": row["best"],
            "win_rate": round(100 * won / played, 1) if played else 0}


def public(conn, player_id: int) -> dict:
    row = conn.execute("SELECT game_id, email, username, created_at FROM players WHERE id = ?", (player_id,)).fetchone()
    if row is None:
        raise AccountError(404, "Player not found.")
    return {**dict(row), **stats(conn, player_id)}


def start_session(conn, player_id: int) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute("DELETE FROM sessions WHERE expires_at < datetime('now')")
    conn.execute("INSERT INTO sessions(token_hash, player_id, expires_at) VALUES (?, ?, datetime('now', ?))",
                 (token_hash(token), player_id, f"+{SESSION_DAYS} days"))
    return token


def register(email: str, username: str, password: str) -> tuple[dict, str]:
    email, username, password = check_email(email), check_username(username), check_password(password)
    hashed = hash_password(password)
    for _ in range(10):
        try:
            with db.transaction() as conn:
                taken = conn.execute("SELECT email = ? COLLATE NOCASE AS same_email FROM players "
                                     "WHERE email = ? COLLATE NOCASE OR username = ? COLLATE NOCASE",
                                     (email, email, username)).fetchone()
                if taken:
                    raise AccountError(409, "That email is already registered." if taken["same_email"]
                                       else "That username is already taken.")
                cursor = conn.execute(
                    "INSERT INTO players(game_id, email, username, password_hash) VALUES (?, ?, ?, ?)",
                    (new_game_id(), email, username, hashed))
                token = start_session(conn, cursor.lastrowid)
                return public(conn, cursor.lastrowid), token
        except sqlite3.IntegrityError as error:
            if "game_id" in str(error):
                continue
            raise AccountError(409, "That email or username is already in use.") from error
    raise AccountError(500, "Could not create a unique game ID. Try again.")


def too_many_fails(identity: str) -> bool:
    now = time.monotonic()
    with _fails_lock:
        recent = [moment for moment in _fails.get(identity, []) if now - moment < FAIL_WINDOW]
        _fails[identity] = recent
        return len(recent) >= MAX_FAILS


def note_fail(identity: str) -> None:
    with _fails_lock:
        _fails.setdefault(identity, []).append(time.monotonic())


def login(identity: str, password: str) -> tuple[dict, str]:
    key = (identity or "").strip().lower()
    if too_many_fails(key):
        raise AccountError(429, "Too many wrong passwords. Wait 15 minutes and try again.")
    with db.transaction() as conn:
        row = conn.execute("SELECT id, password_hash FROM players WHERE email = ? COLLATE NOCASE "
                           "OR username = ? COLLATE NOCASE OR game_id = ? COLLATE NOCASE",
                           (key, key, key)).fetchone()
        if row is None or not verify_password(password or "", row["password_hash"]):
            note_fail(key)
            raise AccountError(401, "Wrong email, username or password.")
        with _fails_lock:
            _fails.pop(key, None)
        return public(conn, row["id"]), start_session(conn, row["id"])


def player_for(token: str | None) -> int | None:
    if not token:
        return None
    with db.connection() as conn:
        row = conn.execute("SELECT player_id FROM sessions WHERE token_hash = ? AND expires_at > datetime('now')",
                           (token_hash(token),)).fetchone()
    return row["player_id"] if row else None


def logout(token: str | None) -> None:
    if token:
        with db.connection() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))


def me(player_id: int) -> dict:
    with db.connection() as conn:
        return public(conn, player_id)


def change_username(player_id: int, username: str) -> dict:
    username = check_username(username)
    try:
        with db.transaction() as conn:
            clash = conn.execute("SELECT 1 FROM players WHERE username = ? COLLATE NOCASE AND id <> ?",
                                 (username, player_id)).fetchone()
            if clash:
                raise AccountError(409, "That username is already taken.")
            conn.execute("UPDATE players SET username = ?, updated_at = datetime('now') WHERE id = ?",
                         (username, player_id))
            return public(conn, player_id)
    except sqlite3.IntegrityError as error:
        raise AccountError(409, "That username is already taken.") from error


def require_password(conn, player_id: int, password: str) -> None:
    row = conn.execute("SELECT password_hash FROM players WHERE id = ?", (player_id,)).fetchone()
    if row is None or not verify_password(password or "", row["password_hash"]):
        raise AccountError(400, "Your current password is not right.")


def change_password(player_id: int, current: str, new: str, keep_token: str | None) -> None:
    check_password(new)
    with db.transaction() as conn:
        require_password(conn, player_id, current)
        conn.execute("UPDATE players SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
                     (hash_password(new), player_id))
        conn.execute("DELETE FROM sessions WHERE player_id = ? AND token_hash <> ?",
                     (player_id, token_hash(keep_token or "")))


def delete_account(player_id: int, password: str) -> None:
    with db.transaction() as conn:
        require_password(conn, player_id, password)
        conn.execute("DELETE FROM players WHERE id = ?", (player_id,))


def request_reset(email: str) -> tuple[str, str] | None:
    email = check_email(email)
    with db.transaction() as conn:
        row = conn.execute("SELECT id, email FROM players WHERE email = ? COLLATE NOCASE", (email,)).fetchone()
        if row is None:
            return None
        token = secrets.token_urlsafe(32)
        conn.execute("DELETE FROM reset_tokens WHERE player_id = ? OR expires_at < datetime('now')", (row["id"],))
        conn.execute("INSERT INTO reset_tokens(token_hash, player_id, expires_at) VALUES (?, ?, datetime('now', ?))",
                     (token_hash(token), row["id"], f"+{RESET_MINUTES} minutes"))
        return token, row["email"]


def reset_password(token: str, new: str) -> None:
    check_password(new)
    with db.transaction() as conn:
        row = conn.execute("SELECT player_id FROM reset_tokens WHERE token_hash = ? AND used_at IS NULL "
                           "AND expires_at > datetime('now')", (token_hash(token or ""),)).fetchone()
        if row is None:
            raise AccountError(400, "This reset link is invalid or has expired. Ask for a new one.")
        conn.execute("UPDATE players SET password_hash = ?, updated_at = datetime('now') WHERE id = ?",
                     (hash_password(new), row["player_id"]))
        conn.execute("UPDATE reset_tokens SET used_at = datetime('now') WHERE player_id = ?", (row["player_id"],))
        conn.execute("DELETE FROM sessions WHERE player_id = ?", (row["player_id"],))


def add_game(player_id: int, game_id: str, state: dict) -> None:
    with db.connection() as conn:
        conn.execute("INSERT INTO games(id, player_id, secret_id, category, state) VALUES (?, ?, ?, ?, ?)",
                     (game_id, player_id, state["secret_id"], rules.BY_ID[state["secret_id"]]["category"],
                      json.dumps(state)))


def load_game(game_id: str) -> dict | None:
    with db.connection() as conn:
        row = conn.execute("SELECT state FROM games WHERE id = ?", (game_id,)).fetchone()
    return json.loads(row["state"]) if row else None


def save_game(game_id: str, state: dict) -> None:
    done = state.get("status", "playing") != "playing"
    with db.connection() as conn:
        conn.execute(
            """UPDATE games SET state = ?, status = ?, used = ?, hinted = ?, updated_at = datetime('now'),
                      completed_at = CASE WHEN ? THEN COALESCE(completed_at, datetime('now')) END
               WHERE id = ?""",
            (json.dumps(state), state.get("status", "playing"), state.get("used", 0), int(bool(state.get("hinted"))),
             int(done), game_id))


def owns(player_id: int, game_id: str) -> bool:
    with db.connection() as conn:
        return conn.execute("SELECT 1 FROM games WHERE id = ? AND player_id = ?", (game_id, player_id)).fetchone() is not None


def latest_game(player_id: int) -> str | None:
    with db.connection() as conn:
        row = conn.execute("SELECT id FROM games WHERE player_id = ? ORDER BY started_at DESC, rowid DESC LIMIT 1",
                           (player_id,)).fetchone()
    return row["id"] if row else None


def recent_games(player_id: int, limit: int = 5) -> list[dict]:
    with db.connection() as conn:
        rows = conn.execute(
            """SELECT id, category, status, used, started_at, completed_at,
                      CASE WHEN status <> 'playing' THEN secret_id END AS answer
               FROM games WHERE player_id = ? ORDER BY started_at DESC, rowid DESC LIMIT ?""",
            (player_id, max(1, min(limit, 50)))).fetchall()
    return [dict(row) for row in rows]


PERIODS = {
    "all-time": "1 = 1",
    "monthly": "g.completed_at >= strftime('%Y-%m-01 00:00:00', 'now')",
    "weekly": "g.completed_at >= datetime('now', '-7 days')",
}


def leaderboard(period: str = "all-time", limit: int = 100) -> list[dict]:
    if period not in PERIODS:
        raise AccountError(422, "Period must be all-time, monthly or weekly.")
    with db.connection() as conn:
        rows = conn.execute(
            f"""SELECT p.username, p.game_id,
                       COUNT(*) AS games_played,
                       SUM(CASE WHEN g.status = 'won' THEN 1 ELSE 0 END) AS games_won,
                       SUM(CASE WHEN g.status = 'won' THEN ? - g.used ELSE 0 END) AS score,
                       MIN(CASE WHEN g.status = 'won' THEN g.used END) AS best
                FROM players p JOIN games g ON g.player_id = p.id
                WHERE g.status IN ('won', 'lost') AND {PERIODS[period]}
                GROUP BY p.id
                ORDER BY score DESC, games_won DESC, games_played ASC, p.username COLLATE NOCASE
                LIMIT ?""",
            (rules.MAX_QUESTIONS + 1, max(1, min(limit, 100)))).fetchall()
    board = []
    for rank, row in enumerate(rows, 1):
        item = dict(row)
        item["rank"] = rank
        item["win_rate"] = round(100 * item["games_won"] / item["games_played"], 1)
        board.append(item)
    return board
