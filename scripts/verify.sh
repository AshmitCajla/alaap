#!/usr/bin/env bash
# Offline checks: backend tests, demo-data listing, dashboard production build.
# Set TEST_POSTGRES_URL=postgresql+psycopg://user:pass@host:port/db to also run the Postgres concurrency tests.
set -euo pipefail
cd "$(dirname "$0")/.."
(cd backend && ../.venv/bin/python -m pytest -q)
(cd backend && ../.venv/bin/python -m alaap.admin businesses)
(cd dashboard && npm run build)
echo "verify: OK"
