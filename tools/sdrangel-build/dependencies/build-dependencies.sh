#!/usr/bin/env bash
set -euo pipefail

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

LOGDIR="${XDG_STATE_HOME:-$HOME/.local/state}/sdrangel-build"

umask 077
mkdir -p "$LOGDIR"

LOG=$(mktemp \
    "$LOGDIR/dependencies-$(date +%Y%m%d-%H%M%S)-XXXXXX.log")

printf 'Log: %s\n' "$LOG"

set +e

python3 -B -u "$HERE/dependency_manager.py" "$@" \
    2>&1 | tee "$LOG"

RESULT=("${PIPESTATUS[@]}")

set -e

if (( RESULT[1] != 0 )); then
    echo "ERROR: Cannot write build log" >&2
    exit 1
fi

printf '\nExit status: %s\n' "${RESULT[0]}" | tee -a "$LOG"

exit "${RESULT[0]}"
