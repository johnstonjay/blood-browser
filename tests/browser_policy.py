"""Drive the real browser against a loopback TLS server.

python3 tests/browser_policy.py /path/to/blood-browser
"""
import os
import socket
import subprocess
import sys
import tempfile
import time

BROWSER = os.path.abspath(sys.argv[1])
HOST = "site.example.test"
DIR = tempfile.TemporaryDirectory(prefix="browser-policy-")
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


def serve(args):
    chosen = port()
    proc = subprocess.Popen(
        ["openssl", "s_server", "-accept", f"127.0.0.1:{chosen}", "-quiet", "-www", *args],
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


def browse(port, *extra):
    url = f"https://{HOST}:{port}/"
    result = subprocess.run(
        [BROWSER, "text", url, "--ca-file", f"{ROOT}/ca.pem",
         "--host-resolver-rules", f"MAP {HOST} 127.0.0.1", "--timeout", "15000", *extra],
        capture_output=True, text=True, timeout=25,
    )
    return result.returncode, result.stdout + result.stderr


def main():
    write("ca.cnf", "[req]\ndistinguished_name=n\nx509_extensions=v3\nprompt=no\n[n]\nCN=Browser Policy CA\n[v3]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\n")
    sh("openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.pem", "-days", "2", "-config", "ca.cnf")
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "leaf.key", "-out", "leaf.csr", "-subj", f"/CN={HOST}")
    write("leaf.ext", f"basicConstraints=CA:FALSE\nsubjectAltName=DNS:{HOST}\nextendedKeyUsage=serverAuth\n")
    sh("openssl", "x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "leaf.pem", "-days", "2", "-extfile", "leaf.ext")
    failed = 0

    def expect(name, result, code, needle):
        nonlocal failed
        got, text = result
        ok = got == code and needle in text
        print(("ok  " if ok else "BAD ") + name)
        if not ok:
            failed += 1
            print(f"exit={got} {text}")

    chosen, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2"])
    expect("browser loads the test page", browse(chosen), 0, "TLS")
    expect("browser require-ocsp without staple", browse(chosen, "--require-ocsp"), 4, "OCSP staple")
    proc.kill()

    for args, needle in [
        (["--pin-spki", f"{HOST}=abc"], "--pin-spki"),
        (["--allow-hosts", "*"], "--allow-hosts"),
    ]:
        result = subprocess.run([BROWSER, "text", "https://example.com", *args], capture_output=True, text=True, timeout=15)
        expect("bad flag " + args[0], (result.returncode, result.stdout + result.stderr), 2, needle)

    mcp = subprocess.run([BROWSER, "mcp", "--mcp-guard"], capture_output=True, text=True, timeout=15)
    expect("mcp guard without allow-hosts", (mcp.returncode, mcp.stdout + mcp.stderr), 2, "--mcp-guard")

    print(f"{5 - failed} as expected, {failed} not.")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
