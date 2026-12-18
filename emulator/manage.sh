#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ "${1:-}" == --slot ]]; then
  export HARMONY_SLOT="${2:?--slot requires 0, 1, 2 or 3}"
  shift 2
fi
action="${1:-status}"
if (($#)); then shift; fi
case "$action" in
  start) exec python3 "$root/launch.py" boot "$@" ;;
  build) exec bash "$root/build.sh" "$@" ;;
  *) exec python3 "$root/launch.py" "$action" "$@" ;;
esac
