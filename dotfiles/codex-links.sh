#!/usr/bin/env bash
# Keep the repository-owned entries in ~/.codex/skills and ~/.codex/AGENTS.md
# linked to this checkout.
#
#   codex-links.sh           check only; exit 1 on missing or wrong links
#   codex-links.sh --apply   create missing links and repair wrong symlinks
#
# Real files and directories are never overwritten. Extra live entries are not
# managed: Codex system skills and separately installed personal skills coexist
# in the real ~/.codex/skills directory.
set -euo pipefail

REPO=${REPO_CODEX:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/codex}
CODEX_ROOT=${CODEX_HOME:-$HOME/.codex}
MANAGE_AGENTS=true
if [ -n "${CODEX_SKILLS_HOME:-}" ]; then
  LIVE=$CODEX_SKILLS_HOME
  MANAGE_AGENTS=false
else
  LIVE=$CODEX_ROOT/skills
fi

same_target() { [ "$(readlink -f "$1")" = "$(readlink -f "$2")" ]; }

state_pair() {
  local dst=$1 want=$2
  if [ -L "$dst" ]; then
    if same_target "$dst" "$want"; then echo ok; else echo "wrong (-> $(readlink "$dst"))"; fi
  elif [ -e "$dst" ]; then
    echo real
  else
    echo missing
  fi
}

apply=false
[ "${1:-}" = "--apply" ] && apply=true
[ -d "$REPO/skills" ] || { echo "repo skills dir not found: $REPO/skills" >&2; exit 2; }
mkdir -p "$LIVE"
if $MANAGE_AGENTS; then
  mkdir -p "$CODEX_ROOT"
fi

LINKS=()
while IFS= read -r p; do
  if [ -d "$REPO/skills/$p" ]; then
    LINKS+=("$p")
  fi
done < <(find "$REPO/skills" -mindepth 1 -maxdepth 1 \( -type d -o -type l \) -printf '%f\n' | sort)
[ "${#LINKS[@]}" -gt 0 ] || { echo "no repository-owned Codex skills found" >&2; exit 2; }

drift=0
for p in "${LINKS[@]}"; do
  dst="$LIVE/$p"
  want="$REPO/skills/$p"
  s=$(state_pair "$dst" "$want")
  if [ "$s" != ok ] && $apply; then
    case $s in
      missing) ln -s "$want" "$dst" ;;
      wrong*) unlink "$dst"; ln -s "$want" "$dst" ;;
      real) echo "  refusing: $dst is a real file or directory; move it aside or merge it first" ;;
    esac
    s=$(state_pair "$dst" "$want")
  fi
  printf '%-8s %s\n' "${s%% *}" "$p"
  if [ "$s" != ok ]; then drift=1; fi
done

if $MANAGE_AGENTS && [ -f "$REPO/AGENTS.md" ]; then
  dst="$CODEX_ROOT/AGENTS.md"
  want="$REPO/AGENTS.md"
  s=$(state_pair "$dst" "$want")
  if [ "$s" != ok ] && $apply; then
    case $s in
      missing) ln -s "$want" "$dst" ;;
      wrong*) unlink "$dst"; ln -s "$want" "$dst" ;;
      real) echo "  refusing: $dst is a real file or directory; move it aside or merge it first" ;;
    esac
    s=$(state_pair "$dst" "$want")
  fi
  printf '%-8s %s\n' "${s%% *}" "AGENTS.md"
  if [ "$s" != ok ]; then drift=1; fi
fi

if [ "$drift" = 0 ]; then
  echo "symmetric: repository-owned Codex config and skills point to this checkout"
elif $apply; then
  echo "still drifted: see the refusals above" >&2
  exit 1
else
  echo "drifted: run with --apply (it never overwrites a real file or directory)" >&2
  exit 1
fi
