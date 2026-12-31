"""Live MCP session: --mcp-guard blocks a guarded tool and the cookies tool.

python3 tests/mcp_guard.py /path/to/blood-browser
"""
import json
import subprocess
import sys
import tempfile

BROWSER = sys.argv[1]


def session(calls, *flags):
    messages = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "guard", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
    ]
    home = tempfile.TemporaryDirectory()
    proc = subprocess.Popen(
        [BROWSER, "mcp", "--allow-private-networks", *flags],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env={"HOME": home.name},
    )
    out = []
    try:
        for message in messages:
            proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()
        proc.stdout.readline()
        for index, (name, args) in enumerate(calls, 1):
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": index, "method": "tools/call", "params": {"name": name, "arguments": args}}) + "\n")
            proc.stdin.flush()
            out.append(json.loads(proc.stdout.readline()))
        proc.stdin.close()
        if proc.wait(timeout=10) != 0:
            raise SystemExit(proc.stderr.read())
        return out
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        home.cleanup()


def failed(reply):
    return "error" in reply or reply.get("result", {}).get("isError")


def text(reply):
    return json.dumps(reply)


def main():
    replies = session(
        [("click", {"selector": "button"}), ("cookies", {}), ("tree", {})],
        "--allow-hosts", "localhost", "--mcp-guard",
    )
    checks = [
        ("guard blocks click", failed(replies[0]) and "mcp-guard" in text(replies[0])),
        ("guard blocks cookies", failed(replies[1]) and "mcp-guard" in text(replies[1])),
        ("guard still allows tree", not failed(replies[2])),
    ]
    bad = 0
    for name, ok in checks:
        print(("ok  " if ok else "BAD ") + name)
        if not ok:
            bad += 1
            print(text(replies[checks.index((name, ok))]))
    print(f"{len(checks) - bad} as expected, {bad} not.")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
