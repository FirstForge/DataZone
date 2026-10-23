#!/bin/zsh
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f .env || ! -d node_modules || ! -d .venv ]]; then
  echo '请先运行：python3 scripts/setup.py'
  exit 1
fi
docker compose --env-file .env -f infra/compose.yaml up -d --wait --wait-timeout 180
npm run build
mkdir -p .runtime
docker cp datazone-mysql-1:/var/lib/mysql/ca.pem .runtime/mysql-ca.pem
.venv/bin/python -m backend.manage init
.venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 18765 --no-access-log &
api_pid=$!
.venv/bin/python -m backend.tasks &
worker_pid=$!
npm run dev:web &
web_pid=$!
trap 'kill "$api_pid" "$worker_pid" "$web_pid" 2>/dev/null || true' EXIT INT TERM
DATAZONE_DEV=1 npm run desktop
