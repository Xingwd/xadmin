# Upstream Baseline

The initial commit of the long-lived `rebuild/fastapi-nuxt` branch is a verbatim copy of the
local `full-stack-fastapi-template` checkout.

- Source: local clone of `fastapi/full-stack-fastapi-template` at
  `/Users/xingweidong/workspace/work/projects/full-stack-fastapi-template`
- Upstream commit: `7578e890e346fad139e34ce8900fd6b72ef7ccb1` (2026-12-21, "📝 Update release notes")
- Upstream tree hash: `9eab8bf15f31b24090f1f34aa41a112c1e2be470`
- Baseline commit in this repo: `67f595e0c523d0481c68f48ec6b2936dd5cc3404`
  ("chore: 以 full-stack-fastapi-template 7578e89 为基座整树复制")

No upstream remote is configured; this is a one-time fork baseline, not a long-lived
tracking branch. Do not add an `upstream` remote.

## Reproduce

Verify the baseline commit tree matches the upstream commit:

```bash
git rev-parse 67f595e^{tree}
# 9eab8bf15f31b24090f1f34aa41a112c1e2be470

git -C /Users/xingweidong/workspace/work/projects/full-stack-fastapi-template \
  rev-parse 7578e89^{tree}
# 9eab8bf15f31b24090f1f34aa41a112c1e2be470
```

Inspect the changes made on top of the baseline:

```bash
git diff --stat 67f595e..HEAD
```

Compare against the upstream commit directly (when a local clone of upstream is available):

```bash
git -C /Users/xingweidong/workspace/work/projects/full-stack-fastapi-template \
  diff --stat 7578e89..HEAD
```
