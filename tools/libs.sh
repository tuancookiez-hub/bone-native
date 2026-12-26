#!/usr/bin/env bash
# Google's own libraries, for purchases (BoneShop) and for messages from a server (BonePush). tools/android.sh calls this, and only for apps with
# one of these keys in their Info.plist. Which files, and their checksums, is in tools/libs/lock.txt; tools/libs/lock.py writes it anew.
#   tools/libs.sh open "shop push" OUT MANIFEST APP_FOLDER    before aapt2 links: fetches, takes apart, merges the manifests, compiles the resources
#   tools/libs.sh dex OUT APK_FOLDER                          after it: makes classes2.dex and so on
# Needs from the Android SDK aapt2, d8.jar and android.jar, and Java 11 or later to run d8.jar. There is no Java compiler and no Gradle.
# The files are kept in BONE_STORE, or in build/libs. BONE_SHRINK=0 keeps all their code: the app is larger and the build is quicker.
set -euo pipefail
cd "$(dirname "$0")/.."
tools=$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | tail -1)
platform=$(ls -d "$ANDROID_HOME"/platforms/android-* | sort -V | tail -1)
java=java; if [ -n "${JAVA_HOME:-}" ]; then java="$JAVA_HOME/bin/java"; fi
case "$1" in
open)
  python3 -I tools/libs/pack.py open "$2" "${BONE_STORE:-build/libs}" "$3" "$4" "$5"
  mkdir -p "$3/flat"
  for res in "$3"/res/*/; do
    [ -d "$res" ] || continue
    "$tools/aapt2" compile --dir "$res" -o "$3/flat/$(basename "$res").zip"
  done ;;
dex)
  python3 -I tools/libs/pack.py names "$2"
  if [ "${BONE_SHRINK:-1}" = 0 ]; then
    "$java" -cp "$tools/lib/d8.jar" com.android.tools.r8.D8 --release --min-api 28 --lib "$platform/android.jar" --output "$2/code.zip" "@$2/inputs.txt"
  else
    # R8 is in the same file as D8, and leaves out what nobody calls. Without that, a purchase would bring all of Kotlin along.
    "$java" -cp "$tools/lib/d8.jar" com.android.tools.r8.R8 --release --min-api 28 --lib "$platform/android.jar" --pg-conf "$2/rules.pro" --pg-conf "$2/manifest.pro" \
      --output "$2/code.zip" "@$2/inputs.txt"
  fi
  python3 -I tools/libs/pack.py put "$2" "$3" ;;
*) echo "tools/libs.sh open or dex" >&2; exit 1 ;;
esac
