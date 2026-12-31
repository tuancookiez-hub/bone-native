#!/usr/bin/env bash
# The package of a release: tools/pack.sh 0.1.0 makes build/release/bone-native-0.1.0.zip and its checksum, from what is committed.
# It has what an app needs. The measuring scripts and the pictures of the README stay in the repo.
set -euo pipefail
cd "$(dirname "$0")/.."
name=bone-native-$1; out=build/release
rm -rf "$out"; mkdir -p "$out"
git archive --format=zip --prefix="$name/" -o "$out/$name.zip" HEAD bin bone droid entry examples kits ota tools package.lock workspace.blood LICENSE THIRD_PARTY_NOTICES.md README.md CHANGELOG.md docs/guide
cd "$out"; if command -v sha256sum > /dev/null; then sha256sum "$name.zip"; else shasum -a 256 "$name.zip"; fi | tee "$name.zip.sha256"
