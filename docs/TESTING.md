# How to run tests

All commands run from the repository root.

## Toolchain and build

```sh
./install.sh doctor
./install.sh build --prefix "$PWD/out"
./out/bin/blood-browser --version
sha256sum ./out/bin/blood-browser
```

`doctor` must find Clang 16 or later, and the build needs about 20 GB of
memory and swap together. The pinned compiler is Blood 0.0.28.

## Suites used for the toolchain change

```sh
export PATH="$HOME/.blood/bin:$PATH"
blood check
blood test --all-reaching --slowest 30
blood test pkg/tls12 pkg/netio pkg/net
node tests/smoke/smoke.mjs ./out/bin/blood-browser --js
node packaging/font-smoke.mjs ./out/bin/blood-browser
sh tests/buildtime/installer.sh
blood build tls12.probe.main -o /tmp/bb-tls12-probe
python3 pkg/tls12/tools/matrix.py /tmp/bb-tls12-probe
python3 pkg/tls12/tools/ocsp_staple.py /tmp/bb-tls12-probe
blood build netprobe.main -o /tmp/net-release
timeout 200 python3 tests/net/local.py /tmp/net-release --bench 10000
python3 tests/net/allow_hosts.py /tmp/net-release ./out/bin/blood-browser
```

The pull request integration job runs both scripts. The browser argument is
the cached build artifact.

## Build provenance

From a clean checkout of a known commit, with Blood 0.0.28:

```sh
./install.sh build --prefix "$PWD/out"
blood --version
git rev-parse HEAD
sha256sum ./out/bin/blood-browser
```

The provenance workflow checks out the pull request head SHA, not GitHub's
merge commit, and builds that tree. It uploads the binary with
`provenance.txt` and records a build attestation for the binary. The record
contains the head commit, the toolchain, and the SHA-256.

`tests/net/local.py` needs the Python packages `cryptography`, `h2`, `brotli`
and `zstandard`.

Playwright, Puppeteer, Selenium, test262 and web-platform-tests are described
in [CONFORMANCE.md](CONFORMANCE.md). They are not required to review the
toolchain pin.

## Pull request CI

Pull request jobs run on `ubuntu-24.04`. This fork has no Jog runners.
A pull request starts those jobs when it is opened, reopened, or synchronized.
Editing the description does not start another run.

Successful heavy unit-test shards finished in about 3.5 to 7 minutes. The
workflow splits that pool into 10 shards. Each heavy shard has a 30-minute
job limit, enough for setup, a 600-second attempt, and one retry. Each test
has a 120-second limit, and the shard prints each test name before it runs.
The browser build is killed after 900 seconds and retried once. The timeout
wrapper writes command output to a file and stops its log follower even if
that follower does not exit. A validation step stops after 22 minutes, before
the job limit, so a hung shard still uploads its log. Light shards stay at 2.

One job builds the portable browser and stores `dist/blood-browser` in the
Actions cache. The key is the runner OS, `package.lock`, `workspace.blood`,
and the commit. Integration downloads that artifact and does not rebuild. It also runs
`pkg/tls12/tools/ocsp_staple.py`, `tests/net/allow_hosts.py`, and
`tests/secret_fd.py`.
A later workflow can restore the same cache key. The commit is part of the
key so a source change cannot reuse an older binary.
