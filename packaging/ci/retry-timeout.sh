#!/usr/bin/env bash
# Run a command with a time limit. If it hangs or fails, print the tail and try once more.
set -euo pipefail
seconds=$1
shift
log=$(mktemp)
attempt=1
while (( attempt <= 2 )); do
  echo "attempt $attempt of 2, limit ${seconds}s: $*"
  set +e
  timeout --signal=TERM --kill-after=30 "$seconds" "$@" 2>&1 | tee "$log"
  status=${PIPESTATUS[0]}
  set -e
  if (( status == 0 )); then
    rm -f "$log"
    exit 0
  fi
  echo "attempt $attempt exited $status"
  echo "last output before the failure or timeout:"
  tail -n 40 "$log"
  attempt=$((attempt + 1))
done
rm -f "$log"
exit "$status"
