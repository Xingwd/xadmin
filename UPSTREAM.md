# Upstream Baseline

| 项 | 值 |
| --- | --- |
| 上游仓库 | https://github.com/fastapi/full-stack-fastapi-template |
| Pin commit | `a79cf1cd4c4b3884b24a9361844726736ae423fb` |
| Pin tree | `c31cf1f0d15ee39bf84b6fd7726232facfdf8200` |
| Pin 日期 | 2026-12-16 |
| 说明 | 上游 master tip，位于 tag `0.12.0`（`84c5a9e`）之后 86 个提交；上游尚未发布 `0.13.0` |

本仓库 `rebuild/template-nuxt` 分支的第一个提交（`8273ff5`，message 为
`chore: 导入上游 full-stack-fastapi-template 基线（a79cf1c）`）的 tree **逐字节等于**上表
Pin tree，parent 为 `master` tip `b624f8b`（= tag `0.3.0`）。基线提交不混入任何 xadmin
独有文件，因此从第一刻起 `git diff` 就是「有意分叉」的全集。

## 如何复现与上游的差异

```bash
# GitHub 不允许按裸 SHA fetch，必须按分支名取；HTTPS 到 github 不通时可用 SSH URL。
git fetch git@github.com:fastapi/full-stack-fastapi-template.git master
git rev-parse FETCH_HEAD          # 必须是 a79cf1cd4c4b3884b24a9361844726736ae423fb
git diff FETCH_HEAD..HEAD         # = 本项目的全部「有意分叉」
```

只比对基线那一刻：`git diff FETCH_HEAD 8273ff5` 应为空。

## 已删除项

基线提交本身尚无删除。上游演示内容与模板自维护 workflow 的删除在
`chore: 删除上游演示内容并搭起 Nuxt 空骨架` 中落地，届时逐条登记于此：

<!-- 逐条：路径 → 原因 -->

## 已改动项

基线提交本身无改动。此后对本就不属于上游的文件（`AGENTS.md`、`CODING_STANDARDS.md`、
`GLOSSARY.md`、`UPSTREAM.md`、`docs/`）的维护不算上游改动；对上游已有文件的修改逐条登记于此：

<!-- 逐条：路径 → 改了什么 → 为什么 -->

## 与上游的关系

一次性现代化后**有意分叉**，不长期跟踪上游。不配置 `upstream` remote。
本文件是这条决定的唯一登记处；决策背景见 issue #37。
