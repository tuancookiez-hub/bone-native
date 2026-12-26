#!/usr/bin/env bash
# For the checks on GitHub: fetches the Blood that this version needs, and makes sure that it is the right file.
set -euo pipefail
version=0.0.23
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) file=blood-$version-linux-x86_64.tar.gz; sum=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a ;;
  Darwin-arm64) file=blood-$version-macos-arm64.tar.gz; sum=f211878a859e2c230a952092a10b07979783afc18d68ab321f4ea927c3e34355 ;;
  *) echo "No Blood for this machine here. See its releases." >&2; exit 1 ;;
esac
to=${RUNNER_TEMP:-$HOME}/blood; mkdir -p "$to"
curl -fsSL -o "$to/$file" "https://github.com/anomalyco/blood/releases/download/v$version/$file"
echo "$sum  $to/$file" | shasum -a 256 -c -
tar xzf "$to/$file" -C "$to"
bin=$(dirname "$(find "$to" -type f -name blood | head -1)")
[ -z "${GITHUB_PATH:-}" ] || echo "$bin" >> "$GITHUB_PATH"
"$bin/blood" --version
