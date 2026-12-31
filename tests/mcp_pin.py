"""MCP reports an SPKI pin mismatch and names the host.

python3 tests/mcp_pin.py /path/to/blood-browser
"""
import base64
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time

BROWSER = os.path.abspath(sys.argv[1])
HOST = "pin.example.test"
DIR = tempfile.TemporaryDirectory(prefix="mcp-pin-")
ROOT = DIR.name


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


def serve():
    chosen = port()
    proc = subprocess.Popen(
        ["openssl", "s_server", "-accept", f"127.0.0.1:{chosen}", "-quiet", "-www",
         "-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2"],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", chosen), 0.1).close()
            return chosen, proc
        except OSError:
            time.sleep(0.05)
    proc.kill()
    raise SystemExit("s_server did not start")


def call(proc, ident, method, params=None):
    message = {"jsonrpc": "2.0", "id": ident, "method": method}
    if params is not None:
        message["params"] = params
    proc.stdin.write(json.dumps(message) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


def main():
    write("ca.cnf", "[req]\ndistinguished_name=n\nx509_extensions=v3\nprompt=no\n[n]\nCN=Pin CA\n[v3]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\n")
    sh("openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.pem", "-days", "2", "-config", "ca.cnf")
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "leaf.key", "-out", "leaf.csr", "-subj", f"/CN={HOST}")
    write("leaf.ext", f"basicConstraints=CA:FALSE\nsubjectAltName=DNS:{HOST}\nextendedKeyUsage=serverAuth\n")
    sh("openssl", "x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "leaf.pem", "-days", "2", "-extfile", "leaf.ext")
    chosen, server = serve()
    wrong = base64.b64encode(hashlib.sha256(b"not-the-server-key").digest()).decode()
    home = tempfile.TemporaryDirectory()
    proc = subprocess.Popen(
        [BROWSER, "mcp", "--allow-private-networks", "--ca-file", f"{ROOT}/ca.pem",
         "--host-resolver-rules", f"MAP {HOST} 127.0.0.1", "--pin-spki", f"{HOST}={wrong}"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env={"HOME": home.name},
    )
    try:
        call(proc, 0, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "pin", "version": "1"}})
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()
        reply = call(proc, 1, "tools/call", {"name": "goto", "arguments": {"url": f"https://{HOST}:{chosen}/"}})
        proc.stdin.close()
        proc.wait(timeout=15)
        text = json.dumps(reply)
        ok = reply.get("result", {}).get("isError") is True and "pin mismatch" in text and HOST in text and wrong not in text
        print(("ok  " if ok else "BAD ") + "mcp pin mismatch names the host")
        if not ok:
            print(text)
        print("1 as expected, 0 not." if ok else "0 as expected, 1 not.")
        raise SystemExit(0 if ok else 1)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        server.kill()
        home.cleanup()


if __name__ == "__main__":
    main()
