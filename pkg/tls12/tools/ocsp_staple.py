#!/usr/bin/env python3
"""Loopback OCSP stapling and SPKI pin checks against the tls12 probe.

Makes a temporary CA, staples a good and a revoked response, and checks
must-staple, --require-ocsp, and --pin-spki. Needs OpenSSL 3.
"""
import base64, hashlib, os, socket, subprocess, sys, tempfile, time

PROBE = os.path.abspath(sys.argv[1])
D = tempfile.TemporaryDirectory(prefix="tls12-ocsp-")
DIR = D.name
HOST = "site.example.test"


def sh(*args):
    r = subprocess.run(args, cwd=DIR, capture_output=True, text=True, timeout=30)
    if r.returncode:
        sys.exit(f"{' '.join(args)}\n{r.stderr}")
    return r.stdout


def write(name, text):
    open(os.path.join(DIR, name), "w").write(text)


def port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def probe(p, *extra):
    r = subprocess.run(
        [PROBE, HOST, str(p), "--ca", f"{DIR}/ca.pem", "--connect", "127.0.0.1", *extra],
        capture_output=True, text=True, timeout=15,
    )
    return r.returncode, r.stdout + r.stderr


def serve(args):
    p = port()
    proc = subprocess.Popen(
        ["openssl", "s_server", "-accept", f"127.0.0.1:{p}", "-quiet", "-www", *args],
        cwd=DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", p), 0.1).close()
            return p, proc
        except OSError:
            time.sleep(0.05)
    proc.kill()
    sys.exit("s_server did not start")


def main():
    write("ca.cnf", """[req]\ndistinguished_name=n\nx509_extensions=v3\nprompt=no
[n]\nCN=OCSP Test CA
[v3]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign
[ocsp]\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=OCSPSigning
""")
    sh("openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key", "-out", "ca.pem", "-days", "30", "-config", "ca.cnf")
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "leaf.key", "-out", "leaf.csr", "-subj", f"/CN={HOST}")
    write("leaf.ext", f"basicConstraints=CA:FALSE\nsubjectAltName=DNS:{HOST}\nextendedKeyUsage=serverAuth\n")
    sh("openssl", "x509", "-req", "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "leaf.pem", "-days", "10", "-extfile", "leaf.ext")
    write("must.ext", f"basicConstraints=CA:FALSE\nsubjectAltName=DNS:{HOST}\nextendedKeyUsage=serverAuth\ntlsfeature=status_request\n")
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "must.key", "-out", "must.csr", "-subj", f"/CN={HOST}")
    sh("openssl", "x509", "-req", "-in", "must.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "must.pem", "-days", "2", "-extfile", "must.ext")

    write("index.txt", "")
    write("serial", "1000\n")
    write("ca_db.cnf", f"""[ca]\ndefault_ca=CA_default
[CA_default]\ndir={DIR}\ndatabase=index.txt\nserial=serial\nnew_certs_dir=.\ncertificate=ca.pem\nprivate_key=ca.key\ndefault_md=sha256\npolicy=pol\nunique_subject=no
[pol]\ncommonName=supplied
""")
    # Index the leaf as valid so openssl ocsp can sign a response.
    # Build an index line OpenSSL OCSP will treat as valid: V, expiry, empty revoke, serial, unknown, subject.
    serial = sh("openssl", "x509", "-in", "leaf.pem", "-noout", "-serial").strip().split("=", 1)[1]
    write("index.txt", f"V\t300101000000Z\t\t{serial}\tunknown\t/CN={HOST}\n")
    sh("openssl", "ocsp", "-issuer", "ca.pem", "-cert", "leaf.pem", "-reqout", "leaf.req", "-no_nonce")
    sh("openssl", "ocsp", "-index", "index.txt", "-rsigner", "ca.pem", "-rkey", "ca.key",
       "-CA", "ca.pem", "-reqin", "leaf.req", "-respout", "good.der", "-ndays", "1", "-no_nonce")

    der = subprocess.run(["openssl", "x509", "-in", "leaf.pem", "-outform", "DER"], cwd=DIR, capture_output=True, check=True).stdout
    # SPKI is inside the certificate; hash the openssl-extracted public key info.
    spki = subprocess.run(["openssl", "x509", "-in", "leaf.pem", "-pubkey", "-noout"], cwd=DIR, capture_output=True, check=True).stdout
    # openssl -pubkey writes PEM of SPKI. Convert to DER.
    open(os.path.join(DIR, "spki.pem"), "wb").write(spki)
    spki_der = subprocess.run(["openssl", "pkey", "-pubin", "-in", "spki.pem", "-pubout", "-outform", "DER"], cwd=DIR, capture_output=True, check=True).stdout
    pin = base64.b64encode(hashlib.sha256(spki_der).digest()).decode()

    bad = 0
    ok = 0

    def expect(name, result, want_ok, reason=""):
        nonlocal bad, ok
        code, text = result
        if want_ok:
            good = code == 0 and "ok=yes" in text
        else:
            # A crash, timeout, or setup failure is not a rejection.
            good = code in (1, 2) and "ok=yes" not in text and reason in text
            if code not in (0, 1, 2):
                good = False
        print(("ok  " if good else "BAD ") + name)
        if good:
            ok += 1
        else:
            bad += 1
            print(f"exit={code} {text}")

    # No staple, default policy: accepted.
    p, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2"])
    expect("1.2 no staple", probe(p), True)
    expect("1.2 require-ocsp without staple", probe(p, "--require-ocsp"), False, "This connection requires an OCSP staple, and none was sent.")
    proc.kill()

    p, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2", "-status_file", "good.der"])
    expect("1.2 good staple", probe(p), True)
    resumed = probe(p, "--times", "2")
    expect("1.2 second handshake can resume", resumed, True)
    if resumed[1].count("resumed=true") != 1:
        bad += 1
        print("BAD  1.2 second handshake can resume")
        print(resumed[1])
    held = probe(p, "--times", "2", "--require-ocsp")
    expect("1.2 require-ocsp does not resume", held, True)
    if "resumed=true" in held[1]:
        bad += 1
        print("BAD  1.2 require-ocsp does not resume")
        print(held[1])
    expect("1.2 good staple require-ocsp", probe(p, "--require-ocsp"), True)
    expect("1.2 matching pin", probe(p, "--pin-spki", f"{HOST}={pin}"), True)
    expect("1.2 pin host trailing dot", probe(p, "--pin-spki", f"{HOST.upper()}.={pin}"), True)
    expect("1.2 backup pin", probe(p, "--pin-spki", f"{HOST}=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=", "--pin-spki", f"{HOST}={pin}"), True)
    expect("1.2 wrong pin", probe(p, "--pin-spki", f"{HOST}=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="), False, "The server's public key doesn't match the SPKI pin")
    expect("1.2 malformed pin", probe(p, "--pin-spki", f"{HOST}=abc"), False, "error=setup pin=")
    forged = bytearray(open(os.path.join(DIR, "good.der"), "rb").read())
    forged[-1] ^= 0x01
    open(os.path.join(DIR, "flipped.der"), "wb").write(forged)
    proc.kill()

    p, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2", "-status_file", "flipped.der"])
    expect("1.2 forged staple signature", probe(p, "--require-ocsp"), False, "The OCSP staple was signed by a certificate the issuer didn't authorize.")
    proc.kill()

    # A second leaf, so the staple names the wrong serial.
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "other.key", "-out", "other.csr", "-subj", f"/CN={HOST}")
    sh("openssl", "x509", "-req", "-in", "other.csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-CAcreateserial", "-out", "other.pem", "-days", "2", "-extfile", "leaf.ext")
    other_serial = sh("openssl", "x509", "-in", "other.pem", "-noout", "-serial").strip().split("=", 1)[1]
    write("index.txt", f"V\t300101000000Z\t\t{other_serial}\tunknown\t/CN={HOST}\n")
    sh("openssl", "ocsp", "-issuer", "ca.pem", "-cert", "other.pem", "-reqout", "other.req", "-no_nonce")
    sh("openssl", "ocsp", "-index", "index.txt", "-rsigner", "ca.pem", "-rkey", "ca.key",
       "-CA", "ca.pem", "-reqin", "other.req", "-respout", "other.der", "-ndays", "1", "-no_nonce")
    p, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2", "-status_file", "other.der"])
    expect("1.2 staple for the wrong serial", probe(p, "--require-ocsp"), False, "The OCSP staple is for a different certificate.")
    proc.kill()

    # Look-alike issuer: same subject as the real CA, different key, signs a good staple.
    sh("openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "fake.key", "-out", "fake.pem", "-days", "2", "-config", "ca.cnf")
    write("index.txt", f"V\t300101000000Z\t\t{serial}\tunknown\t/CN={HOST}\n")
    write("ca_db.cnf", f"""[ca]\ndefault_ca=CA_default
[CA_default]\ndir={DIR}\ndatabase=index.txt\nserial=serial\nnew_certs_dir=.\ncertificate=fake.pem\nprivate_key=fake.key\ndefault_md=sha256\npolicy=pol\nunique_subject=no
[pol]\ncommonName=supplied
""")
    sh("openssl", "ocsp", "-issuer", "fake.pem", "-cert", "leaf.pem", "-reqout", "fake.req", "-no_nonce")
    sh("openssl", "ocsp", "-index", "index.txt", "-rsigner", "fake.pem", "-rkey", "fake.key",
       "-CA", "fake.pem", "-reqin", "fake.req", "-respout", "lookalike.der", "-ndays", "1", "-no_nonce")
    p, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-cert_chain", "fake.pem", "-tls1_2", "-status_file", "lookalike.der"])
    expect("1.2 look-alike issuer staple", probe(p, "--require-ocsp"), False, "The OCSP staple is for a different certificate.")
    proc.kill()

    p, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_2", "-status_file", "good.der"])
    later = str(int(time.time()) + 2 * 86400)
    expect("1.2 stale staple", probe(p, "--require-ocsp", "--now", later), False, "The OCSP staple has expired.")
    proc.kill()

    p, proc = serve(["-cert", "leaf.pem", "-key", "leaf.key", "-tls1_3", "-status_file", "good.der"])
    expect("1.3 good staple", probe(p), True)
    proc.kill()

    p, proc = serve(["-cert", "must.pem", "-key", "must.key", "-tls1_2"])
    expect("must-staple without staple", probe(p), False, "The server's certificate requires an OCSP staple, and none was sent.")
    proc.kill()

    print(f"{ok} as expected, {bad} not.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
