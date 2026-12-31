"""Per-host OCSP checks against the real browser.

python3 tests/ocsp_hosts.py /path/to/blood-browser
"""
import base64
import hashlib
import os
import socket
import subprocess
import sys
import tempfile
import time

BROWSER = os.path.abspath(sys.argv[1])
LISTED = "listed.example.test"
PINNED = "pinned.example.test"
DIR = tempfile.TemporaryDirectory(prefix="ocsp-hosts-")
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


def browse(host, port, *extra):
    result = subprocess.run(
        [BROWSER, "text", f"https://{host}:{port}/", "--ca-file", f"{ROOT}/ca.pem",
         "--host-resolver-rules", f"MAP {host} 127.0.0.1", "--timeout", "15000", *extra],
        capture_output=True, text=True, timeout=25,
    )
    return result.returncode, result.stdout + result.stderr


def main():
    write("ca.cnf", "[req]\ndistinguished_name=n\nx509_extensions=v3\nprompt=no\n[n]\nCN=OCSP Hosts CA\n[v3]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\n")
    sh("openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.pem", "-days", "2", "-config", "ca.cnf")
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "leaf.key", "-out", "leaf.csr", "-subj", f"/CN={LISTED}")
    write("leaf.ext", f"basicConstraints=CA:FALSE\nsubjectAltName=DNS:{LISTED},DNS:{PINNED}\nextendedKeyUsage=serverAuth\n")
    sh("openssl", "x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "leaf.pem", "-days", "2", "-extfile", "leaf.ext")
    serial = sh("openssl", "x509", "-in", "leaf.pem", "-noout", "-serial").strip().split("=", 1)[1]
    write("index.txt", f"V\t300101000000Z\t\t{serial}\tunknown\t/CN={LISTED}\n")
    write("serial", "1000\n")
    write("ca_db.cnf", f"[ca]\ndefault_ca=CA_default\n[CA_default]\ndir={ROOT}\ndatabase=index.txt\nserial=serial\nnew_certs_dir=.\ncertificate=ca.pem\nprivate_key=ca.key\ndefault_md=sha256\npolicy=pol\nunique_subject=no\n[pol]\ncommonName=supplied\n")
    sh("openssl", "ocsp", "-issuer", "ca.pem", "-cert", "leaf.pem", "-reqout", "leaf.req", "-no_nonce")
    sh("openssl", "ocsp", "-index", "index.txt", "-rsigner", "ca.pem", "-rkey", "ca.key", "-CA", "ca.pem", "-reqin", "leaf.req", "-respout", "good.der", "-ndays", "1", "-no_nonce")
    spki = sh("openssl", "x509", "-in", "leaf.pem", "-pubkey", "-noout")
    open(os.path.join(ROOT, "spki.pem"), "w").write(spki)
    der = subprocess.run(["openssl", "pkey", "-pubin", "-in", "spki.pem", "-pubout", "-outform", "DER"], cwd=ROOT, capture_output=True, check=True).stdout
    pin = base64.b64encode(hashlib.sha256(der).digest()).decode()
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
    expect("listed host without a staple is refused", browse(LISTED, chosen, "--require-ocsp-hosts", LISTED), 4, "OCSP staple")
    expect(
        "unlisted pinned host without a staple loads",
        browse(PINNED, chosen, "--require-ocsp-hosts", LISTED, "--pin-spki", f"{PINNED}={pin}"),
        0, "TLS",
    )
    proc.kill()

    chosen, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2", "-status_file", "good.der"])
    expect("listed host with a good staple loads", browse(LISTED, chosen, "--require-ocsp-hosts", LISTED), 0, "TLS")
    proc.kill()

    both = subprocess.run(
        [BROWSER, "text", "https://example.com", "--require-ocsp", "--require-ocsp-hosts", LISTED],
        capture_output=True, text=True, timeout=15,
    )
    expect("both OCSP flags exit 2", (both.returncode, both.stdout + both.stderr), 2, "not both")

    print(f"{4 - failed} as expected, {failed} not.")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
