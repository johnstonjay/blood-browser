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

The workflow splits the browser-heavy tests into 10 shards. Each heavy shard
has a 30-minute job limit. A heavy shard attempt may run for 1200 seconds.
The browser build is killed after 900 seconds and retried once. Each test
has a 120-second limit. Blood prints a test name only when that invocation
exits. The timeout wrapper writes command output to a file, so a detached
child cannot keep the job open until GitHub cancels it. Light shards stay
at 2.

`ubuntu-24.04` runners have about 16 GB of RAM. Compiling one native test
peaks at about 15 GB. Locally, `app.native sliders and checkboxes don't show
the page's border` reached 15184884 KB RSS, and the whole heavy-2 shard
peaked at 15170640 KB. The shard peak is that compile, not a leak across
tests. On an uncapped run, every heavy shard peaked near 15 GB and left
about 100 MB of RAM available. A provenance build that did that lost
communication with the server, and the cancelled jobs kept no log.

CI therefore runs Blood in a 13 GiB memory cgroup. The cap leaves RAM for
the runner, and the runner's swap holds the rest of the compile. CI also
sets `BLOOD_JOBS=2` for the browser build, the unit jobs, and provenance.
`BLOOD_JOBS=1` did not remove the peak: heavy-2 still reached 15126508 KB
RSS. Each of those jobs appends `free -m` and the largest processes to
`memory-log.txt` every 30 seconds and uploads that file with `if: always()`.

The 1200-second heavy-shard limit is there because a capped shard swaps and
can pass 600 seconds. On `706384a`, heavy-2 hit the 600-second limit twice
and exited 124, while its memory log kept at least 1753 MB of RAM available.
On `352f739`, with the 1200-second limit, every check passed. heavy-2
finished in 13 minutes 8 seconds. Every heavy shard still used swap, from
8155 MB to 13124 MB, and kept at least 1182 MB of RAM available.

The suite then dropped rendering-fidelity tests that need a native compile
and are not required for headless portal automation. The full list is in
[REMOVED-TESTS.md](REMOVED-TESTS.md). Before that cut the suite had 3325
tests, of which 2702 compiled native. After it, 2641 tests remain, of which
2018 compile native. The removed groups are layout cosmetics, paint
cosmetics, CSS appearance, typography and control appearance, canvas and
WebGL appearance, animation event ordering, print appearance, and a few
render-output cosmetics. Security, sandbox, cookie, secret-redaction,
screenshot and evaluate gating, MCP tools, CDP navigation, HTTP, TLS, and
crash tests stayed.

Removing those tests did not remove the compile peak. After the cut, one
remaining native test, `app.sandbox without allow-scripts suppresses child
code without disabling the parent`, reached 15076796 KB RSS. The heavy-2
shard reached 15197692 KB and passed locally in 379 seconds. Before the cut,
the same shard peaked at 15170640 KB. The 13 GiB cap and the 1200-second
limit stay, because one native compile still needs about 15 GB.

The first CI run after the cut, `91379ba`, passed. Heavy shards finished in
5 minutes 27 seconds to 13 minutes 53 seconds. Under the cap, every heavy
shard still peaked near 13.6 GB RSS and used 7827 MB to 13328 MB of swap.
Each kept at least 1153 MB of RAM available.

On 1 Jan 2027, after `4052a08`, every shard passed locally: heavy shards in
164 to 256 seconds, light shards in 79 to 90 seconds, 3325 tests. The
slowest test was `web.ten thousand finished animations and adoptedStyleSheets
stay within cached native modules` at 10102 ms. `app.a preload with nothing
to run makes its named world only when it is to run at once` passed six
times; its body was 4 ms. No test body was an exact duplicate of another, so
none were removed. Security, sandbox, credential-redaction, secret-field
screenshot and evaluate gating, and TLS tests were left in place.

One job builds the portable browser and stores `dist/blood-browser` in the
Actions cache. The key is the runner OS, `package.lock`, `workspace.blood`,
and the commit. Integration downloads that artifact and does not rebuild. It also runs
`pkg/tls12/tools/ocsp_staple.py` and `tests/net/allow_hosts.py`.
A later workflow can restore the same cache key. The commit is part of the
key so a source change cannot reuse an older binary.
