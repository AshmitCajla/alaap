#!/usr/bin/env bash
# One-time local setup: Python venv, backend deps, dashboard deps, local .env, demo data.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-python3.12}"
"$PY" -c 'import sys; assert sys.version_info[:2] >= (3, 12), "Python 3.12+ required"'
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
if [ "${LOCKED:-1}" = "1" ]; then
  .venv/bin/pip install -q -r backend/requirements.lock.txt
fi
.venv/bin/pip install -q -r backend/requirements-dev.txt
[ -f backend/.env ] || { cp backend/.env.example backend/.env; echo "Created backend/.env from the example (no keys set)."; }
(cd backend && ../.venv/bin/python -m alaap.seed --demo-data)
(cd dashboard && npm ci)
echo "Setup done. Start with: scripts/run.sh"
