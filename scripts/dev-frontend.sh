#!/usr/bin/env bash
# 本地启动前端（Vite），日志同步写入 .dev-logs/frontend.log
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/.dev-logs"
cd "$ROOT/frontend"
bun run dev -- --host "${VITE_HOST:-::}" 2>&1 | tee "$ROOT/.dev-logs/frontend.log"
