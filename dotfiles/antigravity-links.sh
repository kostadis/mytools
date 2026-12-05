#!/usr/bin/env bash
# Make ~/.gemini/config match the Antigravity link set, so every machine runs
# the same global rules, custom agents, and skills.
#
#   antigravity-links.sh           check only; exit 1 if this machine has drifted
#   antigravity-links.sh --apply   create or repair the links and seed mcp_config.json
#
# --apply only ever fills a gap or replaces a symlink. A real file or directory
# where a link belongs is reported and left alone. mcp_config.json is kept as a
# real per-machine file (never symlinked into this public repo) and is seeded
# from antigravity/mcp_config.json only when missing or empty.
#
# AGY_CONFIG_HOME and REPO_ANTIGRAVITY override the two roots so this can be
# tested against scratch directories.
set -euo pipefail

REPO=${REPO_ANTIGRAVITY:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/antigravity}
LIVE=${AGY_CONFIG_HOME:-$HOME/.gemini/config}

LINKS=(AGENTS.md skills agents)

same_target() { [ "$(readlink -f "$1")" = "$(readlink -f "$2")" ]; }

state() {
  local dst=$LIVE/$1 want=$REPO/$1
  if [ -L "$dst" ]; then
    if same_target "$dst" "$want"; then echo ok; else echo "wrong (-> $(readlink "$dst"))"; fi
  elif [ -e "$dst" ]; then
    echo real
  else
    echo missing
  fi
}

mcp_state() {
  local dst=$LIVE/mcp_config.json
  if [ -L "$dst" ]; then
    echo symlink
  elif [ ! -e "$dst" ]; then
    echo missing
  elif [ ! -s "$dst" ]; then
    echo empty
  else
    echo ok
  fi
}

apply=false
[ "${1:-}" = "--apply" ] && apply=true
[ -d "$REPO" ] || { echo "repo dir not found: $REPO" >&2; exit 2; }
if $apply; then
  mkdir -p "$LIVE"
fi

drift=0
for p in "${LINKS[@]}"; do
  s=$(state "$p")
  if [ "$s" != ok ] && $apply; then
    case $s in
      missing) mkdir -p "$(dirname "$LIVE/$p")"; ln -s "$REPO/$p" "$LIVE/$p" ;;
      wrong*)  unlink "$LIVE/$p"; ln -s "$REPO/$p" "$LIVE/$p" ;;
      real)
        echo "  refusing: $LIVE/$p is a real file or directory; merge it into the repo or move it aside" ;;
    esac
    s=$(state "$p")
  fi
  printf '%-8s %s\n' "${s%% *}" "$p"
  if [ "$s" != ok ]; then drift=1; fi
done

if [ -f "$REPO/mcp_config.json" ]; then
  ms=$(mcp_state)
  if [ "$ms" != ok ] && $apply; then
    case $ms in
      missing|empty)
        install -m 0600 "$REPO/mcp_config.json" "$LIVE/mcp_config.json" ;;
      symlink)
        echo "  refusing: $LIVE/mcp_config.json is a symlink; keep it a real per-machine file so secrets stay out of git" ;;
    esac
    ms=$(mcp_state)
  fi
  printf '%-8s %s\n' "$ms" "mcp_config.json (per-machine)"
  if [ "$ms" != ok ]; then drift=1; fi
fi

if [ "$drift" = 0 ]; then
  echo "symmetric: $LIVE matches the repo Antigravity config"
elif $apply; then
  echo "still drifted: see the refusals above" >&2
  exit 1
else
  echo "drifted: run with --apply (it never overwrites a real file)" >&2
  exit 1
fi
