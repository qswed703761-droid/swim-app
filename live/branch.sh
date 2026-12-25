#!/usr/bin/env bash
# 把 live-data 分支（即時資料，不影響 main）取出到 data/；沒有就建立空的。
set -euo pipefail
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
if [ -n "$(git ls-remote --heads origin live-data)" ]; then
  git fetch -q --depth 1 origin live-data
  git worktree add -q -B live-data data FETCH_HEAD
else
  git worktree add -q --detach data
  git -C data checkout -q --orphan live-data
  git -C data rm -rfq .
fi
