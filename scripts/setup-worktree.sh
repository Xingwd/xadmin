#!/usr/bin/env bash
# 在新建的 git worktree 中补齐环境：
# 若缺少 .env 则从主工作区复制，依赖一致时链接主工作区 node_modules，否则在 worktree 内安装；并同步后端依赖。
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

# 只有主检出的依赖与当前分支完全一致时才能复用它的 node_modules（不同分支可能依赖不同前端栈）。
deps_compatible_with_main() {
    [ -d "$MAIN_ROOT/node_modules" ] \
        && [ -d "$MAIN_ROOT/frontend/node_modules" ] \
        && cmp -s "$ROOT/package.json" "$MAIN_ROOT/package.json" \
        && cmp -s "$ROOT/bun.lock" "$MAIN_ROOT/bun.lock" \
        && cmp -s "$ROOT/frontend/package.json" "$MAIN_ROOT/frontend/package.json"
}

if [ ! -e "$ROOT/node_modules" ]; then
    if deps_compatible_with_main; then
        ln -s "$MAIN_ROOT/node_modules" "$ROOT/node_modules"
        ln -s "$MAIN_ROOT/frontend/node_modules" "$ROOT/frontend/node_modules"
        echo "linked node_modules -> $MAIN_ROOT/node_modules"
    else
        (cd "$ROOT" && bun install --frozen-lockfile)
    fi
fi

# 重建期前端产物目录尚未生成，但 app.main 在导入时会要求该目录存在（被 .gitignore 忽略）。
mkdir -p "$ROOT/backend/app/frontend"

# 优先离线同步（uv 缓存已有完整依赖，受限网络下避免连 PyPI 超时）；失败再联网。
(cd "$ROOT/backend" && (uv sync --offline || uv sync))
echo "worktree ready: $ROOT"
