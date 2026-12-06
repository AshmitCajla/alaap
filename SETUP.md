# Alaap: setup from a fresh clone

Tested on macOS (Apple Silicon) with Python 3.12 and Node 22, on branch `recovery/dec-2026`.
CI uses the same versions (`.github/workflows/ci.yml`).

## A. Prerequisites
- Git
- Python **3.12** (`python3.12 --version`). Newer versions are untested.
- Node **22** and npm (`node --version`)
- Optional: PostgreSQL 16, for the Postgres concurrency tests and production-like runs. Local development uses SQLite.
- Optional: Docker, for the production stack in [DEPLOY.md](DEPLOY.md).

## B. Clone
```bash
git clone https://github.com/AshmitCajla/alaap.git && cd alaap
git checkout recovery/dec-2026      # the recovered Dec 2026 work; `main` is the last pushed state
```

## C. Install
```bash
scripts/setup.sh          # PY=python3.12 by default
```
This does the following:
- Creates `.venv` and installs `backend/requirements.lock.txt`, then `backend/requirements-dev.txt`.
- Copies `backend/.env.example` to `backend/.env` if that file is missing.
- Seeds the demo data.
- Runs `npm ci` in `dashboard/`.

To do it by hand:
```bash
python3.12 -m venv .venv
.venv/bin/pip install -r backend/requirements.lock.txt -r backend/requirements-dev.txt
cp backend/.env.example backend/.env
(cd backend && ../.venv/bin/python -m alaap.seed --demo-data)
(cd dashboard && npm ci)
```

## D. Configuration
`backend/.env` is gitignored, so never commit it. Every key is optional for local development:

| Variable | Without it |
|---|---|
| `GEMINI_API_KEY` (or `LLM_PROVIDER=groq` + `GROQ_API_KEY`, or `ollama`) | Chat replies with a "not connected" notice |
| `GNANI_API_KEY` | Text only; the widget uses the browser's speech |
| `WHATSAPP_*` | Messages stay in the dashboard outbox as "logged" |
| `EXOTEL_*` | Phone calls are refused; use the widget's Call button |
| `RAZORPAY_*` | Payment links open a test page |
| `SECRET_KEY` | The example value is fine locally. Production refuses weak secrets |

The dashboard reads `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).
For production configuration, see `.env.production.example` and [DEPLOY.md](DEPLOY.md).

## E. Database / infrastructure
- **Local:** SQLite at `backend/data/alaap.db`, which is created automatically. `python -m alaap.seed --demo-data` adds 3 demo shops.
- **Postgres:** set `DATABASE_URL=postgresql+psycopg://USER:PASS@HOST:5432/DB`, then run the seed command.
- **Tests:** `TEST_POSTGRES_URL` enables the 2 Postgres concurrency tests. Without it they are skipped.

## F. Run
```bash
scripts/run.sh                 # API :8000 + dashboard (next dev) :3000
MODE=prod scripts/run.sh       # next build + next start
```

## G. Verify
```bash
scripts/verify.sh              # pytest, list demo businesses, dashboard production build
curl -s localhost:8000/health  # {"ok":true,"env":"development",...}
```
- Open http://localhost:3000/login and sign in as `owner@glow.demo` with password `demo1234`. These are development-only demo credentials.
- You should see the "Good morning, Harpreet" dashboard.
- The customer page is at http://localhost:8000/c/glow-salon.

Common failures are listed in [RUNBOOK.md](RUNBOOK.md).
