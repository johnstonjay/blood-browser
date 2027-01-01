#!/usr/bin/env bash
# Keep Blood from taking the whole runner. An uncapped build left about
# 100 MB available, and the runner then lost communication with GitHub.
# 13 GiB leaves room for the runner and the OS.
set -euo pipefail
limit=${BLOOD_MEMORY_MAX:-$((13 * 1024 * 1024 * 1024))}
group=/sys/fs/cgroup/blood-ci

enter() {
  sudo mkdir -p "$group"
  echo "$limit" | sudo tee "$group/memory.max" >/dev/null
  echo $$ | sudo tee "$group/cgroup.procs" >/dev/null
}

# Sourcing keeps the caller in the cgroup. A subprocess would move only itself.
if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
  enter
  return
fi
if [[ ${1:-} == --enter ]]; then
  echo "source packaging/ci/limit-memory.sh to cap the current shell" >&2
  exit 2
fi
if [[ $# -lt 1 ]]; then
  echo "usage: limit-memory.sh [--enter] command [args...]" >&2
  exit 2
fi
enter
exec "$@"
