#!/bin/bash
# The rain screen on Android in Bone Native, React Native, Flutter and Kotlin: builds, sizes, memory and start.
# WORK=dir android.sh build          makes the four apps for arm64-v8a, all signed with the same debug key, in $WORK/apk
# WORK=dir android.sh size           exact bytes of each
# WORK=dir android.sh run SERIAL     5 rounds of memory and 10 of cold start on that phone or emulator, in turns
# Needs Linux or a Mac, Java 17, Node 22.11 or newer, Gradle 9.9.4, Flutter 3.50.4 and Blood in PATH, ANDROID_HOME (a copy of your own: Gradle
# adds to it) and ANDROID_NDK_HOME. BONE_KEY: a debug keystore with the password android.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
same=$here/bench/same-screen
WORK=$(mkdir -p "${WORK:-$here/build/bench-android}" && cd "${WORK:-$here/build/bench-android}" && pwd)
RN=0.89.1
tools=$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | head -1)
apps="bone react-native flutter kotlin"
part() { case $1 in
  bone) echo app.tuandev.bonerain/android.app.NativeActivity;;
  react-native) echo com.rnsame/.MainActivity;;
  flutter) echo app.tuandev.flsame/.MainActivity;;
  kotlin) echo app.tuandev.ktrain/.Rain;;
esac; }
# The same signing command for every app.
sign() { "$tools/apksigner" sign --ks "$BONE_KEY" --ks-pass pass:android --out "$WORK/apk/$2.apk" "$1"; }
# Ours has no icon, so the template icons of the others go too.
no_icon() { sed -i.bak -E '/android:(icon|roundIcon)=/{s/android:(icon|roundIcon)="[^"]*"//;}' "$1/AndroidManifest.xml"; rm -rf "$1"/AndroidManifest.xml.bak "$1"/res/mipmap-*; }

build_bone() { (cd "$here" && bash tools/android.sh examples/rain); sign "$here/build/android/Rain.apk" bone; }

build_rn() {
  cd "$WORK"
  [ -d RnSame ] || npx --yes @react-native-community/cli@latest init RnSame --version $RN --skip-git-init --install-pods false --pm npm
  cd RnSame
  cp "$same/react-native/App.tsx" App.tsx
  # In a new project, but not used by this screen. The first one would add native code.
  npm uninstall react-native-safe-area-context @react-native/new-app-screen
  no_icon android/app/src/main
  # As in reactnative.dev/docs/signed-apk-android. Hermes is on in a new project.
  sed -i.bak 's/enableProguardInReleaseBuilds = false/enableProguardInReleaseBuilds = true/' android/app/build.gradle
  grep -q 'enableProguardInReleaseBuilds = true' android/app/build.gradle
  grep -q '^hermesEnabled=true' android/gradle.properties
  (cd android && ./gradlew --no-daemon assembleRelease -PreactNativeArchitectures=arm64-v8a)
  sign android/app/build/outputs/apk/release/app-release.apk react-native
  # On an x86_64 emulator React Native looks for its libraries in lib/x86_64 of the APK and stops. It does find them when Android unpacks them
  # while installing. This second APK is only for running there, its size does not count.
  cp android/app/build.gradle $WORK/build.gradle.keep
  echo 'android { packagingOptions { jniLibs { useLegacyPackaging = true } } }' >> android/app/build.gradle
  (cd android && ./gradlew --no-daemon assembleRelease -PreactNativeArchitectures=arm64-v8a)
  mv $WORK/build.gradle.keep android/app/build.gradle
  sign android/app/build/outputs/apk/release/app-release.apk react-native-unpacked
}

build_flutter() {
  cd "$WORK"
  [ -d flsame ] || flutter create --platforms=android --org app.tuandev flsame
  cd flsame
  cp "$same/flutter/main.dart" lib/main.dart
  no_icon android/app/src/main
  # R8 is on by itself. Without --split-debug-info first, then with it, as docs.flutter.dev/perf/app-size advises.
  flutter build apk --release --split-per-abi --target-platform android-arm64
  sign build/app/outputs/flutter-apk/app-arm64-v8a-release.apk flutter-plain
  flutter build apk --release --split-per-abi --target-platform android-arm64 --split-debug-info=build/symbols
  sign build/app/outputs/flutter-apk/app-arm64-v8a-release.apk flutter
}

build_kotlin() {
  rm -rf "$WORK/KtSame"; cp -R "$same/android" "$WORK/KtSame"; cd "$WORK/KtSame"
  gradle --no-daemon assembleRelease
  sign app/build/outputs/apk/release/app-release.apk kotlin
}

# Installed size: everything in the APK, unpacked. zipped: gzip -9 of the APK, close to what a phone downloads.
size() {
  python3 -I - "$WORK"/apk/*.apk <<'END'
import sys, zipfile, gzip, os
for p in sys.argv[1:]:
    z = zipfile.ZipFile(p).infolist()
    abis = sorted({i.filename.split("/")[1] for i in z if i.filename.startswith("lib/") and i.filename.endswith(".so")})
    kinds = {}
    for i in z:
        n = i.filename
        k = "so" if n.endswith(".so") else "dex" if n.endswith(".dex") else "assets" if n.startswith("assets/") else "rest"
        kinds[k] = kinds.get(k, 0) + i.file_size
    print("size", os.path.basename(p)[:-4], "apk", os.path.getsize(p), "installed", sum(i.file_size for i in z), "zipped", len(gzip.compress(open(p, "rb").read(), 9)),
          "abis", ",".join(abis) or "none", " ".join(f"{k}={v}" for k, v in sorted(kinds.items())))
END
}

run() {
  adb="adb -s $1"
  cores=$($adb shell nproc | tr -d '\r')
  echo "device $($adb shell getprop ro.build.fingerprint | tr -d '\r') abis $($adb shell getprop ro.product.cpu.abilist | tr -d '\r') cores $cores"
  rn=react-native
  case $($adb shell getprop ro.product.cpu.abilist) in x86*) rn=react-native-unpacked;; esac
  echo "react native runs from $rn.apk"
  for a in $apps; do
    file=$a; [ $a = react-native ] && file=$rn
    $adb uninstall "$(part $a | cut -d/ -f1)" >/dev/null 2>&1 || true
    $adb install --abi arm64-v8a "$WORK/apk/$file.apk" >/dev/null && echo "installed $a $($adb shell dumpsys package "$(part $a | cut -d/ -f1)" | grep -m1 primaryCpuAbi | tr -d ' \r')" || echo "FAILED to install $a"
  done
  set -- $apps
  for r in $(seq 0 10); do
    # Round 0 only fills the caches. Each round starts with another app.
    for a in "$@"; do
      id=$(part $a | cut -d/ -f1)
      $adb shell am force-stop $id; sleep 2
      load=$(cut -d' ' -f1 /proc/loadavg 2>/dev/null || echo ?)
      t=$($adb shell am start -W -n "$(part $a)" | tr -d '\r' | awk '/^(Status|LaunchState|TotalTime)/{printf "%s ", $2}')
      if [ $r = 0 ]; then sleep 10; $adb exec-out screencap -p > "$WORK/shot-$a.png"; fi
      if [ $r -ge 1 ] && [ $r -le 5 ]; then
        sleep 10
        m=$($adb shell dumpsys meminfo $id | tr -d '\r' | awk '/TOTAL PSS:/{print $3; exit}')
      else sleep 2; m=-; fi
      echo "run $r $a start $t pss_kb $m alive $($adb shell pidof $id | tr -d '\r' | wc -w) load $load"
      $adb shell am force-stop $id
    done
    first=$1; shift; set -- "$@" $first
  done
}

case ${1:-} in
  build) mkdir -p "$WORK/apk"; for a in ${2:-bone rn flutter kotlin}; do (build_$a); done; size;;
  size) size;;
  run) run "$2";;
  *) grep '^# ' "$0"; exit 1;;
esac
