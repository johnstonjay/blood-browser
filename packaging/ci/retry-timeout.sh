#!/usr/bin/env bash
# Run a command with a time limit. If it hangs or fails, print the tail and try once more.
# A timeout is not retried: a second full attempt plus a per-test probe runs past the
# job limit, and GitHub then cancels the job and drops the log.
# Write the command output to a file. A pipe stays open when a detached child keeps
# stdout, and the job then runs until GitHub cancels it.
# Blood prints nothing until a shard exits, even on a pseudo-terminal.
set -euo pipefail
seconds=$1
shift
log=$(mktemp)
status_file=${BLOOD_SHARD_STATUS:-hang-current.txt}
dump=${HANG_DUMP:-hang-dump.txt}
tests_file=${BLOOD_SHARD_TESTS:-hang-shard-tests.txt}
rm -f "$tests_file" "$status_file"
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

kill_group() {
  local group=$1
  local pid
  kill -TERM -- "-$group" 2>/dev/null || true
  for pid in $(ps -eo pid=,pgid= | awk -v group="$group" '$2==group {print $1}'); do
    kill -TERM "$pid" 2>/dev/null || true
  done
  sleep 1
  kill -KILL -- "-$group" 2>/dev/null || true
  for pid in $(ps -eo pid=,pgid= | awk -v group="$group" '$2==group {print $1}'); do
    kill -KILL "$pid" 2>/dev/null || true
  done
}

dump_stacks() {
  local reason=$1
  local group=$2
  {
    echo "hang dump: $reason"
    echo "current test: $(current_test)"
    echo "processes:"
    ps -eo pid,ppid,pgid,sid,stat,etime,wchan:20,comm | awk -v group="$group" 'NR==1 || $3==group'
    echo "thread stacks:"
    local pid task
    for pid in $(ps -eo pid=,pgid=,comm= | awk -v group="$group" '$2==group && ($3=="blood" || $3=="python3" || $3=="timeout") {print $1}'); do
      echo "pid $pid"
      for task in /proc/"$pid"/task/*; do
        echo "  task ${task##*/} wchan=$(cat "$task"/wchan 2>/dev/null || true)"
        # /proc/pid/stack is mode 0400 and owned so that a plain readability
        # test passes, then the read is denied. Try the read, then sudo.
        if ! cat "$task"/stack 2>/dev/null; then
          sudo -n cat "$task"/stack 2>/dev/null || echo "  stack unavailable"
        fi
      done
    done
    if [[ -f $tests_file ]]; then
      echo "shard tests:"
      cat "$tests_file"
    fi
  } | tee -a "$dump"
}

reap() {
  local pid=$1
  local i
  for i in $(seq 1 10); do
    if ! kill -0 "$pid" 2>/dev/null; then
      wait "$pid" || return $?
      return 0
    fi
    sleep 1
  done
  echo "process $pid still alive after SIGKILL"
  return 137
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
  dumped=0
  timed_out=0
  deadline=$((seconds + 15))
  while kill -0 "$pid" 2>/dev/null; do
    sleep 1
    elapsed=$(( $(date +%s) - start ))
    # Dump before timeout sends TERM. Blood exits on TERM, so a dump at the
    # limit can find an empty process group.
    if (( dumped == 0 && elapsed >= seconds - 2 )); then
      echo "limit ${seconds}s is close, dumping stacks before the kill"
      echo "current test: $(current_test)"
      dump_stacks "limit ${seconds}s" "$pid"
      dumped=1
    fi
    if (( elapsed >= deadline )); then
      echo "deadline exceeded after ${elapsed}s, killing process group $pid"
      echo "current test: $(current_test)"
      if (( dumped == 0 )); then
        dump_stacks "deadline ${elapsed}s" "$pid"
        dumped=1
      fi
      kill_group "$pid"
      timed_out=1
      break
    fi
    if (( elapsed >= next )) && kill -0 "$pid" 2>/dev/null; then
      echo "still running after ${elapsed}s: $(current_test)"
      next=$((next + 30))
    fi
  done
  reap "$pid"
  status=$?
  kill -KILL "$tailpid" 2>/dev/null || true
  wait "$tailpid" 2>/dev/null || true
  kill_group "$pid"
  if (( timed_out == 0 && (status == 124 || status == 137) )); then
    timed_out=1
    echo "timeout exit $status"
    echo "current test: $(current_test)"
    if (( dumped == 0 )); then
      dump_stacks "timeout exit $status" "$pid"
    fi
  fi
  set -e
  if (( status == 0 )); then
    rm -f "$log"
    exit 0
  fi
  echo "attempt $attempt exited $status"
  echo "last output before the failure or timeout:"
  tail -n 40 "$log"
  if (( timed_out == 1 )); then
    echo "not retrying a timeout"
    break
  fi
  attempt=$((attempt + 1))
done
rm -f "$log"
exit "$status"
