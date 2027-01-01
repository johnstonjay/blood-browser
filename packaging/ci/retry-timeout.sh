#!/usr/bin/env bash
# Run a command with a time limit. If it hangs or fails, print the tail and try once more.
# Write the command output to a file. A pipe stays open when a detached child keeps
# stdout, and the job then runs until GitHub cancels it.
# Blood prints nothing until a shard exits unless it is run on a pseudo-terminal.
set -euo pipefail
seconds=$1
shift
log=$(mktemp)
status_file=${BLOOD_SHARD_STATUS:-hang-current.txt}
dump=${HANG_DUMP:-hang-dump.txt}
rm -f hang-shard-tests.txt "$status_file"
attempt=1
status=1

current_test() {
  if [[ -f $status_file ]]; then
    local started name now
    IFS=$'\t' read -r started name < "$status_file" || true
    now=$(date +%s)
    if [[ -n ${name:-} && -n ${started:-} ]]; then
      echo "$name for $((now - started))s"
      return
    fi
  fi
  echo "Blood has not printed a test name yet"
}

dump_stacks() {
  local reason=$1
  local group=$2
  {
    echo "hang dump: $reason"
    echo "current test: $(current_test)"
    echo "processes:"
    ps -eo pid,ppid,pgid,sid,stat,etime,comm | awk -v group="$group" 'NR==1 || $3==group'
    echo "thread stacks:"
    local pid task
    for pid in $(ps -eo pid,pgid,comm | awk -v group="$group" '$2==group && ($3=="blood" || $3=="python3") {print $1}'); do
      echo "pid $pid"
      for task in /proc/"$pid"/task/*; do
        echo "  task ${task##*/} wchan=$(cat "$task"/wchan 2>/dev/null || true)"
        cat "$task"/stack 2>/dev/null || echo "  stack unavailable"
      done
    done
  } | tee -a "$dump"
}

while (( attempt <= 2 )); do
  echo "attempt $attempt of 2, limit ${seconds}s: $*"
  : > "$log"
  rm -f "$status_file"
  set +e
  # New session so timeout and the later SIGKILL reach the compiler and the test process.
  setsid -w timeout --signal=TERM --kill-after=5 "$seconds" "$@" >"$log" 2>&1 &
  pid=$!
  tail -n +1 -f --pid="$pid" "$log" &
  tailpid=$!
  start=$(date +%s)
  next=30
  deadline=$((seconds + 15))
  timed_out=0
  while kill -0 "$pid" 2>/dev/null; do
    sleep 1
    elapsed=$(( $(date +%s) - start ))
    if (( elapsed >= deadline )); then
      echo "deadline exceeded after ${elapsed}s, killing process group $pid"
      echo "current test: $(current_test)"
      dump_stacks "deadline ${elapsed}s" "$pid"
      kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
      timed_out=1
      break
    fi
    if (( elapsed >= next )) && kill -0 "$pid" 2>/dev/null; then
      echo "still running after ${elapsed}s: $(current_test)"
      next=$((next + 30))
    fi
  done
  wait "$pid"
  status=$?
  kill -KILL "$tailpid" 2>/dev/null || true
  wait "$tailpid" || true
  kill -KILL -- "-$pid" 2>/dev/null || true
  if (( timed_out == 0 && (status == 124 || status == 137) )); then
    echo "timeout exit $status"
    echo "current test: $(current_test)"
    dump_stacks "timeout exit $status" "$pid"
  fi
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
if [[ -f hang-shard-tests.txt ]]; then
  echo "probing shard tests after timeout"
  while IFS= read -r name; do
    [[ -z $name ]] && continue
    if ! timeout --signal=KILL 90 blood test --all-reaching --exact --format=tty --timeout 60 -k "$name" >/dev/null 2>&1; then
      echo "hanging test: $name"
      echo "hanging test: $name" >> "$dump"
      break
    fi
  done < hang-shard-tests.txt
fi
exit "$status"
