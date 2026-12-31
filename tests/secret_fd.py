"""Check --secret-fd against the real browser.

python3 tests/secret_fd.py /path/to/blood-browser
"""
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BROWSER = os.path.abspath(sys.argv[1])
SECRET = "fd-secret-" + os.urandom(8).hex()
received = {"password": ""}


class Login(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        body = b'<form method="post"><input id="p" name="p" type="password"><button>go</button></form>'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        received["password"] = urllib.parse.parse_qs(body).get("p", [""])[0]
        reply = b"<h1>ok</h1>"
        self.send_response(200)
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


def children(pid):
    found = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            stat = open(f"/proc/{name}/stat").read()
        except OSError:
            continue
        parent = stat.rsplit(")", 1)[1].split()[1]
        if parent == str(pid):
            found.append(int(name))
    return found


def proc_text(pid, leaf):
    try:
        return open(f"/proc/{pid}/{leaf}", "rb").read()
    except OSError:
        return b""


def holds_inode(pid, inode):
    root = f"/proc/{pid}/fd"
    try:
        names = os.listdir(root)
    except OSError:
        return False
    for name in names:
        try:
            if os.stat(f"{root}/{name}").st_ino == inode:
                return True
        except OSError:
            pass
    return False


def fd_targets(pid):
    root = f"/proc/{pid}/fd"
    found = []
    try:
        names = os.listdir(root)
    except OSError:
        return found
    for name in names:
        try:
            found.append(os.readlink(f"{root}/{name}"))
        except OSError:
            pass
    return found


def walk_files(root):
    found = []
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            found.append(os.path.join(dirpath, name))
    return found


def call(proc, ident, method, params=None):
    message = {"jsonrpc": "2.0", "id": ident, "method": method}
    if params is not None:
        message["params"] = params
    proc.stdin.write(json.dumps(message) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Login)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    home = tempfile.TemporaryDirectory(prefix="secret-fd-")
    checks = []

    def expect(name, ok):
        checks.append((name, ok))
        print(("ok  " if ok else "BAD ") + name)

    read_fd, write_fd = os.pipe()
    secret_inode = os.fstat(read_fd).st_ino
    os.write(write_fd, SECRET.encode())
    os.close(write_fd)
    proc = subprocess.Popen(
        [BROWSER, "mcp", "--allow-private-networks", "--secret-fd", f"PORTAL={origin},{read_fd}"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        pass_fds=(read_fd,), env={"HOME": home.name},
    )
    os.close(read_fd)
    log = ""
    try:
        call(proc, 0, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "fd", "version": "1"}})
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()
        goto = call(proc, 1, "tools/call", {"name": "goto", "arguments": {"url": origin + "/"}})
        filled = call(proc, 2, "tools/call", {"name": "fill", "arguments": {"selector": "#p", "secret": "PORTAL"}})
        literal = call(proc, 3, "tools/call", {"name": "fill", "arguments": {"selector": "#p", "value": SECRET}})
        shot = call(proc, 4, "tools/call", {"name": "screenshot", "arguments": {}})
        clicked = call(proc, 5, "tools/call", {"name": "click", "arguments": {"role": "button", "name": "go"}})
        kids = children(proc.pid)
        leaked = SECRET.encode() in proc_text(proc.pid, "cmdline") or SECRET.encode() in proc_text(proc.pid, "environ")
        open_secret_fd = holds_inode(proc.pid, secret_inode)
        for kid in kids:
            leaked = leaked or SECRET.encode() in proc_text(kid, "cmdline") or SECRET.encode() in proc_text(kid, "environ")
            leaked = leaked or any(SECRET in target for target in fd_targets(kid))
            open_secret_fd = open_secret_fd or holds_inode(kid, secret_inode)
        proc.stdin.close()
        proc.wait(timeout=15)
        log = proc.stderr.read()
        replies = json.dumps([goto, filled, literal, shot, clicked])
        files = walk_files(home.name)
        file_leak = any(SECRET.encode() in open(path, "rb").read() for path in files)
        expect("fill uses the descriptor secret", not filled.get("result", {}).get("isError") and received["password"] == SECRET)
        expect("literal password fill is refused", literal.get("result", {}).get("isError") is True)
        expect("screenshot is disabled after the secret", shot.get("result", {}).get("isError") is True)
        expect("secret stays out of argv, environ, replies, and logs", not leaked and SECRET not in replies and SECRET not in log)
        expect("secret stays out of files the browser writes", not file_leak)
        expect("descriptor is closed in the browser and its children", not open_secret_fd)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()

    closed_read, closed_write = os.pipe()
    os.close(closed_read)
    os.close(closed_write)
    closed = subprocess.run(
        [BROWSER, "mcp", "--secret-fd", f"PORTAL={origin},9"],
        input="", capture_output=True, text=True, timeout=10, env={"HOME": home.name},
    )
    expect("closed descriptor exits 2", closed.returncode == 2 and SECRET not in closed.stdout + closed.stderr)

    bad = subprocess.run(
        [BROWSER, "mcp", "--secret-fd", "PORTAL=http://127.0.0.1:9,99999"],
        input="", capture_output=True, text=True, timeout=10, env={"HOME": home.name},
    )
    expect("bad descriptor exits 2", bad.returncode == 2)

    wrong_read, wrong_write = os.pipe()
    os.write(wrong_write, SECRET.encode())
    os.close(wrong_write)
    wrong = subprocess.Popen(
        [BROWSER, "mcp", "--allow-private-networks", "--secret-fd", f"PORTAL=http://127.0.0.1:9,{wrong_read}"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        pass_fds=(wrong_read,), env={"HOME": home.name},
    )
    os.close(wrong_read)
    try:
        call(wrong, 0, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "fd", "version": "1"}})
        wrong.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        wrong.stdin.flush()
        call(wrong, 1, "tools/call", {"name": "goto", "arguments": {"url": origin + "/"}})
        refused = call(wrong, 2, "tools/call", {"name": "fill", "arguments": {"selector": "#p", "secret": "PORTAL"}})
        wrong.stdin.close()
        wrong.wait(timeout=15)
        expect("wrong origin is refused", refused.get("result", {}).get("isError") is True and received["password"] == SECRET)
    finally:
        if wrong.poll() is None:
            wrong.kill()
            wrong.wait()

    mem = os.memfd_create("secret", os.MFD_ALLOW_SEALING)
    os.write(mem, SECRET.encode())
    fcntl.fcntl(mem, fcntl.F_ADD_SEALS, fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
    sealed = subprocess.Popen(
        [BROWSER, "mcp", "--allow-private-networks", "--secret-fd", f"PORTAL={origin},{mem}"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        pass_fds=(mem,), env={"HOME": home.name},
    )
    os.close(mem)
    try:
        call(sealed, 0, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "fd", "version": "1"}})
        sealed.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        sealed.stdin.flush()
        call(sealed, 1, "tools/call", {"name": "goto", "arguments": {"url": origin + "/"}})
        filled = call(sealed, 2, "tools/call", {"name": "fill", "arguments": {"selector": "#p", "secret": "PORTAL"}})
        call(sealed, 3, "tools/call", {"name": "click", "arguments": {"role": "button", "name": "go"}})
        sealed.stdin.close()
        sealed.wait(timeout=15)
        expect("sealed memfd fills the same secret", not filled.get("result", {}).get("isError") and received["password"] == SECRET)
    finally:
        if sealed.poll() is None:
            sealed.kill()
            sealed.wait()

    server.shutdown()
    home.cleanup()
    bad_count = sum(1 for _name, ok in checks if not ok)
    print(f"{len(checks) - bad_count} as expected, {bad_count} not.")
    raise SystemExit(1 if bad_count else 0)


if __name__ == "__main__":
    main()
