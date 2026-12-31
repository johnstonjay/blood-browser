"""Loopback checks for --allow-hosts: redirects, WebSockets, files, DNS, and popups.

python3 tests/net/allow_hosts.py /path/to/netprobe [blood-browser]
"""
import http.server
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading

PROBE = sys.argv[1]
BROWSER = sys.argv[2] if len(sys.argv) > 2 else ""


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def do_GET(self):
        if self.path.startswith("/go"):
            self.send_response(302)
            self.send_header("Location", self.server.offsite)
            self.end_headers()
            return
        if self.path.startswith("/ws"):
            self.send_response(101, "Switching Protocols")
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.end_headers()
            return
        body = b"Hello"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.do_GET()


def serve():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def run(url, **env):
    merged = os.environ.copy()
    merged.update({k: str(v) for k, v in env.items()})
    result = subprocess.run([PROBE, url], capture_output=True, text=True, timeout=15, env=merged)
    text = (result.stdout + result.stderr).strip()
    if result.returncode not in (0, 1):
        return f"crash exit={result.returncode} {text}"
    return text


def main():
    allowed = serve()
    blocked = serve()
    allowed.offsite = f"http://127.0.0.1:{blocked.server_address[1]}/"
    blocked.offsite = allowed.offsite
    here = f"http://localhost:{allowed.server_address[1]}/"
    there = f"http://127.0.0.1:{blocked.server_address[1]}/"
    allowed.offsite = there
    failed = 0

    def expect(name, text, needle):
        nonlocal failed
        ok = needle in text
        print(("ok  " if ok else "BAD ") + name + " " + text)
        if not ok:
            failed += 1

    expect("listed host", run(here, PROBE_ALLOW="localhost"), "200")
    expect("redirect off the list", run(here + "go", PROBE_ALLOW="localhost"), "Blocked")
    expect("websocket off the list", run(there.replace("http:", "ws:") + "ws", PROBE_ALLOW="localhost", PROBE_ACTION="ws"), "Blocked")
    with tempfile.TemporaryDirectory() as folder:
        path = pathlib.Path(folder) / "page.txt"
        path.write_text("local")
        expect("file url", run(path.as_uri(), PROBE_ALLOW="localhost"), "blocked")
    # The name is allowlisted, then the resolver answer is a private address.
    expect(
        "allowlisted name resolves private",
        run("http://portal.test/", PROBE_ALLOW="portal.test", PROBE_RULES="MAP portal.test 127.0.0.1", PROBE_PUBLIC="1"),
        "Blocked",
    )
    cases = 5
    if BROWSER:
        hits = {"off": 0}

        class Popup(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_GET(self):
                if self.server.role == "off":
                    hits["off"] += 1
                    body = b"off"
                else:
                    body = (
                        "<html><body><script>window.open('http://127.0.0.1:%d/popup')</script>main</body></html>"
                        % self.server.offport
                    ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        def serve_popup(role):
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Popup)
            server.role = role
            threading.Thread(target=server.serve_forever, daemon=True).start()
            return server

        off = serve_popup("off")
        page = serve_popup("on")
        page.offport = off.server_address[1]
        url = f"http://localhost:{page.server_address[1]}/"
        blocked_run = subprocess.run(
            [BROWSER, "text", url, "--allow-hosts", "localhost", "--timeout", "8000"],
            capture_output=True, text=True, timeout=20,
        )
        blocked_hits = hits["off"]
        hits["off"] = 0
        open_run = subprocess.run(
            [BROWSER, "text", url, "--timeout", "8000"],
            capture_output=True, text=True, timeout=20,
        )
        cases = 6
        expect(
            "popup off the list",
            f"blocked_exit={blocked_run.returncode} blocked_hits={blocked_hits} open_exit={open_run.returncode} open_hits={hits['off']}",
            "blocked_exit=0 blocked_hits=0 open_exit=0 open_hits=1",
        )
        off.shutdown()
        page.shutdown()
    print(f"{cases - failed} as expected, {failed} not.")
    allowed.shutdown()
    blocked.shutdown()
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
