#!/usr/bin/env bash
# For the checks on GitHub: fetches the Blood that this version needs, and makes sure that it is the right file.
set -euo pipefail
version=0.0.28
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) file=blood-$version-linux-x86_64.tar.gz; sum=6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b ;;
  Darwin-arm64) file=blood-$version-macos-arm64.tar.gz; sum=67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1 ;;
  *) echo "No Blood for this machine here. See its releases." >&2; exit 1 ;;
esac
to=${RUNNER_TEMP:-$HOME}/blood; mkdir -p "$to"
curl -fsSL -o "$to/$file" "https://github.com/anomalyco/blood/releases/download/v$version/$file"
echo "$sum  $to/$file" | shasum -a 256 -c -
tar xzf "$to/$file" -C "$to"
bin=$(dirname "$(find "$to" -type f -name blood | head -1)")
[ -z "${GITHUB_PATH:-}" ] || echo "$bin" >> "$GITHUB_PATH"
"$bin/blood" --version
