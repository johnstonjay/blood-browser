#!/usr/bin/env bash
# Append free memory and the largest processes until the job stops this script.
set -euo pipefail
out=${1:-memory-log.txt}
while true; do
  {
    echo "---- $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    free -m
    echo "top rss:"
    ps -eo rss=,pid=,comm= --sort=-rss | head -n 8
  } >> "$out"
  sleep 30
done
