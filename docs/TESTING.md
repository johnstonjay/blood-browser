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
workflow splits that pool into 10 shards. Each heavy shard has a 25-minute
job limit. The wrapper stops a shard at 600 seconds. Each test body has a
120-second limit. The slowest test in the full suite is about 10 seconds, so
that limit is for a hang, not for a slow pass. Blood holds shard output until
the process exits, even on a pseudo-terminal, so the wrapper prints the lane
name first and a heartbeat every 30 seconds. The heartbeat says Blood has not
printed a test name until that invocation exits. At the 600-second limit the
wrapper dumps the live process group, thread wait channels, and the shard's
test list, then kills the group. The dump is capped at 20 seconds, and a
watchdog kills the group if the wrapper itself stops making progress. If the
wrapper is still running 5 seconds later, the watchdog kills the wrapper so
the job fails and keeps the log. A
timeout is not retried. An ordinary
failure is retried once. The dump is uploaded with `if: always()`. The job
limit is 25 minutes, above the wrapper limit and under 30, so the wrapper
fails first and GitHub keeps the log. A per-test probe is not used: a cold
`blood test` can spend about three minutes before it prints a name, and a
probe of the whole shard can run past the job limit. The browser build uses
the same wrapper with a 600-second limit. Light shards stay at 2.

On 1 Jan 2027, after `4052a08`, every shard passed locally: heavy shards in
164 to 256 seconds, light shards in 79 to 90 seconds, 3325 tests. The
slowest test was `web.ten thousand finished animations and adoptedStyleSheets
stay within cached native modules` at 10102 ms. `app.a preload with nothing
to run makes its named world only when it is to run at once` passed six
times; its body was 4 ms, and each separate `blood test` invocation spent
about 145 seconds in setup. No test body was an exact duplicate of another,
so none were removed. Security, sandbox, credential-redaction, secret-field
screenshot and evaluate gating, and TLS tests were left in place.

Pull request unit jobs on `981e23b` and `8ea5c76` cancelled random heavy
shards at the 30-minute limit. Those cancelled jobs kept no log. The same
shards passed locally in under 5 minutes. On `a011394`, heavy-2 was cancelled
at the job limit while the other heavy shards passed in under 7 minutes.
heavy-2 passed locally in 286 seconds; its slowest test was
`app.a click waits for its target as long as the job may take` at 5535 ms.
A later local pass of all ten heavy shards finished in 161 to 278 seconds.
The cancelled job kept no log, so that run did not name a hanging test.
Retrying a 600-second timeout and then probing each test could run past the
job limit, which is why a timeout now dumps stacks and exits.

One job builds the portable browser and stores `dist/blood-browser` in the
Actions cache. The key is the runner OS, `package.lock`, `workspace.blood`,
and the commit. Integration downloads that artifact and does not rebuild. It also runs
`pkg/tls12/tools/ocsp_staple.py` and `tests/net/allow_hosts.py`.
A later workflow can restore the same cache key. The commit is part of the
key so a source change cannot reuse an older binary.
