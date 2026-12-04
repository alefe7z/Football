#!/usr/bin/env bash
# Create the initial task issues (tools/collab/issues_iniciais.json) on GitHub,
# skipping any whose title already exists. Needs `gh` with access to the repo
# and Issues enabled in the repository settings.
#
# Usage: tools/collab/criar_issues.sh [--dry-run]
set -euo pipefail

root="$(git rev-parse --show-toplevel)"
repo="$(git -C "$root" remote get-url origin | sed -E 's#.*github\.com[:/]##; s#\.git$##; s#^.*/git/##')"
dry_run=false
[[ "${1:-}" == "--dry-run" ]] && dry_run=true

if [[ "$(gh api "repos/$repo" --jq '.has_issues')" != "true" ]]; then
  echo "Issues are disabled in $repo: enable them in Settings > General > Features." >&2
  exit 1
fi

existing="$(gh api "repos/$repo/issues?state=all&per_page=100" --paginate \
  --jq '.[] | select(.pull_request | not) | .title')"

python3 - "$root/tools/collab/issues_iniciais.json" <<'PY' |
import json, sys
for issue in json.load(open(sys.argv[1], encoding="utf-8")):
    print(json.dumps(issue, ensure_ascii=False))
PY
while IFS= read -r line; do
  title="$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["title"])' "$line")"
  if grep -Fxq -- "$title" <<< "$existing"; then
    echo "exists:  $title"
    continue
  fi
  if $dry_run; then
    echo "create:  $title"
    continue
  fi
  printf '%s' "$line" | gh api -X POST "repos/$repo/issues" --input - --jq '"created: #\(.number) \(.title)"'
done
