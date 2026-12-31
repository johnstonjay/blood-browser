"""Cookie jars on inherited descriptors for stdio MCP.

python3 tests/cookie_jar_fd.py /path/to/blood-browser
"""
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

BROWSER = os.path.abspath(sys.argv[1])
HOST = "jar.example.test"
OTHER = "other.example.test"
VALUE = "portal-cookie-value-7f3a"
DIR = tempfile.TemporaryDirectory(prefix="cookie-jar-")
ROOT = DIR.name
seen = []


def sh(*args):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise SystemExit(result.stderr)
    return result.stdout


def write(name, text):
    open(os.path.join(ROOT, name), "w").write(text)


def port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    found = sock.getsockname()[1]
    sock.close()
    return found


class Server:
    def __init__(self):
        self.port = port()
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", self.port))
        self.sock.listen(8)
        self.sock.settimeout(0.2)
        self.stop = False
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(os.path.join(ROOT, "leaf.pem"), os.path.join(ROOT, "leaf.key"))
        while not self.stop:
            try:
                raw, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            try:
                conn = ctx.wrap_socket(raw, server_side=True)
                data = conn.recv(4096).decode("latin1", "replace")
                seen.append(data)
                body = b"ok"
                conn.sendall(
                    b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nSet-Cookie: session="
                    + VALUE.encode()
                    + b"; Path=/; Secure\r\nContent-Length: 2\r\nConnection: close\r\n\r\n"
                    + body
                )
                conn.close()
            except Exception:
                try:
                    raw.close()
                except OSError:
                    pass

    def close(self):
        self.stop = True
        self.sock.close()


def cookie(name, value, domain, expires=None):
    item = {
        "partition": "", "cross_site_ancestor": False, "source_scheme": "https",
        "name": name, "value": value, "domain": domain, "host_only": True,
        "path": "/", "secure": True, "http_only": False, "same_site": "",
    }
    if expires is not None:
        item["expires"] = expires
    return item


def call(proc, ident, method, params=None):
    message = {"jsonrpc": "2.0", "id": ident, "method": method}
    if params is not None:
        message["params"] = params
    proc.stdin.write(json.dumps(message) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


def start(extra, incoming):
    in_r, in_w = os.pipe()
    out_r, out_w = os.pipe()
    os.write(in_w, incoming)
    os.close(in_w)
    home = tempfile.TemporaryDirectory()
    args = [
        BROWSER, "mcp", "--allow-private-networks", "--ca-file", f"{ROOT}/ca.pem",
        "--host-resolver-rules", f"MAP {HOST} 127.0.0.1",
        "--allow-hosts", HOST, "--mcp-guard",
        "--cookie-jar-fd", f"{in_r},{out_w}",
    ] + extra
    proc = subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        pass_fds=(in_r, out_w), env={"HOME": home.name},
    )
    os.close(in_r)
    os.close(out_w)
    return proc, out_r, home


def finish(proc, out_r, home):
    proc.stdin.close()
    proc.wait(timeout=20)
    err = proc.stderr.read()
    chunks = []
    while True:
        piece = os.read(out_r, 4096)
        if not piece:
            break
        chunks.append(piece)
    os.close(out_r)
    written = b"".join(chunks)
    files = []
    for base, _, names in os.walk(home.name):
        for name in names:
            files.append(os.path.join(base, name))
    leaked = any(VALUE.encode() in open(path, "rb").read() for path in files)
    home.cleanup()
    return written, err, leaked


def goto(proc, server):
    call(proc, 0, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "jar", "version": "1"}})
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    proc.stdin.flush()
    return call(proc, 1, "tools/call", {"name": "goto", "arguments": {"url": f"https://{HOST}:{server.port}/"}})


def names(raw):
    try:
        return [item.get("name") for item in json.loads(raw.decode())]
    except Exception:
        return None


def main():
    write("ca.cnf", "[req]\ndistinguished_name=n\nx509_extensions=v3\nprompt=no\n[n]\nCN=Jar CA\n[v3]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\n")
    sh("openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.pem", "-days", "2", "-config", "ca.cnf")
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "leaf.key", "-out", "leaf.csr", "-subj", f"/CN={HOST}")
    write("leaf.ext", f"basicConstraints=CA:FALSE\nsubjectAltName=DNS:{HOST}\nextendedKeyUsage=serverAuth\n")
    sh("openssl", "x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "leaf.pem", "-days", "2", "-extfile", "leaf.ext")
    server = Server()
    time.sleep(0.1)
    results = []
    try:
        proc, out_r, home = start([], b"[]")
        reply = goto(proc, server)
        written, err, leaked = finish(proc, out_r, home)
        ok = reply.get("result", {}).get("isError") is not True and "session" in (names(written) or []) and not leaked and VALUE not in err
        results.append(("round trip keeps the cookie", ok))

        proc, out_r, home = start([], written)
        goto(proc, server)
        finish(proc, out_r, home)
        ok = any(f"session={VALUE}" in item for item in seen)
        results.append(("second session sends the cookie", ok))

        seed = json.dumps([
            cookie("keep", "keep-value", HOST),
            cookie("drop", "drop-value", OTHER),
            cookie("old", "old-value", HOST, expires=1),
        ]).encode()
        proc, out_r, home = start([], seed)
        goto(proc, server)
        written, err, leaked = finish(proc, out_r, home)
        got = names(written) or []
        ok = "keep" in got and "drop" not in got and "old" not in got and "drop-value" not in written.decode() and not leaked
        results.append(("off-list and expired cookies are dropped", ok))

        proc, out_r, home = start([], b"{")
        goto(proc, server)
        written, err, leaked = finish(proc, out_r, home)
        ok = "cookie jar could not be read" in err and VALUE not in err and not leaked and names(written) is not None
        results.append(("malformed jar starts empty", ok))

        wrong = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
        proc, out_r, home = start(["--pin-spki", f"{HOST}={wrong}"], json.dumps([cookie("keep", VALUE, HOST)]).encode())
        goto(proc, server)
        written, err, leaked = finish(proc, out_r, home)
        ok = written.strip() == b"[]" and VALUE not in err and not leaked
        results.append(("pin mismatch writes an empty jar", ok))

        proc, out_r, home = start([], b"[]")
        goto(proc, server)
        proc.send_signal(15)
        written, err, leaked = finish(proc, out_r, home)
        ok = "session" in (names(written) or []) and not leaked and VALUE not in err
        results.append(("SIGTERM writes the jar", ok))

        clash = subprocess.run(
            [BROWSER, "mcp", "--ephemeral", "--cookie-jar-fd", "3,4"],
            capture_output=True, text=True, timeout=10,
        )
        results.append(("ephemeral and cookie-jar-fd exit 2", clash.returncode == 2))
    finally:
        server.close()

    bad = 0
    for label, ok in results:
        print(("ok  " if ok else "BAD ") + label)
        if not ok:
            bad += 1
    print(f"{len(results) - bad} as expected, {bad} not.")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
