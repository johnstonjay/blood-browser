#!/usr/bin/env bash
# Run a command and stop it if it is still running after the deadline.
# The command is backgrounded so this script can enforce the deadline itself.
# GitHub step timeouts do not stop a child that left the step's process group.
set -euo pipefail
seconds=$1
shift
"$@" &
pid=$!
end=$((SECONDS + seconds))
while kill -0 "$pid" 2>/dev/null; do
  if (( SECONDS >= end )); then
    echo "deadline ${seconds}s exceeded; stopping $pid" >&2
    kill -TERM "$pid" 2>/dev/null || true
    sleep 2
    pkill -KILL -P "$pid" 2>/dev/null || true
    kill -KILL "$pid" 2>/dev/null || true
    exit 124
  fi
  sleep 2
done
wait "$pid"
