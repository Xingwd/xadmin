#!/usr/bin/env bash
# 在新建的 git worktree 中补齐环境：
# 若缺少 .env 则从主工作区复制，链接或安装 node_modules，并同步后端依赖。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMMON_DIR="$(cd "$ROOT" && cd "$(git rev-parse --git-common-dir)" && pwd)"
MAIN_ROOT="$(dirname "$COMMON_DIR")"

for f in .env frontend/.env; do
    if [ ! -f "$ROOT/$f" ] && [ -f "$MAIN_ROOT/$f" ]; then
        cp "$MAIN_ROOT/$f" "$ROOT/$f"
        echo "copied $f from $MAIN_ROOT"
    fi
done

if [ ! -e "$ROOT/node_modules" ]; then
    if [ -d "$MAIN_ROOT/node_modules" ]; then
        ln -s "$MAIN_ROOT/node_modules" "$ROOT/node_modules"
        echo "linked node_modules -> $MAIN_ROOT/node_modules"
    else
        (cd "$ROOT" && bun install)
    fi
fi

if [ ! -e "$ROOT/frontend/node_modules" ] && [ -d "$MAIN_ROOT/frontend/node_modules" ]; then
    ln -s "$MAIN_ROOT/frontend/node_modules" "$ROOT/frontend/node_modules"
    echo "linked frontend/node_modules -> $MAIN_ROOT/frontend/node_modules"
fi

(cd "$ROOT/backend" && uv sync --all-packages)
echo "worktree ready: $ROOT"
