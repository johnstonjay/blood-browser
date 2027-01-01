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
          timeout 1 sudo -n cat "$task"/stack 2>/dev/null || echo "  stack unavailable"
        fi
      done
    done
    if [[ -f $tests_file ]]; then
      echo "shard tests:"
      cat "$tests_file"
    fi
  } | tee -a "$dump"
}

alive() {
  local pid=$1
  local state
  state=$(ps -o stat= -p "$pid" 2>/dev/null || true)
  # kill -0 stays true for a zombie, and the loop would never see the exit.
  [[ -n ${state// /} && $state != Z* ]]
}

reap() {
  local pid=$1
  local i
  for i in $(seq 1 10); do
    if ! alive "$pid"; then
      wait "$pid" || return $?
      return 0
    fi
    sleep 1
  done
  echo "process $pid still alive after SIGKILL"
  return 137
}

# A dump must not hold the wrapper past the kill. Blood can have many threads,
# and a stuck stack read would otherwise run until GitHub cancels the job.
bounded_dump() {
  local reason=$1
  local group=$2
  local dump_pid dump_start
  dump_stacks "$reason" "$group" &
  dump_pid=$!
  dump_start=$(date +%s)
  while kill -0 "$dump_pid" 2>/dev/null; do
    if (( $(date +%s) - dump_start >= 20 )); then
      echo "stack dump timed out"
      kill -KILL "$dump_pid" 2>/dev/null || true
      break
    fi
    sleep 1
  done
  wait "$dump_pid" 2>/dev/null || true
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
  # Kill even if the heartbeat loop is stuck in a dump or a log write.
  # Do not write to stdout first: a blocked log pipe would skip the kill.
  wrapper=$$
  (
    sleep "$((deadline + 5))"
    kill -KILL -- "-$pid" 2>/dev/null || true
    sleep 5
    # If the wrapper is still stuck, end it so the job fails and keeps the log.
    if kill -0 "$wrapper" 2>/dev/null; then
      kill -KILL "$wrapper" 2>/dev/null || true
    fi
  ) &
  watchdog=$!
  while alive "$pid"; do
    sleep 1
    elapsed=$(( $(date +%s) - start ))
    # Dump before timeout sends TERM. Blood exits on TERM, so a dump at the
    # limit can find an empty process group.
    if (( dumped == 0 && elapsed >= seconds - 2 )); then
      echo "limit ${seconds}s is close, dumping stacks before the kill"
      echo "current test: $(current_test)"
      bounded_dump "limit ${seconds}s" "$pid"
      dumped=1
    fi
    if (( elapsed >= deadline )); then
      echo "deadline exceeded after ${elapsed}s, killing process group $pid"
      echo "current test: $(current_test)"
      if (( dumped == 0 )); then
        bounded_dump "deadline ${elapsed}s" "$pid"
        dumped=1
      fi
      kill_group "$pid"
      timed_out=1
      break
    fi
    if (( elapsed >= next )) && alive "$pid"; then
      echo "still running after ${elapsed}s: $(current_test)"
      next=$((next + 30))
    fi
  done
  reap "$pid"
  status=$?
  pkill -KILL -P "$watchdog" 2>/dev/null || true
  kill -KILL "$watchdog" 2>/dev/null || true
  wait "$watchdog" 2>/dev/null || true
  kill -KILL "$tailpid" 2>/dev/null || true
  reap "$tailpid" || true
  kill_group "$pid"
  if (( timed_out == 0 && (status == 124 || status == 137) )); then
    timed_out=1
    echo "timeout exit $status"
    echo "current test: $(current_test)"
    if (( dumped == 0 )); then
      bounded_dump "timeout exit $status" "$pid"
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
