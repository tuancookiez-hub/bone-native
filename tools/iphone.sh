#!/bin/bash
# On a Mac: builds an app for the simulator (sim) or a real iPhone (phone). There is no Xcode project.
#   tools/iphone.sh sim examples/rain        makes build/sim/Rain.app
# The app folder holds the Blood code, an Info.plist, which also has the name, and perhaps a folder `assets`.
set -eu
app=$(cd "${2:-$(dirname "$0")/../examples/rain}" && pwd)   # from where you are, so it may be anywhere
cd "$(dirname "$0")/.."
kind=${1:-sim}
# For the times that `bone build` shows at its end, see tools/weight.py.
step() { if [ -n "${BONE_STEPS:-}" ]; then python3 tools/weight.py step "$1"; fi; }
step "getting ready"
name=$(plutil -extract CFBundleExecutable raw "$app/Info.plist")
# tools/live.py has done this already, and says so.
if [ -z "${BONE_READY:-}" ]; then python3 tools/names.py "$app"; fi
# What the app's add-ons need, before anything takes long. See tools/addons.py.
python3 tools/addons.py check iphone "$app/Info.plist"
# What the app says for Apple's privacy file.
python3 tools/privacy.py check "$app"
if [ -z "${BONE_READY:-}" ]; then blood pkg lock >/dev/null; fi
if [ "$kind" = sim ]; then sdk=iphonesimulator; target=ios-sim-arm64; triple=arm64-apple-ios17.4-simulator
else sdk=iphoneos; target=ios-arm64; triple=arm64-apple-ios17.4; fi
export BLOOD_IOS_SDK=$(xcrun --sdk iphoneos --show-sdk-path) BLOOD_IOS_SIMULATOR_SDK=$(xcrun --sdk iphonesimulator --show-sdk-path)
export BLOOD_CC=$(xcrun -f clang)
out=build/$kind/$name.app
# tools/live.py asks for a library that a running app can take: BONE_LIBRARY is its name. Then the app itself stays as it is.
library=${BONE_LIBRARY:-}
if [ -z "$library" ]; then rm -rf "$out"; fi
mkdir -p "$out"
step "Blood"
# Built for size. Code that calculates a lot, such as the sound of the rain, takes about 40% longer than with BONE_OPT=3.
# The names of the functions end up in NAME.app.dSYM and not in the app, see below. Not with --symbols, which would add the lines: Blood 0.0.28 refuses it
# together with --lto=full for Apple, and without --lto=full the app is larger.
blood build entry ${BONE_BUILD:---release --opt=${BONE_OPT:-z} --lto=full} --emit staticlib --target $target -o build/$kind/libapp.a
frameworks=(-framework UIKit -framework Foundation -framework QuartzCore -framework CoreGraphics -framework CoreText
  -framework AudioToolbox -framework AVFAudio -framework MediaPlayer -lobjc)
# Only an app that shows notifications says BoneNotify in its Info.plist.
if [ "$(plutil -extract BoneNotify raw "$app/Info.plist" 2>/dev/null)" = true ]; then frameworks+=(-framework UserNotifications); fi
frameworks+=($(python3 tools/features.py iphone "$app/Info.plist") $(python3 tools/addons.py frameworks))
# iOS checks the signatures of updates. tools/names.py has seen whether the app asks for any.
if grep -q 'HAS_OTA: bool = true' bone/parts.blood; then frameworks+=(-framework Security); fi
# Sound files, for an app that plays some.
if grep -q 'HAS_PLAYER: bool = true' bone/parts.blood; then frameworks+=(-framework AVFoundation -framework CoreMedia); fi
# SQLite is in iOS itself.
if grep -q 'HAS_PHOTO: bool = true' bone/parts.blood; then frameworks+=(-framework ImageIO); fi
if grep -q 'HAS_DB: bool = true' bone/parts.blood; then frameworks+=(-lsqlite3); fi
# Blur, one color and other colors for pictures.
if grep -q 'HAS_PICTURE: bool = true' bone/parts.blood; then frameworks+=(-framework CoreImage); fi
# Shaders.
if grep -q 'HAS_SHADE: bool = true' bone/parts.blood; then frameworks+=(-framework Metal); fi
# GIFs that move.
if grep -q 'HAS_GIF: bool = true' bone/parts.blood; then frameworks+=(-framework ImageIO); fi
# Signing in through a web page, for an app that calls `sign_in`.
if grep -q 'HAS_SIGN: bool = true' bone/parts.blood; then frameworks+=(-framework AuthenticationServices); fi
if [ -n "$library" ]; then
  xcrun --sdk $sdk clang -target $triple -isysroot "$(xcrun --sdk $sdk --show-sdk-path)" -dynamiclib build/$kind/libapp.a -o "$library" \
    -Wl,-u,_bone_live_take -install_name "@rpath/$(basename "$library")" "${frameworks[@]}"
  exit 0
fi
# A few things Apple offers to Swift only. An app that wants them brings its own `ios/build.sh`. It gets the variables below, puts
# compiled objects into $PARTS and may add an extension to $OUT. Calls of modules that Bone Native does not know go to its class `BoneAddon`.
# The alarm is one that comes with Bone Native: an app with BoneAlarm in its Info.plist gets it from tools/ios, unless its own part has one.
parts=build/$kind/parts; rm -rf $parts; mkdir -p $parts; extra=()
# First, because the alarm adds to it.
cp "$app/Info.plist" "$out/Info.plist"
# Updates from this computer, for trying them: iOS wants to know of an address without https.
if [ -n "${BONE_UPDATE_LOCAL:-}" ]; then plutil -replace NSAppTransportSecurity -json '{"NSAllowsLocalNetworking":true}' "$out/Info.plist"; fi
# What Apple wants to have in there for some of our keys, see tools/features.py. After the line above, which would take the keys of BonePins away.
python3 tools/features.py plist "$app/Info.plist" "$out/Info.plist"
export KIND=$kind SDK=$sdk TRIPLE=$triple OUT="$PWD/$out" PARTS="$PWD/$parts" APP="$app"
if [ "$(plutil -extract BoneAlarm raw "$app/Info.plist" 2>/dev/null)" = true ] && ! grep -qs AlarmManager "$app"/ios/*.swift; then bash tools/ios/alarm.sh; fi
if [ -f "$app/ios/build.sh" ]; then bash "$app/ios/build.sh"; fi
step "add-ons and linking"
# The Objective-C and Swift of the add-ons, for an app that has such.
python3 tools/addons.py compile iphone
if ls $parts/*.o >/dev/null 2>&1; then
  extra=($parts/*.o -L"$(xcrun --sdk $sdk --show-sdk-path)/usr/lib/swift" -L"$(dirname "$(xcrun -f swiftc)")/../lib/swift/$sdk")
fi
# What the app may do beyond the usual, such as messages from a server. The simulator reads it from the program itself.
python3 tools/features.py rights "$app/Info.plist" $([ "$kind" = sim ] && echo simulator || echo development) > build/$kind/rights.plist
if [ "$kind" = sim ] && [ -s build/sim/rights.plist ]; then extra+=(-Wl,-sectcreate,__TEXT,__entitlements,build/sim/rights.plist); fi
xcrun --sdk $sdk clang -target $triple -isysroot "$(xcrun --sdk $sdk --show-sdk-path)" build/$kind/libapp.a ${extra[@]+"${extra[@]}"} -o "$out/$name" \
  -Wl,-e,_bone_main -Wl,-dead_strip -Wl,-object_path_lto,build/$kind/lto.o "${frameworks[@]}"
# What a crash report needs to show names: build/KIND/NAME.app.dSYM, beside the app and never in it. It fits only the app of the same build. lto.o is the
# code as the linker made it, which only `dsymutil` reads. Without the debug information of Blood the names of the functions are still in there.
#   atos -arch arm64 -o build/phone/NAME.app.dSYM/Contents/Resources/DWARF/NAME -l LOAD_ADDRESS ADDRESS
rm -rf "$out.dSYM"; xcrun dsymutil "$out/$name" -o "$out.dSYM"; rm -rf build/$kind/lto.o
strip -Sx "$out/$name"
step "pictures, words and signing"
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
# The icon, when the app folder has an icon.png of 1024 by 1024, and the start screen that Info.plist asks for: see tools/icons.py.
set_=build/$kind/Icon.xcassets; rm -rf "$set_"
icon=$(python3 tools/icons.py iphone "$app" "$set_" "$out/Info.plist")
if [ -d "$set_" ]; then
  xcrun actool "$set_" --compile "$out" --platform $sdk --minimum-deployment-target 17.4 ${devices[@]} ${icon:+--app-icon AppIcon} \
    --output-partial-info-plist build/$kind/icon.plist >/dev/null
  if [ -n "$icon" ]; then /usr/libexec/PlistBuddy -c "Merge build/$kind/icon.plist" "$out/Info.plist"; fi
fi
# The languages of the app, when it has a folder `words`: named in Info.plist, with the app's name and its questions in each of them.
if [ -d "$app/words" ]; then python3 tools/words.py iphone "$app" "$out"; fi
# Apple's privacy file, from the calls that are left in the finished program. An extension was signed before it got its own.
python3 tools/privacy.py write "$app" "$out"
for part in "$out"/PlugIns/*.appex; do if [ -d "$part" ]; then codesign -s - -f --preserve-metadata=identifier,entitlements,flags "$part" 2>/dev/null; fi; done
codesign -s - -f "$out" 2>/dev/null
ls -l "$out/$name"
