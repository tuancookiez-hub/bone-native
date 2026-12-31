#!/bin/sh
# Bone Native on a new Mac or Linux computer:
#
#   curl -fsSL https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.sh | sh
#
# Fetches a Python and Bone Native into one folder, and then calls `bone setup`, which says what else is missing and asks. Nothing is installed: the folder
# ~/.bone-native can be deleted, and all is gone but one line in the file of your shell, which `bone setup --off-path` takes away before.
# It needs no sudo. With options, which are those of `bone setup`:
#
#   curl -fsSL https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.sh | sh -s -- --yes --android
#
# BONE_VERSION=0.3.0 takes that version and not the latest, and BONE_FROM a package on this computer, as tools/pack.sh makes it.
set -eu

# All in one function, so that half a script, from a line that broke, does nothing.
get_bone_native() {
  if [ -n "${SUDO_USER:-}" ]; then echo "Without sudo, please: nothing here needs it." >&2; exit 1; fi
  to=$HOME/.bone-native; next=
  for word in "$@"; do
    case "$next$word" in --to) next=to: ;; to:*) to=$word; next= ;; --to=*) to=${word#--to=} ;; esac
  done
  case "$to" in /*) ;; *) to=$PWD/$to ;; esac
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) file='https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.14.11%2B20261215-aarch64-apple-darwin-install_only_stripped.tar.gz'
      sum=31560ea435133f1f81691492e56a84471e618ce242a835eb87e24c79c57c993c ;;
    Linux-x86_64) file='https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.14.11%2B20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz'
      sum=af8720bd1e0d71d84f3da6cbf0d8ac93fc1bc381e868f173c880a3f134bd0b19 ;;
    Linux-aarch64 | Linux-arm64) file='https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.14.11%2B20261215-aarch64-unknown-linux-gnu-install_only_stripped.tar.gz'
      sum=0d5e1d3b73331d78d11d2d8653f20fb6efb1ac2fac62845cd7fdd87dc2da2758 ;;
    *) echo "Blood has no version for this computer: it runs on Macs with Apple's own processor, and on Linux with x86_64 or arm64." >&2; exit 1 ;;
  esac
  if [ -d "$to" ] && [ -n "$(ls -A "$to")" ] && [ ! -f "$to/bone-setup.json" ] && ! ls -d "$to"/python-* >/dev/null 2>&1; then
    echo "$to has other things in it. Name an empty folder with --to." >&2; exit 1
  fi
  new=$to/new; rm -rf "$new"; mkdir -p "$new"

  python=$to/python-3.14.11
  if [ ! -x "$python/bin/python3" ]; then
    # The same file as in tools/setup.json.
    echo "Python, for the tools of Bone Native: about 30 MB"
    curl -fsSL --retry 3 -o "$new/python.tar.gz" "$file"
    checked "$new/python.tar.gz" "$sum"
    tar xzf "$new/python.tar.gz" -C "$new"
    mv "$new/python" "$python"
  fi

  bone=$to/bone-native
  if [ -f "$bone/tools/bone.py" ]; then
    echo "Bone Native is there already and stays as it is."
  else
    if [ -n "${BONE_FROM:-}" ]; then
      cp "$BONE_FROM" "$new/bone.zip"
    else
      site=https://github.com/tuancookiez-hub/bone-native/releases
      # The address of the latest release ends in its tag.
      version=${BONE_VERSION:-$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$site/latest" | sed 's|.*/v||')}
      echo "Bone Native $version"
      curl -fsSL --retry 3 -o "$new/bone.zip" "$site/download/v$version/bone-native-$version.zip"
      checked "$new/bone.zip" "$(curl -fsSL --retry 3 "$site/download/v$version/bone-native-$version.zip.sha256" | cut -d ' ' -f 1)"
    fi
    # With the Python from above, because not every Linux has unzip. It keeps which files are programs.
    "$python/bin/python3" -I - "$new/bone.zip" "$new" <<'E'
import os, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as pack:
    for one in pack.infolist():
        path = pack.extract(one, sys.argv[2])
        if one.external_attr >> 16 & 0o111 and not one.is_dir():
            os.chmod(path, 0o755)
E
    if [ ! -f "$new"/bone-native-*/tools/setup.py ]; then echo "This version of Bone Native has no 'bone setup' yet. Take a later one." >&2; exit 1; fi
    mv "$new"/bone-native-* "$bone"
  fi
  rm -rf "$new"
  "$python/bin/python3" "$bone/tools/bone.py" setup --to "$to" "$@" && printf '\nReady. In a new terminal: bone new my-app --browser\n'
}

checked() {
  is=$(if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d ' ' -f 1)
  if [ "$is" != "$2" ]; then rm -f "$1"; echo "$1 is not the file it should be: its SHA-256 is $is, not $2. Nothing of it was used." >&2; exit 1; fi
}

get_bone_native "$@"
