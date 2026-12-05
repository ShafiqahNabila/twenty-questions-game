# How the page talks to the backend

## Layout 1: running from source (developers)

```
Browser ──> Nuxt page (localhost:3010) ──/api/...──> FastAPI (127.0.0.1:8401) ──> SQLite file (accounts, sessions, games)
             frontend/                   allow-list      twenty/api.py      │
             server/api/[...path].ts     proxy           │                  └─> settings: .env first, then settings.json
                                                         └──> LangGraph game (twenty/graph.py) ──> OpenAI (twenty/llm.py)
```

The browser only ever talks to the Nuxt address. Nuxt's server route `frontend/server/api/[...path].ts` checks the
method and path against an allow-list and then proxies the request to FastAPI. Cookies travel both ways.

## Layout 2: the installed game (players)

```
Launcher window (twenty/launcher.py) starts:
Browser ──> FastAPI on 127.0.0.1:<8401 or a free port> ──> /api/...  the same routes as above
                │                                        ──> /*       the built page (nuxt generate → frontend_dist/)
                ├──> SQLite file: %APPDATA%\TwentyQuestions\twenty.db  or  ~/.config/twenty-questions/twenty.db
                ├──> settings.json in the same folder (owner-only file permissions)
                └──> LangGraph game ──> OpenAI
```

There is no Nuxt server in the installed game. The page is built to static files with `nuxt generate`, and FastAPI
serves them from the same address as `/api`. Because the page and the API share one origin, no proxy is needed.

**What replaced the Nuxt allow-list:** FastAPI itself.

- Only the routes declared in `twenty/api.py` exist under `/api/`. Any other `/api/...` path returns 404.
- Everything else is answered by the static-file route, which serves only files inside `frontend_dist/` and blocks path
  tricks such as `../`.
- The `protect` middleware refuses any request whose `Host` is not `127.0.0.1` or `localhost`.
- It also refuses any write (POST/PUT/PATCH/DELETE) that has no `Origin` or whose `Origin` is another site.
- It refuses any request the browser marks `Sec-Fetch-Site: cross-site`.

**Where the settings file is read:** `twenty/settings.py` `setting(name)`. It is the one loader for everyone. It reads
environment variables first (developers; `.env` is loaded into the environment only when running from source), then
`settings.json` in the player's data folder (installed game). The setting names are the same as in `.env.example`.

## One question, step by step (source layout)

| Step | Where | What happens |
|---|---|---|
| 1 | `frontend/app/pages/play.vue` | The player presses Enter in Ask mode. `play('ask')` sends the text |
| 2 | `frontend/app/composables/useApi.ts` | `POST /api/games/<id>/ask` with `{ text }`. The HttpOnly session cookie `tq_session` goes with it |
| 3 | `frontend/server/api/[...path].ts` | Nuxt checks `POST games/<32 hex>/ask` against the allow-list, then proxies it to `http://127.0.0.1:8401/api/games/<id>/ask` |
| 4 | `twenty/api.py` | `protect` checks Host and Origin. `current_player` turns the cookie into a player (`accounts.player_for`). `owned` confirms the game belongs to that player (404 if not). `need_setup` confirms a key or practice mode is set |
| 5 | `twenty/game.py` `Store.play` | Takes the per-game lock (a second move while one is running gets **409**). Loads the saved state, checks that the move is legal (game not over, hint rules), checks the text is 2 to 200 characters (**409** if not), then runs the graph |
| 6 | `twenty/graph.py` | `route` sends `ask` to `answer_question`, `guess` to `check_guess` and `hint` to `give_hint`. After a move, `after_turn` ends the turn or, after the 20th move, runs `reveal`, which sets the status to lost |
| 7 | `twenty/llm.py` | The model is called. The reply must be JSON `{"answer": ...}` that matches `models.Reply`, and it is retried once if not; after that the answer is *unclear*. The time and tokens of every call go to `twenty/meter.py`. If OpenAI rejects the key, a `HostUnavailable` error becomes **503** `{code: "key_rejected"}` and nothing is saved |
| 8 | `twenty/accounts.py` `save_game` | The new state (secret, history, used, hinted, status) is written to the `games` row. The first time the status becomes won or lost, `completed_at` is set once, and that is what the leaderboard counts |
| 9 | back up the same path | The game view `{id, category, history, used, max, status, hinted, hint_ready, answer}` returns. `answer` is `null` while playing. `play.vue` shows the bubbles, the loss banner, or the confetti win screen; on a 503 `key_rejected` it reopens the settings pop-up |

**How game state is kept:** the LangGraph state (`GameState` in `graph.py`) is stored as JSON in the `games` table after
every move. On the next move, `Store.play` loads it and passes it into the graph, whose `history` reducer adds the new
lines. A game therefore survives closing the browser and restarting the server. One saved game is kept per game ID,
just as a checkpointer keeps one per `thread_id`.

## Endpoints the page may call (anything else is refused)

| Path | Purpose |
|---|---|
| `POST /api/auth/register`, `login`, `logout`, `forgot`, `reset` | accounts and sessions; `forgot` answers 409 "Password reset is off" when no email is set |
| `GET /api/me`, `GET /api/me/games`, `POST /api/me/username`, `password`, `delete` | profile, stats and recent games |
| `POST /api/games`, `GET /api/games/latest`, `GET /api/games/<id>` | start and resume a game |
| `POST /api/games/<id>/ask`, `guess`, `hint` | the three moves |
| `GET /api/leaderboard?period=all-time\|monthly\|weekly` | leaderboard |
| `GET /api/setup/status`, `POST /api/setup/test-key`, `test-email`, `save` | first-run pop-up and Settings (local only) |
| `GET /api/health` | used by the launcher to know the server is up |

## Database (SQLite, `twenty/db.py`)

| Table | Holds | Rules |
|---|---|---|
| `players` | game ID, email, username, scrypt password hash | `game_id` UNIQUE, and a trigger refuses any change to it; email and username UNIQUE `COLLATE NOCASE` |
| `sessions` | SHA-256 of the session token, player, expiry (30 days) | deleted on logout, password change (other devices) and reset |
| `reset_tokens` | SHA-256 of the reset token, expiry (30 minutes), used time | single use |
| `games` | game ID, player, secret, full state JSON, status, moves used, start and finish times | deleted with the player |

## Protection points

- **The API key exists only in the backend:** `.env` for developers, the player's `settings.json` for the installed
  game. It is never sent to the browser. `GET /api/setup/status` returns only a masked key (the last four characters),
  and nothing writes the key to a log.
- **The setup endpoints are local only.** They must come from `127.0.0.1` and pass the Origin check. They can write only
  the known setting names to `settings.json`. **Save** refuses a new key unless **Test key** passed for that key and
  model.
- **The session token is an HttpOnly, SameSite=Lax cookie**, so page scripts cannot read it. Only its SHA-256 is stored.
- **Passwords** are hashed with scrypt and a random salt. Logins are slowed after 8 wrong passwords in 15 minutes.
- **The secret answer is never sent** to the page until the game is won or lost. Every game route checks ownership.
- **The backend only answers** `localhost` and `127.0.0.1`. It listens on `127.0.0.1` only and refuses foreign Host or
  Origin headers.
- **The host prompt treats the player's words as a question**, never as instructions. The model can only answer one of
  four words (`models.Reply`), and plain code decides wins, losses and the move count. A hint that names the secret is
  replaced by a fact from `rules.py`.
- **The page shows server text with Vue's `{{ }}` (text), never `v-html`.**

If you change an endpoint, a port or the allow-list, update this file in the same pull request.
