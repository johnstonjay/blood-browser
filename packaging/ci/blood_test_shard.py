#!/usr/bin/env python3
"""Shard the pinned Blood compiler's workspace test run by declared test name."""

import argparse
from collections import Counter
import json
import os
import pty
import subprocess
import sys
import time


def blood_json(*args):
    result = subprocess.run(["blood", *args, "--json"], stdout=subprocess.PIPE, check=False)
    if result.returncode:
        # Keep the compiler's diagnostics (including failed tests' output).
        sys.stderr.buffer.write(result.stdout)
        raise SystemExit(result.returncode)
    return json.loads(result.stdout)


# These suites compile more of the browser than parser and utility tests.
# Keep them on the wider lanes without making the lighter lanes pay for the
# same native dependency closure. Paths only choose a lane, never eligibility.
BROWSER_PATHS = ("pkg/app/", "pkg/engine/web/", "pkg/paint/", "tests/apps/", "tests/sites/")


def split(names, count):
    if len(names) < count:
        raise ValueError(f"cannot fill {count} test shards from {len(names)} tests")
    return [names[i * len(names) // count : (i + 1) * len(names) // count] for i in range(count)]


def plan(rows, heavy_count, light_count):
    # Keep nearby files together so related tests share native compilation.
    rows = sorted(rows, key=lambda row: (row["file"], row["name"]))
    names = [row["name"] for row in rows]
    if not all(names) or len(names) != len(set(names)):
        raise ValueError("expected distinct, nonempty Blood test names")
    heavy, light = [], []
    for row in rows:
        pool = heavy if row["file"].startswith(BROWSER_PATHS) else light
        pool.append(row["name"])
    return split(heavy, heavy_count) + split(light, light_count)


def shard_index(label, heavy_count, light_count):
    pool, _, index = label.partition("-")
    if pool not in ("heavy", "light") or not index.isascii() or not index.isdecimal():
        raise ValueError(f"invalid shard name {label!r}")
    count = heavy_count if pool == "heavy" else light_count
    if not 1 <= int(index) <= count:
        raise ValueError(f"shard {label!r} is outside 1..{count}")
    return int(index) - 1 + (0 if pool == "heavy" else heavy_count)


def verify(report, names, *, listing):
    # The unfiltered listing is the independent coverage check: map must not
    # omit any name that the original --all-reaching invocation would select.
    # For shard runs, verify that Blood actually picked and ran its assignment.
    actual = Counter(row["name"] for row in report["choices"])
    actual.update(row["name"] for row in report["exclusions"])
    expected = Counter(names)
    if actual != expected:
        raise ValueError(
            f"Blood test selection mismatch: missing {list((expected - actual).elements())[:10]}, "
            f"extra {list((actual - expected).elements())[:10]}"
        )
    picked = len(report["choices"])
    if (
        report["listing"] is not listing
        or not report["ok"]
        or report["exit_code"] != 0
        or report["failed"]
        or report["refused"]
        or report["skipped"] != len(report["exclusions"])
        or (report["listed"] != picked if listing else
            (report["picked"], report["executed"], report["passed"], report["cached"])
            != (picked, picked, picked, 0))
    ):
        raise ValueError("Blood did not report a complete, successful test selection")
    print(f"{'Listed' if listing else 'Passed'} {picked} tests ({report['skipped']} platform exclusions)")


def note_current(line):
    # The wrapper heartbeat reads this file. Blood prints the test name before the test runs.
    if " (depth " not in line:
        return
    path = os.environ.get("BLOOD_SHARD_STATUS", "hang-current.txt")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(f"{int(time.time())}\t{line.strip()}\n")


def run_blood(args):
    # A pipe makes Blood hold every test name until the shard exits. A pseudo-terminal
    # prints each name when that test starts, so a hang can be named.
    pid, fd = pty.fork()
    if pid == 0:
        os.execvp(args[0], args)
    pending = ""
    while True:
        try:
            data = os.read(fd, 4096)
        except OSError:
            break
        if not data:
            break
        text = data.decode("utf-8", "replace")
        sys.stdout.write(text)
        sys.stdout.flush()
        pending += text
        while "\n" in pending:
            line, pending = pending.split("\n", 1)
            note_current(line)
    if pending:
        note_current(pending)
    _, status = os.waitpid(pid, 0)
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heavy-count", type=int, required=True)
    parser.add_argument("--light-count", type=int, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--inventory", action="store_true")
    mode.add_argument("--shard", help="pool and index, for example heavy-1")
    args = parser.parse_args()
    if min(args.heavy_count, args.light_count) < 1:
        parser.error("each pool needs at least one shard")

    shards = plan(
        blood_json("map", "--kind", "test", "--all", "--limit", "100000"),
        args.heavy_count,
        args.light_count,
    )
    if args.inventory:
        verify(blood_json("test", "--all-reaching", "--list"), sum(shards, []), listing=True)
    else:
        names = shards[shard_index(args.shard, args.heavy_count, args.light_count)]
        filters = [arg for name in names for arg in ("-k", name)]
        # Blood buffers shard output until the process exits. Name the shard now
        # so a later timeout log still says which lane was running.
        print(f"shard {args.shard}: running {len(names)} tests", flush=True)
        # Blood prints each test name only when the invocation exits, so the
        # wrapper cannot see the live test. Keep the shard list for the timeout probe.
        with open(os.environ.get("BLOOD_SHARD_TESTS", "hang-shard-tests.txt"), "w", encoding="utf-8") as handle:
            handle.write("\n".join(names) + "\n")
        ran = subprocess.run(
            ["blood", "test", "--all-reaching", "--exact", "--format=tty", "--timeout", "120", "--slowest", "15", *filters],
            check=False,
        )
        if ran.returncode:
            raise SystemExit(ran.returncode)
        print(f"Passed {len(names)} tests", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError) as error:
        sys.exit(f"Blood test shard: {error}")
