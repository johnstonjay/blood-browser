#!/usr/bin/env bash
# Run a command with a time limit. If it hangs or fails, print the tail and try once more.
# Write the command output to a file. A pipe stays open when a detached child keeps
# stdout, and the job then runs until GitHub cancels it.
set -euo pipefail
seconds=$1
shift
log=$(mktemp)
attempt=1
status=1
while (( attempt <= 2 )); do
  echo "attempt $attempt of 2, limit ${seconds}s: $*"
  : > "$log"
  set +e
  timeout --signal=TERM --kill-after=30 "$seconds" "$@" >"$log" 2>&1 &
  pid=$!
  tail -n +1 -f --pid="$pid" "$log" &
  tailpid=$!
  wait "$pid"
  status=$?
  wait "$tailpid" || true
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
