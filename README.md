# Twenty Questions — Nuxt 4 + FastAPI + PostgreSQL

A full-stack implementation of the supplied Twenty Questions LangGraph game. The Nuxt 4 frontend provides account screens, player dashboard, game room, leaderboard and profile management. The FastAPI backend connects to the existing LangGraph engine and PostgreSQL.

## Architecture

- **Frontend:** Nuxt 4, Vue 3, TypeScript
- **API:** FastAPI
- **Game engine:** LangGraph + LangChain/OpenAI (the uploaded `twenty` modules are included under `backend/twenty/`)
- **Database:** PostgreSQL 16
- **Game persistence:** LangGraph `PostgresSaver` checkpoints plus relational game records
- **Authentication:** JWT access token; Argon2id password hashes

## 1. Start PostgreSQL

Install Docker Desktop, then from this project folder:

```bash
docker compose up -d postgres
```

Or use an existing PostgreSQL database and update `DATABASE_URL`.

## 2. Configure and start the backend (Windows PowerShell)

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env`:

- Set `DATABASE_URL` to your PostgreSQL connection string.
- Replace `JWT_SECRET` with a long random secret.
- Set `OPENAI_API_KEY` and `OPENAI_MODEL` to enable the real AI host.
- Configure SMTP values to send password-reset emails. Without SMTP, the backend logs the reset link in the terminal for local development only.

Run:

```powershell
uvicorn app:app --host 127.0.0.1 --port 8401 --reload
```

The API creates its relational tables and LangGraph checkpoint tables on startup. Check `http://127.0.0.1:8401/health` and `http://127.0.0.1:8401/docs`.

## 3. Start the Nuxt frontend

Open a second terminal at the project root:

```powershell
Copy-Item .env.example .env
npm install
npm run dev
```

The root `.env.example` sets `NUXT_PUBLIC_API_BASE=http://127.0.0.1:8401`. Open the local URL shown by Nuxt (normally `http://localhost:3001`).

## Implemented API features

- Register, login, logout, forgot password, reset password
- Argon2id password hashing; JWT-protected player/game routes
- Server-generated unique `TQ-XXXXXXXXXX` player ID backed by a PostgreSQL UNIQUE constraint
- Username update and authenticated password change
- Create, read and play games; enforce game ownership
- Twenty-move limit and hint unlock/one-use rules from the supplied game engine
- Persistent LangGraph state using PostgreSQL checkpoints
- Persisted game records and history
- All-time, monthly and weekly leaderboard from completed games

## Notes before deployment

1. Set a strong `JWT_SECRET`; never commit either `.env` file.
2. Configure SMTP before using password reset outside local development.
3. Add HTTPS, reverse-proxy limits, monitoring and rate limiting before public deployment. This classroom starter does not yet include a distributed login rate limiter.
4. The LangGraph Postgres checkpointer stores graph state/checkpoints. The `games` table stores ownership, category, status, move count and a queryable history copy. Both use the same thread ID.
5. Use a managed PostgreSQL backup strategy. Do not expose the database port publicly.
6. The game secret is kept server-side and only returned after the game is won or lost.

## Existing project files

The original Python files are included in `backend/twenty/`. A small correction was made in `llm.py` so it calls `openai_settings()` rather than treating the function itself as a settings dictionary.
