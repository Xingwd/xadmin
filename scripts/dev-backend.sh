#!/usr/bin/env bash
# 本地启动后端（热重载），日志同步写入 .dev-logs/backend.log
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/.dev-logs"
export POSTGRES_SERVER="${POSTGRES_SERVER:-localhost}"
cd "$ROOT/backend"
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port "${BACKEND_PORT:-8000}" 2>&1 | tee "$ROOT/.dev-logs/backend.log"
