#!/usr/bin/env bash
# For build.yml: fetches the Bone Native that this app was made with, and the Blood that belongs to it. `bone github` wrote this file.
#   bash .github/bone.sh FOLDER      FOLDER is that of the app
# The version is the first line of the app's file bone.version. `bone move` changes it, and GitHub then builds with the new one too.
set -euo pipefail
version=$(head -1 "$1/bone.version" | tr -d ' \r')
if ! [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then echo "bone.version should begin with a version such as 0.3.0, and not with: $version" >&2; exit 1; fi
name=bone-native-$version; at=https://github.com/tuancookiez-hub/bone-native/releases/download/v$version
cd "$RUNNER_TEMP"
curl -fsSL --retry 3 -O "$at/$name.zip" -O "$at/$name.zip.sha256"
# The checksum that was published with it. A package that does not fit ends the run here.
shasum -a 256 -c "$name.zip.sha256"
unzip -q "$name.zip"
bash "$name/tools/get-blood.sh"
echo "$RUNNER_TEMP/$name/bin" >> "$GITHUB_PATH"
echo "BONE=$RUNNER_TEMP/$name" >> "$GITHUB_ENV"
# The machines of GitHub have the Android SDK, and more than one NDK.
if [ -n "${ANDROID_NDK_LATEST_HOME:-}" ]; then echo "ANDROID_NDK_HOME=$ANDROID_NDK_LATEST_HOME" >> "$GITHUB_ENV"; fi
