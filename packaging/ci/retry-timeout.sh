#!/usr/bin/env bash
# Run a command with a time limit. If it hangs or fails, print the tail and try once more.
# The command runs in its own session so the limit can kill the whole group.
# Output goes to a file, and a second deadline stops the wrapper if timeout itself does not return.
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
  setsid timeout --signal=TERM --kill-after=15 "$seconds" "$@" >"$log" 2>&1 &
  pid=$!
  tail -n +1 -f "$log" &
  tailpid=$!
  deadline=$((SECONDS + seconds + 20))
  while kill -0 "$pid" 2>/dev/null; do
    if (( SECONDS >= deadline )); then
      echo "timeout process $pid did not exit; killing its session"
      kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
      sleep 2
      kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
      break
    fi
    sleep 1
  done
  wait "$pid"
  status=$?
  kill "$tailpid" 2>/dev/null || true
  wait "$tailpid" 2>/dev/null || true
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
