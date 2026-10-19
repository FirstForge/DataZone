#!/bin/zsh
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f .env || ! -d node_modules || ! -d .venv ]]; then
  echo '请先运行：python3 scripts/setup.py'
  exit 1
fi
docker compose --env-file .env -f infra/compose.yaml up -d --wait --wait-timeout 180
npm run build
npm run desktop
