#!/usr/bin/env bash
# Builds an app for Android: tools/android.sh examples/rain
# Needs the Android SDK and NDK (ANDROID_HOME, ANDROID_NDK_HOME), Java for the signing tool, and Blood. The result is build/android/NAME.apk.
set -euo pipefail
cd "$(dirname "$0")/.."
app=${1:-examples/rain}
short=$(basename "$app")
name="$(echo "${short:0:1}" | tr a-z A-Z)${short:1}"
tools=$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | tail -1)
platform=$(ls -d "$ANDROID_HOME"/platforms/android-* | sort -V | tail -1)
out=build/android
python3 tools/names.py "$app"
blood pkg lock
rm -rf "$out/$name"; mkdir -p "$out/$name/lib/arm64-v8a"
# Built for size, like the iPhone app.
blood build droid --release --opt=${BONE_OPT:-z} --lto=full --emit cdylib --target android-arm64 -o "$out/$name/lib/arm64-v8a/libapp.so"
sed -e "s/{id}/app.tuandev.bone$short/" -e "s/{name}/$name/" tools/AndroidManifest.xml > "$out/$name/AndroidManifest.xml"
# Pictures and fonts of the app, if it has any. Fonts belong in assets/fonts.
extra=(); if [ -d "$app/assets" ]; then extra=(-A "$app/assets"); fi
"$tools/aapt2" link ${extra[@]+"${extra[@]}"} -I "$platform/android.jar" --manifest "$out/$name/AndroidManifest.xml" -o "$out/$name.raw"
(cd "$out/$name" && zip -q0r "../$name.raw" lib)
"$tools/zipalign" -f -P 16 4 "$out/$name.raw" "$out/$name.apk"
key=${BONE_KEY:-$out/debug.keystore}
[ -f "$key" ] || keytool -genkeypair -keystore "$key" -storepass android -keypass android -alias bone -dname CN=debug -keyalg RSA -validity 10000 2>/dev/null
"$tools/apksigner" sign --ks "$key" --ks-pass "pass:${BONE_KEY_PASS:-android}" "$out/$name.apk"
rm "$out/$name.raw"
ls -l "$out/$name.apk" "$out/$name/lib/arm64-v8a/libapp.so"
