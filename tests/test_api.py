import pytest
from fastapi.testclient import TestClient

from twenty import api, rules

PAGE = "http://127.0.0.1:3010"


@pytest.fixture
def client():
    with TestClient(api.app, base_url="http://127.0.0.1:8401", client=("127.0.0.1", 50000),
                    headers={"Origin": PAGE}) as test_client:
        yield test_client


def sign_up(client, name="alice"):
    response = client.post("/api/auth/register",
                           json={"email": f"{name}@example.com", "username": name, "password": "password123"})
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_foreign_host_or_origin_refused(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 403
    response = client.post("/api/auth/login", json={"identity": "x", "password": "y"},
                           headers={"Origin": "https://evil.example"})
    assert response.status_code == 403


def test_post_without_origin_is_refused():
    with TestClient(api.app, base_url="http://127.0.0.1:8401", client=("127.0.0.1", 50000)) as bare:
        assert bare.post("/api/auth/logout").status_code == 403


def test_register_sets_http_only_cookie_and_me_works(client):
    response = client.post("/api/auth/register",
                           json={"email": "a@example.com", "username": "alice", "password": "password123"})
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "password" not in response.text
    me = client.get("/api/me").json()
    assert me["username"] == "alice" and me["game_id"].startswith("TQ-")
    client.post("/api/auth/logout")
    assert client.get("/api/me").status_code == 401


def test_full_game_over_http_hides_secret_until_the_end(client):
    sign_up(client)
    view = client.post("/api/games").json()
    game_id = view["id"]
    with api.accounts.db.connection() as conn:
        secret = conn.execute("SELECT secret_id FROM games WHERE id = ?", (game_id,)).fetchone()[0]
    for _ in range(3):
        response = client.post(f"/api/games/{game_id}/ask", json={"text": "Is it alive?"})
        assert response.status_code == 200
        assert secret not in response.text.lower()
    assert client.get("/api/games/latest").json()["id"] == game_id
    assert client.post(f"/api/games/{game_id}/hint").status_code == 409
    assert client.post(f"/api/games/{game_id}/ask", json={"text": "a"}).status_code == 409
    won = client.post(f"/api/games/{game_id}/guess", json={"text": rules.BY_ID[secret]["name"]}).json()
    assert won["status"] == "won" and won["answer"] == rules.BY_ID[secret]["name"]
    assert client.post(f"/api/games/{game_id}/ask", json={"text": "Is it red?"}).status_code == 409
    board = client.get("/api/leaderboard").json()
    assert board[0]["username"] == "alice" and board[0]["games_won"] == 1


def test_players_cannot_touch_each_others_games(client):
    sign_up(client, "alice")
    game_id = client.post("/api/games").json()["id"]
    client.post("/api/auth/logout")
    sign_up(client, "bob")
    assert client.get(f"/api/games/{game_id}").status_code == 404
    assert client.post(f"/api/games/{game_id}/ask", json={"text": "Is it big?"}).status_code == 404


def test_profile_changes(client):
    sign_up(client, "alice")
    assert client.post("/api/me/username", json={"username": "alicia"}).json()["username"] == "alicia"
    assert client.post("/api/me/password",
                       json={"current_password": "wrong", "new_password": "password999"}).status_code == 400
    assert client.post("/api/me/password",
                       json={"current_password": "password123", "new_password": "password999"}).status_code == 200
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"identity": "alicia", "password": "password999"}).status_code == 200


def test_forgot_password_is_off_without_email(client):
    response = client.post("/api/auth/forgot", json={"email": "a@example.com"})
    assert response.status_code == 409 and "Password reset is off" in response.json()["detail"]


def test_setup_needs_a_tested_key_and_never_returns_it(client, monkeypatch):
    monkeypatch.setattr(api, "test_key", lambda key, model: None)
    api.tested_keys.clear()
    body = {"api_key": "fake-key-abcdefghijklmnop1234", "model": "gpt-4o-mini", "skip_email": True}
    assert client.post("/api/setup/save", json=body).status_code == 409
    assert client.post("/api/setup/test-key", json=body).json()["ok"] is True
    saved = client.post("/api/setup/save", json=body)
    assert saved.status_code == 200
    assert "abcdefghijklmnop" not in saved.text and saved.json()["key_masked"].endswith("1234")
    assert "abcdefghijklmnop" not in client.get("/api/setup/status").text


def test_setup_is_local_only():
    with TestClient(api.app, base_url="http://127.0.0.1:8401", client=("10.0.0.5", 50000),
                    headers={"Origin": PAGE}) as remote:
        assert remote.post("/api/setup/save", json={"skip_email": True}).status_code == 403


def test_rejected_key_gives_clear_message(client, monkeypatch):
    sign_up(client)
    game_id = client.post("/api/games").json()["id"]

    def rejected(*args, **kwargs):
        raise api.HostUnavailable("OpenAI rejected the API key.", "key")
    monkeypatch.setattr(api.store.graph, "invoke", rejected)
    response = client.post(f"/api/games/{game_id}/ask", json={"text": "Is it big?"})
    assert response.status_code == 503 and response.json()["code"] == "key_rejected"
    assert client.get(f"/api/games/{game_id}").json()["used"] == 0
