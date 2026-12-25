#!/bin/bash
# On a Mac: builds an app for the simulator (sim) or a real iPhone (phone). There is no Xcode project.
#   tools/iphone.sh sim examples/rain        makes build/sim/Rain.app
# The app folder holds the Blood code, an Info.plist, which also has the name, and perhaps a folder `assets`.
set -eu
app=$(cd "${2:-$(dirname "$0")/../examples/rain}" && pwd)   # from where you are, so it may be anywhere
cd "$(dirname "$0")/.."
kind=${1:-sim}
name=$(plutil -extract CFBundleExecutable raw "$app/Info.plist")
python3 tools/names.py "$app"
blood pkg lock >/dev/null
if [ "$kind" = sim ]; then sdk=iphonesimulator; target=ios-sim-arm64; triple=arm64-apple-ios17.4-simulator
else sdk=iphoneos; target=ios-arm64; triple=arm64-apple-ios17.4; fi
export BLOOD_IOS_SDK=$(xcrun --sdk iphoneos --show-sdk-path) BLOOD_IOS_SIMULATOR_SDK=$(xcrun --sdk iphonesimulator --show-sdk-path)
export BLOOD_CC=$(xcrun -f clang)
out=build/$kind/$name.app
rm -rf "$out"; mkdir -p "$out"
# Built for size. Code that calculates a lot, such as the sound of the rain, takes about 40% longer than with BONE_OPT=3.
blood build entry --release --opt=${BONE_OPT:-z} --lto=full --emit staticlib --target $target -o build/$kind/libapp.a
# A few things Apple offers to Swift only. An app that wants them brings its own `ios/build.sh`. It gets the variables below, puts
# compiled objects into $PARTS and may add an extension to $OUT. Calls of modules that Bone Native does not know go to its class `BoneAddon`.
parts=build/$kind/parts; rm -rf $parts; mkdir -p $parts; extra=()
if [ -f "$app/ios/build.sh" ]; then
  KIND=$kind SDK=$sdk TRIPLE=$triple OUT="$PWD/$out" PARTS="$PWD/$parts" APP="$app" bash "$app/ios/build.sh"
  extra=($parts/*.o -L"$(xcrun --sdk $sdk --show-sdk-path)/usr/lib/swift" -L"$(dirname "$(xcrun -f swiftc)")/../lib/swift/$sdk")
fi
# Only an app that shows notifications says BoneNotify in its Info.plist.
if [ "$(plutil -extract BoneNotify raw "$app/Info.plist" 2>/dev/null)" = true ]; then extra+=(-framework UserNotifications); fi
xcrun --sdk $sdk clang -target $triple -isysroot "$(xcrun --sdk $sdk --show-sdk-path)" build/$kind/libapp.a ${extra[@]+"${extra[@]}"} -o "$out/$name" \
  -Wl,-e,_bone_main -Wl,-dead_strip -framework UIKit -framework Foundation -framework QuartzCore -framework CoreGraphics -framework CoreText \
  -framework AudioToolbox -framework AVFAudio -framework MediaPlayer -lobjc
strip -x "$out/$name"
cp "$app/Info.plist" "$out/Info.plist"
# An iPad app says UIDeviceFamily 1 and 2 in its Info.plist. Apple then wants it to turn in all four directions on the iPad, so that it can share
# the screen. When the app does not say anything about the iPad, that is added here; the iPhone keeps what the app says.
devices=(--target-device iphone)
if [[ " $(plutil -extract UIDeviceFamily json -o - "$app/Info.plist" 2>/dev/null | tr -c '0-9' ' ') " == *" 2 "* ]]; then
  devices+=(--target-device ipad)
  plutil -extract 'UISupportedInterfaceOrientations~ipad' json -o - "$app/Info.plist" >/dev/null 2>&1 || plutil -insert 'UISupportedInterfaceOrientations~ipad' \
    -json '["UIInterfaceOrientationPortrait","UIInterfaceOrientationPortraitUpsideDown","UIInterfaceOrientationLandscapeLeft","UIInterfaceOrientationLandscapeRight"]' "$out/Info.plist"
fi
# Pictures and fonts of the app, if it has any. Fonts belong in assets/fonts.
if [ -d "$app/assets" ]; then cp -R "$app/assets/." "$out/"; fi
# The icon, when the app folder has an icon.png of 1024 by 1024.
if [ -f "$app/icon.png" ]; then
  set_=build/$kind/Icon.xcassets/AppIcon.appiconset; rm -rf build/$kind/Icon.xcassets; mkdir -p $set_; cp "$app/icon.png" $set_/icon.png
  echo '{"images":[{"filename":"icon.png","idiom":"universal","platform":"ios","size":"1024x1024"}],"info":{"author":"xcode","version":1}}' > $set_/Contents.json
  xcrun actool build/$kind/Icon.xcassets --compile "$out" --platform $sdk --minimum-deployment-target 17.4 ${devices[@]} --app-icon AppIcon \
    --output-partial-info-plist build/$kind/icon.plist >/dev/null
  /usr/libexec/PlistBuddy -c "Merge build/$kind/icon.plist" "$out/Info.plist"
fi
codesign -s - -f "$out" 2>/dev/null
ls -l "$out/$name"
