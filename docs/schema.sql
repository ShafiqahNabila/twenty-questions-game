-- PostgreSQL starter schema for the account, player profile and game history.
-- Store passwords as Argon2id/bcrypt hashes only.
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS players (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email TEXT NOT NULL UNIQUE,
  username VARCHAR(24) NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  game_id VARCHAR(16) NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS games (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  player_id UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  langgraph_thread_id TEXT NOT NULL UNIQUE,
  secret_id TEXT NOT NULL,
  category TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'playing' CHECK (status IN ('playing','won','lost')),
  moves_used SMALLINT NOT NULL DEFAULT 0 CHECK (moves_used BETWEEN 0 AND 20),
  hint_used BOOLEAN NOT NULL DEFAULT FALSE,
  history JSONB NOT NULL DEFAULT '[]'::jsonb,
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at TIMESTAMPTZ,
  CHECK ((status = 'playing' AND completed_at IS NULL) OR (status <> 'playing' AND completed_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS games_player_started_idx ON games(player_id, started_at DESC);
CREATE INDEX IF NOT EXISTS games_completed_status_idx ON games(status, completed_at DESC);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  player_id UUID NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TIMESTAMPTZ NOT NULL,
  used_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS password_reset_player_idx ON password_reset_tokens(player_id);

-- The durable LangGraph checkpointer should persist its own checkpoint tables.
-- Do not rely on this games.history column alone if you need to resume graph state;
-- keep the game row and LangGraph checkpoint thread ID in sync transactionally.
