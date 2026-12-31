#!/usr/bin/env bash
# Run a command with a time limit. If it hangs or fails, print the tail and try once more.
# The command runs in its own session. If this wrapper is stopped, that session is killed too.
# Output goes to a file so a leftover child cannot hold the step pipe open.
set -euo pipefail
seconds=$1
shift
log=$(mktemp)
attempt=1
status=1
child=
follower=

follow() {
  local offset=0 size
  while [[ ! -f $log.done ]]; do
    if [[ -f $log ]]; then
      size=$(wc -c < "$log")
      if (( size > offset )); then
        tail -c +"$((offset + 1))" "$log" || true
        offset=$size
      fi
    fi
    sleep 1
  done
  if [[ -f $log ]]; then
    size=$(wc -c < "$log")
    if (( size > offset )); then
      tail -c +"$((offset + 1))" "$log" || true
    fi
  fi
}

stop_group() {
  local group=$1
  [[ -n $group ]] || return 0
  kill -TERM -- "-$group" 2>/dev/null || true
  sleep 1
  kill -KILL -- "-$group" 2>/dev/null || true
}

cleanup() {
  stop_group "$child"
  child=
  if [[ -n $follower ]]; then
    touch "$log.done"
    kill "$follower" 2>/dev/null || true
    follower=
  fi
}

trap cleanup EXIT
trap 'cleanup; exit 143' TERM INT HUP

stop_follow() {
  touch "$log.done"
  for _ in 1 2 3 4 5; do
    kill -0 "$follower" 2>/dev/null || break
    sleep 1
  done
  kill "$follower" 2>/dev/null || true
  wait "$follower" 2>/dev/null || true
  follower=
}

while (( attempt <= 2 )); do
  echo "attempt $attempt of 2, limit ${seconds}s: $*"
  : > "$log"
  rm -f "$log.done"
  follow &
  follower=$!
  set +e
  # A new session lets the limit kill children that ignore SIGTERM.
  setsid timeout --foreground --signal=TERM --kill-after=15 "$seconds" "$@" >"$log" 2>&1 &
  child=$!
  wait "$child"
  status=$?
  child=
  set -e
  stop_follow
  if (( status == 0 )); then
    rm -f "$log" "$log.done"
    exit 0
  fi
  echo "attempt $attempt exited $status"
  echo "last output before the failure or timeout:"
  tail -n 40 "$log"
  attempt=$((attempt + 1))
done
rm -f "$log" "$log.done"
exit "$status"
