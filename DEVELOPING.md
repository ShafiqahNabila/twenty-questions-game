# Developing Twenty Questions

Players use the installer (see [README.md](README.md)). This page is for people who change the code.

## Getting the code

- **Collaborator:** the owner adds you under *Settings → Collaborators* on GitHub, and you accept the invitation.
  Then run `git clone <repo-url>`.
- **Outside contributor:** fork the repository on GitHub, clone your fork, and open a pull request to the original.

## Run it from source

You need **Python 3.12** and **Node.js 22 LTS** (20 or newer works). You do not need Docker or a database server, because
the database is an SQLite file. Run every command from the project folder. The game needs **two terminal windows**.

1. Copy the settings template and fill it in. Never share or commit `.env`.

   | Windows (PowerShell) | Linux |
   |---|---|
   | `Copy-Item .env.example .env` | `cp .env.example .env` |

   Set `OPENAI_API_KEY=` and `OPENAI_MODEL=` (for example `gpt-6-luna`; use a model your OpenAI project is allowed to call). To play for free with the simple stand-in
   host, set `OPENAI_MODEL=practice` and leave the key empty.
   Tip: set `TWENTY_DATA_DIR=./.devdata` so your development database is kept apart from an installed game's data.

2. Install the backend (once):

   | Windows (PowerShell) | Linux |
   |---|---|
   | `py -3.12 -m venv .venv` | `python3.12 -m venv .venv` |
   | `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | `.venv/bin/python -m pip install -r requirements.txt` |

3. **Terminal 1:** start the backend on `127.0.0.1:8401`.

   | Windows (PowerShell) | Linux |
   |---|---|
   | `.\.venv\Scripts\python.exe -m twenty.api` | `.venv/bin/python -m twenty.api` |

4. **Terminal 2:** start the page. Run `npm install` the first time only.

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

5. Open **http://localhost:3010**.

To try the installed layout without building an installer, run `npm run generate` in `frontend/` and then
`python -m twenty.launcher`. The backend then serves the built page itself on one address.

## Tests

| Windows (PowerShell) | Linux |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | `.venv/bin/python -m pytest -q` |

The tests run in practice mode (`OPENAI_MODEL=practice`), so they make no OpenAI calls and cost nothing. Each test gets
its own temporary database. All tests must pass before you open a pull request.

| File | Covers |
|---|---|
| `tests/test_game.py` | rules, guesses, practice host, 20-move limit, hint rules, unreadable replies become *unclear*, input length |
| `tests/test_accounts.py` | registration, unique and unchangeable game ID, case-insensitive email and username, login, sessions, password change and reset, saved games, leaderboard, settings file permissions |
| `tests/test_api.py` | the HTTP layer: Host and Origin checks, HttpOnly cookie, a full game with the secret hidden, game ownership, setup endpoints (local only, key never returned), rejected key message |

## The cost and speed report

`python -m twenty.report --runs 20` plays 20 full games against your real model (19 paid calls per game) and writes
`reports/cost_report_<date>_<time>.md` and `.csv`. Set `OPENAI_PRICE_INPUT_PER_M` and `OPENAI_PRICE_OUTPUT_PER_M` in
`.env` first. Then copy the two files to `submission/cost_report.md` and `submission/cost_report.csv`, and update
`submission/estimate.md` and the cost line in `README.md`. The report is a developer tool and is not part of the
installer.

## Build the installers

Each installer is built **on its own operating system**, because PyInstaller does not cross-compile. The build scripts
in `installer/` do four things: build the page with `nuxt generate`, bundle Python and every library with PyInstaller
(`installer/twenty.spec`), and then package the result.

| | Windows | Linux |
|---|---|---|
| Needs | Python 3.12, Node.js 22, [Inno Setup 6](https://jrsoftware.org/isdl.php) | Python 3.12, Node.js 22, curl (downloads `appimagetool` once) |
| Command | `.\installer\build_windows.ps1 -Version 1.0.0` | `./installer/build_linux.sh 1.0.0` |
| Result | `dist\TwentyQuestions-Setup-1.0.0.exe` | `dist/TwentyQuestions-1.0.0.AppImage` |

The installer contains the bundled Python runtime, the built page and the icon. It does **not** contain `.env`, a key,
test accounts, databases, `tests/` or `reports/`.

**Releasing:** push a tag such as `v1.0.0` (`git tag v1.0.0`, then `git push origin v1.0.0`). The workflow
`.github/workflows/release.yml` runs the tests and builds on a Windows runner and an Ubuntu 22.04 runner. It then
attaches both files to a GitHub Release for that tag. You can also run it by hand from the *Actions* tab
(*workflow_dispatch*), which builds the files as downloadable artifacts without making a release.

**Before every release**, test both installers on clean machines (no Python, Node.js or Docker), as a player would. Use
the checklist in the submission guide, section 7.

Check that no key slipped into a build: `Select-String -Path dist\* -Pattern 'sk-'` on Windows, or
`grep -c 'sk-proj\|sk-[A-Za-z0-9]\{20\}' dist/*` on Linux.

## Working rules

1. Never work on `main`. Run `git switch -c feature/<short-name>`, commit in small steps, push the branch and open a pull
   request.
2. Never commit `.env`, `reports/`, `node_modules/`, `build/`, `dist/`, installer files, databases or a key. Before you
   push, run both checks below. Each must print nothing.

   ```powershell
   git ls-files | Select-String -Pattern '(^|/)\.env$'
   git grep -n -I -E "sk-[A-Za-z0-9_-]{20,}"
   ```

   On Linux: `git ls-files | grep -E '(^|/)\.env$'` and the same `git grep` line.
3. A pull request says what changed and how you checked it. Another team member reviews it before it is merged.
4. New settings go in `.env.example` with an empty value. The real value stays in your own `.env`, or in the player's
   `settings.json` for the installed game. Add the name to `NAMES` in `twenty/settings.py` if the pop-up should save it.
5. If a key was ever committed, deleting the file is not enough, because it stays in the git history. **Revoke the key at
   OpenAI and create a new one**, then clean the history or start a fresh repository.

## Where things live

| To change | Edit |
|---|---|
| The secrets, their facts, the 20-question and hint rules, the practice host | `twenty/rules.py`, `twenty/practice.py` |
| The host's prompts and the game flow (ask, guess, hint, out of questions) | `twenty/graph.py` |
| Which model is called, and how calls are timed and counted | `twenty/llm.py`, `twenty/meter.py` |
| Saving game state, locks, what the player may see | `twenty/game.py` |
| Accounts, sessions, password reset, saved games, leaderboard | `twenty/accounts.py`, `twenty/db.py` |
| Reset emails | `twenty/mailer.py` |
| The settings file and the settings loader | `twenty/settings.py` |
| Web endpoints, the setup endpoints, serving the built page | `twenty/api.py`, then allow the path in `frontend/server/api/[...path].ts` |
| The launcher window of the installed game | `twenty/launcher.py` |
| The first-run settings pop-up | `frontend/app/components/SetupDialog.vue`, `frontend/app/composables/useSetup.ts` |
| The game screen and the win animation | `frontend/app/pages/play.vue`, `frontend/app/components/WinCelebration.vue` |
| Login, register, forgot and reset password | `frontend/app/pages/auth/` |
| Leaderboard, profile, overview | `frontend/app/pages/leaderboard.vue`, `profile.vue`, `index.vue` |
| Page styles | `frontend/app/assets/css/` |
| Installer scripts and the release workflow | `installer/`, `.github/workflows/release.yml` |
