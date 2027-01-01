#!/usr/bin/env bash
# Build the portable Linux browser, or reuse dist/blood-browser when CI restored it.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
out="$root/dist/blood-browser"
if [[ -x $out ]]; then
  echo "reusing $out"
  "$out" version
  exit 0
fi
sysroot=${BLOOD_SYSROOT:-"${RUNNER_TEMP:-/tmp}/sysroot"}
if [[ ! -d $sysroot ]]; then
  "$root/packaging/glibc/sysroot.sh" x64 "$sysroot"
fi
export PATH="$HOME/.blood/bin:$HOME/.local/bin:$PATH"
export BLOOD_SYSROOT="$sysroot"
export BLOOD_CC="$root/packaging/glibc/clang"
"$root/install.sh" build
test -x "$HOME/.local/bin/blood-browser"
mkdir -p "$root/dist"
cp "$HOME/.local/bin/blood-browser" "$out"
chmod +x "$out"
"$out" version
if command -v blood >/dev/null; then
  blood --version > "$root/dist/toolchain.txt"
fi
