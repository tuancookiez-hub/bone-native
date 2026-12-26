#!/usr/bin/env bash
# Films an example that plays by itself, on a simulator or an emulator that runs: tools/film.sh iphone|android examples/looks
# The app is copied first. The line "// film: ..." in its code becomes code there, which is how it presses its own buttons.
# The results are build/film/NAME-iphone.mp4 or -android.mp4, and a picture from the start and the end.
set -euo pipefail
kind=$1; app=${2%/}; name=$(basename "$app")
cd "$(dirname "$0")/.."
out=build/film; mkdir -p "$out"; rm -rf "build/$name"; cp -r "$app" "build/$name"
sed -i.old -E 's#^( *)// film: #\1#' "build/$name/app.blood"; rm "build/$name/app.blood.old"
id=$(python3 -c 'import plistlib,sys; print(plistlib.load(open(sys.argv[1],"rb"))["CFBundleIdentifier"])' "$app/Info.plist")
title="$(echo "${name:0:1}" | tr a-z A-Z)${name:1}"
if [ "$kind" = iphone ]; then
  bash tools/iphone.sh sim "build/$name"
  xcrun simctl install booted "$(ls -d build/sim/"$title".app)"
  xcrun simctl io booted recordVideo --codec h264 --force "$out/$name-iphone.mp4" & film=$!
  sleep 4
  xcrun simctl launch booted "$id"
  sleep 1; xcrun simctl io booted screenshot "$out/$name-iphone-1.png"
  sleep 13; xcrun simctl io booted screenshot "$out/$name-iphone-2.png"
  kill -INT $film; wait $film || true
  xcrun simctl spawn booted launchctl list | grep "$id" || { echo "the app is gone"; ls ~/Library/Logs/DiagnosticReports; exit 1; }
else
  bash tools/android.sh "build/$name"
  adb install -r "build/android/$title.apk"
  adb logcat -c || true
  adb shell screenrecord --time-limit 18 /sdcard/film.mp4 & film=$!
  sleep 2
  adb shell monkey -p "$id" -c android.intent.category.LAUNCHER 1 > /dev/null
  sleep 2; adb exec-out screencap -p > "$out/$name-android-1.png"
  sleep 11; adb exec-out screencap -p > "$out/$name-android-2.png"
  wait $film || true; adb pull /sdcard/film.mp4 "$out/$name-android.mp4"
  adb logcat -d | grep -E "AndroidRuntime|DEBUG  |System.err|blood|JNI|AudioTrack" | tail -60 > "$out/$name-android.txt" || true
  adb shell pidof "$id" || { echo "the app is gone"; cat "$out/$name-android.txt"; exit 1; }
fi
ls -l "$out"
