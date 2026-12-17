#!/usr/bin/env bash
# 在新建的 git worktree 中补齐环境：
# 若缺少 .env 则从主工作区复制，链接或安装 node_modules，并同步后端依赖。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MAIN_ROOT="$(dirname "$(cd "$ROOT" && git rev-parse --git-common-dir)")"

for f in .env frontend/.env; do
    if [ ! -f "$ROOT/$f" ] && [ -f "$MAIN_ROOT/$f" ]; then
        cp "$MAIN_ROOT/$f" "$ROOT/$f"
        echo "copied $f from $MAIN_ROOT"
    fi
done

# Node 版本由仓库根的 .node-version / .nvmrc 固定（见 AGENTS.md）。只检查，不自动安装：
# fnm/nvm 是非交互 shell 里的可选工具，替用户切换版本比提示他更危险。
WANT_NODE="$(tr -d '[:space:]' < "$ROOT/.node-version" 2>/dev/null || true)"
if [ -n "$WANT_NODE" ] && command -v node >/dev/null 2>&1; then
    HAVE_NODE="$(node --version | sed 's/^v//')"
    if [ "$HAVE_NODE" != "$WANT_NODE" ]; then
        echo "warning: node $HAVE_NODE is active, repo pins $WANT_NODE (run: fnm use / nvm use)"
    fi
fi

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

# 重建期前端产物目录尚未生成，但 app.main 在导入时会要求该目录存在（被 .gitignore 忽略）。
mkdir -p "$ROOT/backend/app/frontend"

(cd "$ROOT/backend" && uv sync)
echo "worktree ready: $ROOT"
