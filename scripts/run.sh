#!/usr/bin/env bash
# Start the API (:8000) and the dashboard (:3000). Ctrl+C stops both.
# MODE=dev (default) uses `next dev`; MODE=prod builds and runs `next start`.
set -euo pipefail
cd "$(dirname "$0")/.."
API_PORT="${API_PORT:-8000}"; WEB_PORT="${WEB_PORT:-3000}"; MODE="${MODE:-dev}"
(cd backend && exec ../.venv/bin/uvicorn alaap.api.main:app --port "$API_PORT") &
API_PID=$!
trap 'kill $API_PID 2>/dev/null || true' EXIT INT TERM
cd dashboard
export NEXT_PUBLIC_API_URL="${NEXT_PUBLIC_API_URL:-http://localhost:$API_PORT}"
if [ "$MODE" = "prod" ]; then npm run build && npx next start -p "$WEB_PORT"; else npx next dev -p "$WEB_PORT"; fi
