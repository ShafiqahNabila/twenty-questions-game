# Backend API contract required by the Nuxt frontend

The uploaded `game.py` is a Python `Store` around LangGraph and `InMemorySaver`. The PDF describes a FastAPI game API, but no FastAPI `main.py`, authentication module, player database, or leaderboard implementation was included in the uploaded files. The Nuxt app therefore uses the routes below as its integration contract; the auth/player/leaderboard routes must be implemented by the backend before those screens can work against a real database.

Base URL: `NUXT_PUBLIC_API_BASE` (default `http://127.0.0.1:8401`). Authenticated routes use `Authorization: Bearer <access_token>`.

## Authentication

- `POST /auth/register` body `{ email, username, password }` -> `{ access_token, player }`
- `POST /auth/login` body `{ identity, password }` -> `{ access_token, player }` (`identity` accepts email or username)
- `POST /auth/logout` -> success response
- `POST /auth/forgot-password` body `{ email }` -> generic success response; send a time-limited reset link by email
- `POST /auth/reset-password` body `{ token, new_password }` -> success response
- `POST /auth/change-password` body `{ current_password, new_password }` -> success response

## Player

- `GET /players/me` -> player object
- `PATCH /players/me` body `{ username }` -> updated player object
- `GET /players/me/stats` -> `{ games_played, games_won, win_rate }`
- `GET /players/me/games?limit=4` -> array of `{ id, category, status, created_at }`

Player object: `{ id, email, username, game_id, games_played?, games_won?, win_rate? }`. `game_id` must be generated server-side with a database UNIQUE constraint; never trust a client-generated ID.

## Game (routes described in the supplied PDF)

- `POST /games` -> game view
- `GET /games/latest` -> latest game view or `null`
- `GET /games/{id}` -> game view
- `POST /games/{id}/ask` body `{ text }` -> game view
- `POST /games/{id}/guess` body `{ text }` -> game view
- `POST /games/{id}/hint` -> game view

Game view: `{ id, category, history, used, max, status, hint_ready, answer }`. `answer` must remain `null` while status is `playing`. Return HTTP 409 for invalid moves, and enforce game ownership on every authenticated game route.

## Leaderboard

- `GET /leaderboard?period=all-time|monthly|weekly` -> array of `{ rank, username, game_id, games_played, games_won, win_rate }`.

## Persistence and security requirements

1. Replace `InMemorySaver` for production game sessions with a persistent LangGraph checkpointer (for example a Postgres-backed checkpointer), and store the secret ID, status, move count, hint-used flag and history in persistent storage. Do not expose the secret before the game ends.
2. Store users and game records in a relational database. Suggested tables: `players`, `games`, `password_reset_tokens`; add unique indexes for `players.email`, `players.username` (if usernames must be unique), and `players.game_id`.
3. Hash passwords with Argon2id or bcrypt. Never store plaintext passwords. Reset tokens should be random, single-use, hashed at rest and expire.
4. Add ownership checks so a player can only read or play their own game. Apply rate limits to login and password reset.
5. Derive leaderboard scores from completed database game records, not from values submitted by the browser.
6. The current `game.py` `Store` uses in-process dictionaries for secrets and locks. These do not survive restarts and are not shared across multiple workers; replace or refactor them when adding durable multi-user play.
