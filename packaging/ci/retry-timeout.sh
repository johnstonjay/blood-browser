#!/usr/bin/env bash
# Run a command with a time limit. If it hangs or fails, print the tail and try once more.
# Write the command output to a file. A pipe stays open when a detached child keeps
# stdout, and the job then runs until GitHub cancels it.
# Blood prints nothing until a shard exits, so this wrapper prints a heartbeat.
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
  # Own session so a timeout can kill the compiler and any test process it started.
  setsid -w timeout --signal=TERM --kill-after=5 "$seconds" "$@" >"$log" 2>&1 &
  pid=$!
  tail -n +1 -f --pid="$pid" "$log" &
  tailpid=$!
  start=$(date +%s)
  next=30
  # timeout should stop the command. If it does not, kill the session anyway
  # so the job fails with this log instead of running until GitHub cancels it.
  deadline=$((seconds + 15))
  while kill -0 "$pid" 2>/dev/null; do
    sleep 1
    elapsed=$(( $(date +%s) - start ))
    if (( elapsed >= deadline )); then
      echo "deadline exceeded after ${elapsed}s, killing process group $pid"
      kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
      break
    fi
    if (( elapsed >= next )) && kill -0 "$pid" 2>/dev/null; then
      echo "still running after ${elapsed}s"
      next=$((next + 30))
    fi
  done
  wait "$pid"
  status=$?
  kill -KILL "$tailpid" 2>/dev/null || true
  wait "$tailpid" || true
  kill -KILL -- "-$pid" 2>/dev/null || true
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
