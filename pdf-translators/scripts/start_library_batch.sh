#!/usr/bin/env bash
# Start the full library, or resume its frozen inventory after an interruption.
set -euo pipefail
if [[ ${1:-} == --help ]]; then
    echo "Usage: $0 [WORKERS] (default 4)"
    exit 0
fi
workers=${1:-4}
if (( $# > 1 )) || [[ ! $workers =~ ^[1-9][0-9]*$ ]]; then
    echo "Expected one positive worker count." >&2
    exit 2
fi
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runner="$script_dir/../source-selector/target/release/rpg-source-select"
state=${RPG_BATCH_STATE:-"$HOME/.local/state/rpg-library/drivethru.sqlite"}
if [[ -e $state ]]; then
    exec "$runner" library-batch resume --state "$state" --workers "$workers"
fi
mkdir -p -- "$(dirname -- "$state")"
exec "$runner" library-batch start --root "${RPG_LIBRARY_ROOT:-/mnt/winshare}" --state "$state" --workers "$workers"
