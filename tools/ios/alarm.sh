#!/bin/bash
# Builds the alarm of the iPhone into an app: the class `BoneAlarm` and an extension for the time between two rings. tools/iphone.sh runs this
# for an app with `BoneAlarm` in its Info.plist, with KIND, SDK, TRIPLE, OUT (the app), PARTS (objects to link into it) and APP (its folder).
set -eu
cd "$(dirname "$0")"
root=$(xcrun --sdk "$SDK" --show-sdk-path)
if [ ! -d "$root/System/Library/Frameworks/AlarmKit.framework" ]; then
  echo "This Xcode knows no AlarmKit (it came with Xcode 26). The app is built without its alarm, and hears \"alarm missing\"." >&2
  exit 0
fi
look=$PARTS/alarm; mkdir -p "$look"
tell() { plutil -extract "$1" raw "$APP/Info.plist" 2>/dev/null || echo "$2"; }
name=$(tell CFBundleDisplayName "$(tell CFBundleName App)")
# iOS shows this text when it asks the person.
plutil -extract NSAlarmKitUsageDescription raw "$OUT/Info.plist" >/dev/null 2>&1 || plutil -insert NSAlarmKitUsageDescription -string "$name rings at the time you choose, also when the phone is silent or locked." "$OUT/Info.plist"
# A button works only when the app says in a file which actions it has. Apple's own tool writes that from what the compiler saw.
echo '["AppIntent","LiveActivityIntent","SystemIntent","AppEntity","AppEnum","EntityQuery","AppShortcutsProvider","AppIntentsPackage","DynamicOptionsProvider"]' > "$look/protocols.json"
half() { # NAME FOLDER TRIPLE FILES...   compiles one half and writes its actions into FOLDER
  local name=$1 to=$2 triple=$3 f; shift 3
  xcrun swiftc -sdk "$root" -target "$triple" -swift-version 5 -Osize -wmo -parse-as-library -module-name "$name" "$@" \
    -emit-const-values-path "$look/$name.swiftconstvalues" -Xfrontend -const-gather-protocols-file -Xfrontend "$look/protocols.json"
  for f in "$@"; do case $f in *.swift) echo "$PWD/$f";; esac; done > "$look/$name.sources"; echo "$look/$name.swiftconstvalues" > "$look/$name.values"
  xcrun appintentsmetadataprocessor --output "$to" --toolchain-dir "$(cd "$(dirname "$(xcrun -f swiftc)")/../.." && pwd)" --module-name "$name" \
    --sdk-root "$root" --xcode-version "$(xcodebuild -version | awk 'NR==2{print $3}')" --platform-family iOS --deployment-target "$(echo "$triple" | sed 's/.*ios\([0-9.]*\).*/\1/')" \
    --target-triple "$triple" --source-file-list "$look/$name.sources" --swift-const-vals-list "$look/$name.values" --force > "$look/$name.log" 2>&1 \
    || { cat "$look/$name.log"; exit 1; }
}
half BoneAlarmPart "$OUT" "$TRIPLE" -c shared.swift alarm.swift -o "$PARTS/alarm.o"
ext=$OUT/PlugIns/BoneAlarm.appex; mkdir -p "$ext"
half BoneAlarmWidget "$ext" "${TRIPLE/ios17.4/ios26.0}" -application-extension shared.swift snooze.swift -o "$ext/BoneAlarm" -Xlinker -e -Xlinker _NSExtensionMain -Xlinker -dead_strip
strip -x "$ext/BoneAlarm"
# Apple wants the same version and the same kinds of device as the app's.
cat > "$ext/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>BoneAlarm</string>
<key>CFBundlePackageType</key><string>XPC!</string>
<key>MinimumOSVersion</key><string>26.0</string>
<key>UIRequiredDeviceCapabilities</key><array><string>arm64</string></array>
<key>NSExtension</key><dict><key>NSExtensionPointIdentifier</key><string>com.apple.widgetkit-extension</string></dict>
</dict></plist>
P
set_plist() { plutil -insert "$1" -string "$2" "$ext/Info.plist"; }
set_plist CFBundleIdentifier "$(tell CFBundleIdentifier app).alarm"
set_plist CFBundleName "$name"
set_plist CFBundleDisplayName "$name"
set_plist CFBundleShortVersionString "$(tell CFBundleShortVersionString 1.0)"
set_plist CFBundleVersion "$(tell CFBundleVersion 1)"
plutil -insert UIDeviceFamily -json "$(plutil -extract UIDeviceFamily json -o - "$APP/Info.plist" 2>/dev/null || echo '[1]')" "$ext/Info.plist"
codesign -s - -f "$ext" 2>/dev/null
