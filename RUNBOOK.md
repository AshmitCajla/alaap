# Alaap runbook

## H. Common failures
| Symptom | Cause / fix |
|---|---|
| Startup warnings such as "no LLM key", "GNANI off", "Exotel refused" | Expected without keys. See SETUP §D |
| Chat answers "not connected" | No LLM key. Set `GEMINI_API_KEY` in `backend/.env` and restart the API |
| Dashboard login fails / network error | The API is not on :8000, or `NEXT_PUBLIC_API_URL` is wrong. Check `curl localhost:8000/health` |
| `Address already in use` | Another process holds :8000 or :3000. Use `API_PORT=8001 WEB_PORT=3001 scripts/run.sh` |
| 2 tests skipped | The Postgres tests need `TEST_POSTGRES_URL`. This is expected |
| `pip` fails to build wheels | Wrong Python. Use 3.12 (`PY=python3.12 scripts/setup.sh`) |
| Production API exits at start | Expected guardrails: weak secret, SQLite, a non-https `PUBLIC_URL`, or unverifiable webhooks. Run `python -m alaap.admin check` |

## I. Usage
- **Owner dashboard (:3000):** bookings, conversations, outbox, offers, settings and channels, and the share kit.
- **Customer page `/c/<slug>`:** chat and the voice widget.
- **Admin CLI** (run from `backend/`):
  - `python -m alaap.admin businesses` lists the shops.
  - `python -m alaap.admin check` runs the config checks.
  - `seed-demo` loads the demo data.
- **Demo video tooling:** in `demo/`. See [DEMO_VIDEO.md](DEMO_VIDEO.md).

## J. Recovery
- **Reset local data:** stop the API, delete `backend/data/alaap.db`, then re-run `python -m alaap.seed --demo-data`.
- **Rebuild the environment:** `rm -rf .venv dashboard/node_modules dashboard/.next && scripts/setup.sh`.
- **Recovered work:** the uncommitted Dec 2026 work is on branch `recovery/dec-2026`. Merge it into `main` after review.
- **Not in Git, by design:**
  - Real `backend/.env` keys (kept outside the repo)
  - `backend/data/` (the local DB)
  - `private/` drafts
  - Regenerable demo frames and builds
- **Production backups** are covered in DEPLOY.md: daily Postgres dumps by the compose `backup` service.
