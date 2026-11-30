#!/usr/bin/env bash
# Show the batch status every ten seconds, or once for a noninteractive snapshot.
set -euo pipefail
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runner="$script_dir/../source-selector/target/release/rpg-source-select"
state=${RPG_BATCH_STATE:-"$HOME/.local/state/rpg-library/drivethru.sqlite"}
case "$#:${1:-}" in
    0:) exec watch -n 10 -x "$runner" library-batch status --state "$state" ;;
    1:--once) exec "$runner" library-batch status --state "$state" ;;
    1:--help) echo "Usage: $0 [--once]" ;;
    *) echo "Usage: $0 [--once]" >&2; exit 2 ;;
esac
