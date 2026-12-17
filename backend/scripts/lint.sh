#!/usr/bin/env bash

set -e
set -x

mypy app tests
ty check app tests
ruff check app tests
ruff format app tests --check

# superuser 旁路必须只存在于 core/authorization.py（AGENTS.md / ADR-0001）。
FORBIDDEN=$(grep -rn --include='*.py' "ALL_PERMISSIONS" app | grep -v '^app/core/authorization.py:' || true)
if [ -n "$FORBIDDEN" ]; then
    echo "superuser bypass (ALL_PERMISSIONS) must live in app/core/authorization.py only:" >&2
    echo "$FORBIDDEN" >&2
    exit 1
fi
