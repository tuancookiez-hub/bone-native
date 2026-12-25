#!/bin/bash
# On a Mac: builds an app for the simulator (sim) or a real iPhone (phone). There is no Xcode project.
#   tools/iphone.sh sim examples/rain        makes build/sim/Rain.app
# The app folder holds the Blood code, an Info.plist, which also has the name, and perhaps a folder `assets`.
set -eu
cd "$(dirname "$0")/.."
kind=${1:-sim}
app=${2:-examples/rain}
name=$(plutil -extract CFBundleExecutable raw "$app/Info.plist")
python3 tools/names.py "$app"
blood pkg lock >/dev/null
if [ "$kind" = sim ]; then sdk=iphonesimulator; target=ios-sim-arm64; triple=arm64-apple-ios17.0-simulator
else sdk=iphoneos; target=ios-arm64; triple=arm64-apple-ios17.0; fi
export BLOOD_IOS_SDK=$(xcrun --sdk iphoneos --show-sdk-path) BLOOD_IOS_SIMULATOR_SDK=$(xcrun --sdk iphonesimulator --show-sdk-path)
export BLOOD_CC=$(xcrun -f clang)
out=build/$kind/$name.app
rm -rf "$out"; mkdir -p "$out"
# Built for size. Code that calculates a lot, such as the sound of the rain, takes about 40% longer than with BONE_OPT=3.
blood build entry --release --opt=${BONE_OPT:-z} --lto=full --emit staticlib --target $target -o build/$kind/libapp.a
xcrun --sdk $sdk clang -target $triple -isysroot "$(xcrun --sdk $sdk --show-sdk-path)" build/$kind/libapp.a -o "$out/$name" \
  -Wl,-e,_bone_main -Wl,-dead_strip -framework UIKit -framework Foundation -framework QuartzCore -framework CoreGraphics -framework CoreText \
  -framework AudioToolbox -framework AVFAudio -lobjc
strip -x "$out/$name"
cp "$app/Info.plist" "$out/Info.plist"
# Pictures and fonts of the app, if it has any. Fonts belong in assets/fonts.
if [ -d "$app/assets" ]; then cp -R "$app/assets/." "$out/"; fi
codesign -s - -f "$out" 2>/dev/null
ls -l "$out/$name"
