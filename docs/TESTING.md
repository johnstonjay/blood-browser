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
job limit. A heavy shard attempt may run for 1200 seconds, because the
13 GiB cap makes Blood swap and a 600-second attempt timed out. Each test
has a 120-second limit. Blood prints a test name only when that invocation
exits. The browser build is killed after 900 seconds and retried once. The
timeout wrapper writes command output to a file, so a detached child cannot
keep the job open until GitHub cancels it. Light shards stay at 2.

Cancelled heavy shards and a browser build kept no log. The check-run
annotation on those jobs was the job time limit, not a runner shutdown
message. A provenance build on the same runner image reported that the
hosted runner lost communication with the server. A successful unit job
logged 15 GiB of RAM and 26 GiB of swap already enabled. The compiler peak
is about 17 GB, so the job depends on that swap. CI sets `BLOOD_JOBS=2` for
the browser build, the unit jobs, and provenance. Each of those jobs also
appends `free -m` and the largest processes to `memory-log.txt` every 30
seconds and uploads that file with `if: always()`.

On 1 Jan 2027, after `4052a08`, every shard passed locally: heavy shards in
164 to 256 seconds, light shards in 79 to 90 seconds, 3325 tests. The
slowest test was `web.ten thousand finished animations and adoptedStyleSheets
stay within cached native modules` at 10102 ms. `app.a preload with nothing
to run makes its named world only when it is to run at once` passed six
times; its body was 4 ms. No test body was an exact duplicate of another, so
none were removed. Security, sandbox, credential-redaction, secret-field
screenshot and evaluate gating, and TLS tests were left in place. With
`BLOOD_JOBS=2`, heavy-1 passed locally in 308 seconds.

The first CI run on `e8599ef` passed. heavy-2's memory log peaked at
15822 MB of RAM in use and 10292 MB of swap, with `blood` at 15315400 KB
RSS. The browser build peaked at 15871 MB of RAM and 5197 MB of swap. The
workspace check peaked at 6388 MB of RAM and used no swap. Heavy shards
finished in 4 to 8 minutes, and the browser build finished in 10 minutes.
The provenance build on that run left 132 MB of RAM available.

The second run, `77973a1`, passed every unit job and the browser build.
Provenance failed after 48 minutes. Its annotation was: `The hosted runner
lost communication with the server. Anything in your workflow that
terminates the runner process, starves it for CPU/Memory, or blocks its
network access can cause this error.` The build step never finished, and
the memory log was not uploaded.

`BLOOD_JOBS=1` did not remove the peak: heavy-2 still reached 15126508 KB
RSS and took 712 seconds locally. Unit jobs and builds now run in a 13 GiB
memory cgroup. Locally, heavy-2 under that cap passed in 390 seconds, peak
RSS was 13598940 KB, and at least 1850 MB of RAM stayed available.

The first CI run on `94240c8` passed, including provenance in 7 minutes 59
seconds. Provenance kept at least 955 MB of RAM available. The browser build
kept at least 1734 MB available. heavy-2 kept at least 1203 MB available.
Blood RSS stayed near 13.6 GB, and swap took the rest.

The second capped run, `706384a`, passed every job except heavy-2. That
shard hit the 600-second limit twice and exited 124. The log was kept. Its
memory log kept at least 1753 MB of RAM available, with 13745 MB of swap in
use. The runner stayed up. The shard was still running when the limit killed
it.

One job builds the portable browser and stores `dist/blood-browser` in the
Actions cache. The key is the runner OS, `package.lock`, `workspace.blood`,
and the commit. Integration downloads that artifact and does not rebuild. It also runs
`pkg/tls12/tools/ocsp_staple.py` and `tests/net/allow_hosts.py`.
A later workflow can restore the same cache key. The commit is part of the
key so a source change cannot reuse an older binary.
