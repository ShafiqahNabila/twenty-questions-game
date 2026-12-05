import os
import sqlite3
import sys

import pytest

from twenty import accounts, db, settings
from twenty.game import Store, fresh_state


def make(name="alice", email=None):
    return accounts.register(email or f"{name}@example.com", name, "password123")


def test_register_gives_unique_fixed_game_id():
    first, token = make("alice")
    second, _ = make("bob")
    assert first["game_id"].startswith("TQ-") and first["game_id"] != second["game_id"]
    assert token
    with db.connection() as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE players SET game_id = 'TQ-AAAAAA' WHERE username = 'alice'")


def test_duplicate_game_id_is_refused_by_the_database():
    first, _ = make("alice")
    with db.connection() as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO players(game_id, email, username, password_hash) VALUES (?, 'c@x.io', 'carol', 'x')",
                     (first["game_id"],))


def test_email_and_username_unique_ignoring_case():
    make("alice")
    with pytest.raises(accounts.AccountError) as error:
        accounts.register("ALICE@example.com", "someone", "password123")
    assert error.value.status == 409
    with pytest.raises(accounts.AccountError):
        accounts.register("new@example.com", "ALICE", "password123")


def test_login_by_email_username_or_game_id():
    player, _ = make("alice")
    for identity in ("alice@example.com", "Alice", player["game_id"].lower()):
        assert accounts.login(identity, "password123")[0]["username"] == "alice"
    with pytest.raises(accounts.AccountError) as error:
        accounts.login("alice", "wrong-password")
    assert error.value.status == 401


def test_login_is_slowed_after_many_failures():
    make("alice")
    for _ in range(accounts.MAX_FAILS):
        with pytest.raises(accounts.AccountError):
            accounts.login("alice", "nope-nope")
    with pytest.raises(accounts.AccountError) as error:
        accounts.login("alice", "password123")
    assert error.value.status == 429


def test_passwords_are_hashed():
    make("alice")
    with db.connection() as conn:
        stored = conn.execute("SELECT password_hash FROM players").fetchone()[0]
    assert "password123" not in stored and stored.startswith("scrypt$")


def test_sessions_and_logout():
    player, token = make("alice")
    player_id = accounts.player_for(token)
    assert accounts.me(player_id)["username"] == "alice"
    accounts.logout(token)
    assert accounts.player_for(token) is None


def test_change_username_and_password():
    _, token = make("alice")
    make("bob")
    player_id = accounts.player_for(token)
    with pytest.raises(accounts.AccountError):
        accounts.change_username(player_id, "BOB")
    assert accounts.change_username(player_id, "alicia")["username"] == "alicia"
    with pytest.raises(accounts.AccountError):
        accounts.change_password(player_id, "wrong", "newpassword1", token)
    _, other = accounts.login("alicia", "password123")
    accounts.change_password(player_id, "password123", "newpassword1", token)
    assert accounts.player_for(token) == player_id
    assert accounts.player_for(other) is None
    assert accounts.login("alicia", "newpassword1")


def test_password_reset_token_works_once():
    make("alice")
    assert accounts.request_reset("nobody@example.com") is None
    token, email = accounts.request_reset("ALICE@example.com")
    assert email == "alice@example.com"
    accounts.reset_password(token, "brandnew99")
    assert accounts.login("alice", "brandnew99")
    with pytest.raises(accounts.AccountError):
        accounts.reset_password(token, "another999")


def test_game_state_is_saved_and_resumed():
    _, token = make("alice")
    player_id = accounts.player_for(token)
    accounts.add_game(player_id, "g1", fresh_state("elephant"))
    Store(load=accounts.load_game, save=accounts.save_game).play("g1", {"action": "ask", "text": "Does it have a trunk?"})
    resumed = Store(load=accounts.load_game, save=accounts.save_game)
    view = resumed.view("g1")
    assert view["used"] == 1 and view["history"][-1]["text"] == "yes"
    assert accounts.latest_game(player_id) == "g1"
    assert accounts.recent_games(player_id)[0]["answer"] is None


def test_leaderboard_scores_wins_by_fewest_questions():
    store = Store(load=accounts.load_game, save=accounts.save_game)
    for name, extra in (("alice", 0), ("bob", 5)):
        _, token = make(name)
        player_id = accounts.player_for(token)
        accounts.add_game(player_id, name, fresh_state("banana"))
        for _ in range(extra):
            store.play(name, {"action": "ask", "text": "Is it yellow?"})
        store.play(name, {"action": "guess", "text": "banana"})
    board = accounts.leaderboard("weekly")
    assert [row["username"] for row in board] == ["alice", "bob"]
    assert board[0]["score"] == 20 and board[0]["win_rate"] == 100.0 and board[1]["best"] == 6
    with pytest.raises(accounts.AccountError):
        accounts.leaderboard("yearly")


def test_delete_account_removes_games():
    _, token = make("alice")
    player_id = accounts.player_for(token)
    accounts.add_game(player_id, "g1", fresh_state("moon"))
    with pytest.raises(accounts.AccountError):
        accounts.delete_account(player_id, "wrong")
    accounts.delete_account(player_id, "password123")
    assert accounts.load_game("g1") is None


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_settings_file_is_private_and_env_wins(monkeypatch):
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    settings.save_settings({"OPENAI_API_KEY": "sk-test-1234", "OPENAI_MODEL": "gpt-4o-mini"})
    assert oct(os.stat(settings.settings_file()).st_mode & 0o777) == "0o600"
    assert settings.setting("OPENAI_MODEL") == "gpt-4o-mini"
    monkeypatch.setenv("OPENAI_MODEL", "practice")
    assert settings.setting("OPENAI_MODEL") == "practice"
    assert settings.mask("sk-test-1234").endswith("1234")
    with pytest.raises(ValueError):
        settings.save_settings({"DATABASE_URL": "x"})
