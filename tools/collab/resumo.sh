#!/usr/bin/env bash
# Start-of-session briefing for an AI agent (or a person) joining the work:
# what the other agents did since you last looked, what is open, and what was
# left for you. Read-only: it never changes the working tree.
#
# Usage: tools/collab/resumo.sh [days]      (default: the last 14 days)
set -euo pipefail

days="${1:-14}"
if [[ ! "$days" =~ ^[0-9]{1,3}$ ]]; then
  echo "usage: $0 [days]" >&2
  exit 2
fi
root="$(git rev-parse --show-toplevel)"
cd "$root"
diary="docs/colaboracao/DIARIO.md"

agent_of() {  # agent behind a commit, from its author and trailers
  local text
  text="$(git log -1 --format='%an %ae%n%b' "$1")"
  case "$text" in
    *[Cc]laude*|*anthropic*) echo "Claude" ;;
    *[Cc]odex*|*[Cc]hat[Gg][Pp][Tt]*|*openai*) echo "ChatGPT" ;;
    *) echo "humano" ;;
  esac
}

owner_of_branch() {  # the agent a branch belongs to: by its name, else by its last commit
  case "${1#origin/}" in
    claude/*) echo "Claude" ;;
    chatgpt/*|codex/*) echo "ChatGPT" ;;
    *) agent_of "$1" ;;
  esac
}

echo "=== Resumo da colaboração ($(date -u '+%Y-%m-%d %H:%M UTC')) ==="
echo
git fetch --quiet origin 2>/dev/null || echo "(sem acesso ao remoto: usando o que já está baixado)"
default_branch="master"
git rev-parse --verify --quiet "origin/$default_branch" >/dev/null || default_branch="main"

echo "--- Branch atual: $(git rev-parse --abbrev-ref HEAD)"
if git rev-parse --verify --quiet "origin/$default_branch" >/dev/null; then
  behind="$(git rev-list --count "HEAD..origin/$default_branch")"
  ahead="$(git rev-list --count "origin/$default_branch..HEAD")"
  echo "    $ahead commit(s) à frente e $behind atrás de origin/$default_branch"
  if [[ "$behind" -gt 0 ]]; then
    echo "    ATENÇÃO: atualize antes de trabalhar: git merge origin/$default_branch"
  fi
fi
echo

echo "--- Entrou no $default_branch nos últimos $days dias (por agente)"
if git rev-parse --verify --quiet "origin/$default_branch" >/dev/null; then
  found=0
  while read -r sha; do
    [[ -z "$sha" ]] && continue
    found=1
    printf '    %-8s %s  %s\n' "$(agent_of "$sha")" "$(git log -1 --format='%ad' --date=short "$sha")" \
      "$(git log -1 --format='%s' "$sha")"
  done < <(git log --since="$days days ago" --no-merges --format='%H' "origin/$default_branch" | head -40)
  [[ "$found" -eq 0 ]] && echo "    (nada)"
fi
echo

echo "--- Branches ainda fora do $default_branch (de qualquer agente ou pessoa)"
git fetch --quiet origin '+refs/heads/*:refs/remotes/origin/*' 2>/dev/null || true
for ref in $(git for-each-ref --sort=-committerdate --format='%(refname:short)' refs/remotes/origin); do
  [[ "$ref" == "origin/HEAD" || "$ref" == "origin/$default_branch" || "$ref" == "origin" ]] && continue
  n="$(git rev-list --count "origin/$default_branch..$ref" 2>/dev/null || echo 0)"
  if [[ "$n" -gt 0 ]]; then
    owner="$(owner_of_branch "$ref")"
    printf '    %-8s %s: %s commit(s); último %s\n' "$owner" "${ref#origin/}" "$n" \
      "$(git log -1 --format='%ad: %s' --date=short "$ref")"
    # commits by another agent on a branch that belongs to one (see PROTOCOLO.md)
    if [[ "$owner" != "humano" ]]; then
      others=0
      while read -r sha; do
        [[ -n "$sha" && "$(agent_of "$sha")" != "$owner" ]] && others=$((others + 1))
      done < <(git rev-list --no-merges "origin/$default_branch..$ref")
      if [[ "$others" -gt 0 ]]; then
        echo "             ATENÇÃO: $others commit(s) de outro agente neste branch do $owner"
      fi
    fi
  fi
done
echo

echo "--- Pull requests abertos"
if command -v gh >/dev/null 2>&1; then
  repo="$(git remote get-url origin | sed -E 's#.*github\.com[:/]##; s#\.git$##; s#^.*/git/##')"
  gh api "repos/$repo/pulls?state=open&per_page=20" \
    --jq '.[] | "    #\(.number) \(.head.ref) -> \(.base.ref): \(.title)"' 2>/dev/null ||
    echo "    (não consegui consultar o GitHub daqui)"
  echo
  echo "--- Issues abertas por agente"
  gh api "repos/$repo/issues?state=open&per_page=50" \
    --jq '.[] | select(.pull_request | not) | "    #\(.number) [\([.labels[].name] | join(", "))] \(.title)"' 2>/dev/null ||
    echo "    (não consegui consultar o GitHub daqui)"
else
  echo "    (gh não instalado: veja os PRs e issues no GitHub)"
fi
echo

echo "--- Últimas entradas do diário ($diary)"
if [[ -f "$diary" ]]; then
  awk '/^## [0-9]{4}-[0-9]{2}-[0-9]{2}/{n++} n>=1 && n<=3' "$diary" | sed 's/^/    /'
fi
echo

echo "--- Recados deixados para o próximo agente"
if [[ -f "$diary" ]]; then
  grep -E '^- Recado' "$diary" | head -5 | sed 's/^/    /' || true
fi
echo
echo "Depois de ler: reserve sua tarefa (issue com sua etiqueta) e siga docs/colaboracao/PROTOCOLO.md."
