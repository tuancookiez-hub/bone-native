#!/usr/bin/env bash
# Builds an app for Android: tools/android.sh examples/rain
# An app that uses `cmds.alarm_set` says so in its Info.plist: <key>BoneAlarm</key><true/>. Only then does it get the permissions, the
# classes and the sound of the alarm.
# An app that uses `cmds.notify` says <key>BoneNotify</key><true/> in the same way.
# What else an app may ask for in this way is in tools/features.py. With BoneShop or BonePush, tools/libs.sh adds Google's own libraries.
# BONE_ABIS says for which processors: arm64-v8a, x86_64 or both. Without it arm64-v8a alone, so that the app does not grow. x86_64 is for
# emulators, which then need not translate. It needs a Blood that has the target android-x64, and 0.0.23 has not.
# BONE_BUNDLE=1 makes the .aab for Google Play in place of the .apk, with the same content. It needs your own key: see tools/bundle.py.
# Needs the Android SDK and NDK (ANDROID_HOME, ANDROID_NDK_HOME), Java for the signing tool, and Blood. The result is build/android/NAME.apk or NAME.aab.
set -euo pipefail
top=$(cd "$(dirname "$0")/.." && pwd)
app=$(cd "${1:-$top/examples/rain}" && { pwd -W 2>/dev/null || pwd; })   # from where you are, so it may be anywhere
# So may the key.
if [ -n "${BONE_KEY:-}" ]; then
  if [ ! -f "$BONE_KEY" ]; then echo "BONE_KEY: there is no file $BONE_KEY" >&2; exit 1; fi
  export BONE_KEY="$(cd "$(dirname "$BONE_KEY")" && { pwd -W 2>/dev/null || pwd; })/$(basename "$BONE_KEY")"
fi
cd "$top"
. tools/here.sh   # tools, platform, java, and python3
# For the times that `bone build` shows at its end, see tools/weight.py.
step() { if [ -n "${BONE_STEPS:-}" ]; then python3 tools/weight.py step "$1"; fi; }
step "getting ready"
short=$(basename "$app")
name="$(echo "${short:0:1}" | tr a-z A-Z)${short:1}"
out=build/android
bundle=${BONE_BUNDLE:-}
if [ -n "$bundle" ]; then python3 tools/bundle.py ready; fi
# tools/live.py has done this already, and says so.
if [ -z "${BONE_READY:-}" ]; then python3 tools/names.py "$app"; fi
# What the app's add-ons need, before anything takes long. See tools/addons.py.
python3 tools/addons.py check android "$app/Info.plist"
if [ -z "${BONE_READY:-}" ]; then blood pkg lock; fi
rm -rf "$out/$name"
abis=${BONE_ABIS:-arm64-v8a}
# Blood finds the NDK's clang by itself, unless BLOOD_CC names another one. On Windows that is usual: programs for the PC need it, and it knows nothing of Android.
blood_droid() { blood "$@"; }
if [ -n "$end" ] && [ -n "${BLOOD_CC:-}" ]; then
  ndk_clang=$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe
  if [ ! -f "$ndk_clang" ]; then echo "The NDK in $ANDROID_NDK_HOME has no clang for Windows. \`bone doctor\` says more." >&2; exit 1; fi
  blood_droid() { BLOOD_CC=$ndk_clang blood "$@"; }
fi
for abi in ${abis//,/ }; do
  case "$abi" in
    arm64-v8a) target=android-arm64 ;;
    x86_64) target=android-x64
      # There is no target `none`, so Blood says which there are.
      if [[ "$(blood build droid --emit cdylib --target none 2>&1 || true)" != *android-x64* ]]; then
        echo "BONE_ABIS asks for x86_64, but this Blood has no target android-x64. Leave it out: emulators with Google's images translate arm64." >&2; exit 1
      fi ;;
    *) echo "BONE_ABIS knows arm64-v8a and x86_64, not $abi" >&2; exit 1 ;;
  esac
  mkdir -p "$out/$name/lib/$abi"
  step "Blood, for $abi"
  # Built for size, like the iPhone app.
  blood_droid build droid ${BONE_BUILD:---release --opt=${BONE_OPT:-z} --lto=full} --emit cdylib --target $target -o "$out/$name/lib/$abi/libapp.so"
done
step "Java classes, libraries and resources"
# The few Java classes that Android wants to find in an app. Blood writes them too.
# That program runs here, so it needs a clang for this machine: the one of the NDK will do. Not on Windows, where it needs the one with the tools of Visual Studio.
if [ -z "$end" ] && ! command -v clang >/dev/null; then export BLOOD_CC=${BLOOD_CC:-$(ls "$ANDROID_NDK_HOME"/toolchains/llvm/prebuilt/*/bin/clang{,.exe} 2>/dev/null | head -1)}; fi
wants=" $(python3 tools/features.py classes "$app/Info.plist") "
libs=$(python3 tools/features.py libs "$app/Info.plist")
# `v.touches` needs a class too, and that is a question of the code: see tools/names.py.
if grep -q 'HAS_TOUCHES: bool = true' bone/parts.blood; then wants="${wants}box "; fi
# Which add-ons bring Java, Kotlin or libraries. The app's own class BoneAddon in its folder android is called "own". Only then is there a Java compiler.
code=$(python3 tools/addons.py code android "$app")
alarm=; notes=
if [[ "$wants" == *" alarm "* ]]; then alarm=alarm; fi
if [[ "$wants" == *" notes "* ]]; then notes=notes; fi
# So are sound files, which want more buttons on the lock screen.
if grep -q 'HAS_PLAYER: bool = true' bone/parts.blood; then wants="${wants}player "; fi
# Notifications with days, buttons and pictures: `cmds.notice` and its like.
if [ -n "$notes" ] && grep -q 'HAS_NOTES_MORE: bool = true' bone/parts.blood; then wants="${wants}notes_more "; fi
# Sharing a file is seen in the code: tools/names.py has written it down.
if grep -q 'HAS_FINDS: bool = true' bone/parts.blood; then wants="${wants}link "; fi
if grep -q 'HAS_BLUR: bool = true' bone/parts.blood; then wants="${wants}glass "; fi
if grep -q 'HAS_READER: bool = true' bone/parts.blood; then wants="${wants}reader "; fi
if grep -q 'HAS_SHARE: bool = true' bone/parts.blood; then wants="${wants}share "; fi
if grep -q 'HAS_PAPER: bool = true' bone/parts.blood; then wants="${wants}paper "; fi
# Callbacks of the add-ons that are classes of Android.
if [ -s build/addons/tellers.txt ]; then wants="${wants}@build/addons/tellers.txt "; fi
# Receivers of the add-ons that work without the app.   (kits2)
if [ -s build/addons/closed.txt ]; then wants="${wants}$(cat build/addons/closed.txt) "; fi
blood run tools/classes.blood -- "$out/$name/classes.dex" $wants
# The id and the name are in the app's Info.plist, for both phones.
plist() { python3 -c 'import plistlib,sys; p=plistlib.load(open(sys.argv[1],"rb")); print(p.get(sys.argv[2]) or p["CFBundleName"])' "$app/Info.plist" "$1"; }
# Android only takes an update whose number is higher. 1.2.3 becomes 1002003, a whole number stays as it is.
number=$(python3 - "$app/Info.plist" <<'E'
import plistlib, re, sys
said = str(plistlib.load(open(sys.argv[1], "rb")).get("CFBundleVersion", "1"))
if not re.fullmatch(r"\d+(\.\d{1,3}){0,2}", said):
    sys.exit(f"CFBundleVersion in Info.plist is {said}. Android wants a whole number, or up to three with dots, such as 1.2.3.")
parts = [int(x) for x in said.split(".")]
number = parts[0] if len(parts) == 1 else parts[0] * 1000000 + parts[1] * 1000 + (parts[2] if len(parts) == 3 else 0)
if not 1 <= number <= 2100000000:
    sys.exit(f"CFBundleVersion in Info.plist is {said}, which is too small or too large for Android.")
print(number)
E
)
version=$(python3 -c 'import plistlib,re,sys; print(re.sub(r"[^0-9A-Za-z.+-]", "", str(plistlib.load(open(sys.argv[1],"rb")).get("CFBundleShortVersionString", "0.1"))))' "$app/Info.plist")
python3 tools/features.py begin "$app/Info.plist" "$out/$name/AndroidManifest.xml" "$number" "$version"
without() { sed -i.old "/<!-- $1/,/<!-- end of $1/d" "$out/$name/AndroidManifest.xml"; rm "$out/$name/AndroidManifest.xml.old"; }
[ -n "$notes" ] || without notes
[[ "$wants" == *" share "* ]] || without share
grep -q 'HAS_FOLD: bool = true' bone/parts.blood || without fold
[ -n "$alarm$notes" ] || without either
if [ -n "$alarm" ]; then
  mkdir -p "$out/$name.res/raw"; blood run tools/ring.blood -- "$out/$name.res/raw/ring.wav"
else
  without alarm
fi
python3 tools/features.py android "$app/Info.plist" "$out/$name/AndroidManifest.xml" "$out/$name.res"
python3 tools/addons.py manifest "$out/$name/AndroidManifest.xml"
# Updates from this computer, for trying them: Android wants to know of an address without https.
# Bone Player asks this computer too, and nobody but a developer has it.
if [ -n "${BONE_UPDATE_LOCAL:-}" ] || grep -q 'HAS_PLAY: bool = true' bone/parts.blood; then
  sed -i.old 's/<application /<application android:usesCleartextTraffic="true" /' "$out/$name/AndroidManifest.xml"; rm "$out/$name/AndroidManifest.xml.old"
fi
# Pictures and fonts of the app, if it has any. Fonts belong in assets/fonts.
extra=(); if [ -d "$app/assets" ]; then extra=(-A "$app/assets"); fi
# The icon, from icon.png or its layers, and the start screen that Info.plist asks for: see tools/icons.py.
python3 tools/icons.py android "$app" "$out/$name.res" "$out/$name/AndroidManifest.xml"
# The languages of the app, when it has a folder `words`: a list for the phone's settings, and the app's name in each of them.
if [ -d "$app/words" ]; then python3 tools/words.py android "$app" "$out/$name.res" "$out/$name/AndroidManifest.xml"; fi
python3 tools/addon_more.py res "$out/$name.res" "$(plist CFBundleIdentifier)"   # kits2: the resources of the add-ons
if [ -d "$out/$name.res" ]; then
  "$tools/aapt2" compile --dir "$out/$name.res" -o "$out/$name.res.zip"; rm -r "$out/$name.res"
  if [ -n "$libs$code" ]; then extra+=(-R "$out/$name.res.zip"); else extra+=("$out/$name.res.zip"); fi
fi
# Of two resources with one name the last counts, so those of the app come after those of the libraries. aapt2 tells which classes the manifest names, and the number of each resource.
if [ -n "$libs$code" ]; then
  bash tools/libs.sh open "$libs" "$out/$name.libs" "$out/$name/AndroidManifest.xml" "$app"
  if [ -n "$code" ]; then python3 tools/addons.py compile android "$out/$name.libs" "$platform/android.jar" "$tools" "$app"; fi
  below=(); for flat in "$out/$name.libs/flat"/*.zip; do if [ -f "$flat" ]; then below+=(-R "$flat"); fi; done
  extra=(${below[@]+"${below[@]}"} ${extra[@]+"${extra[@]}"} --auto-add-overlay --output-text-symbols "$out/$name.libs/R.txt" --proguard "$out/$name.libs/manifest.pro")
fi
# A bundle wants the resources in another form. Google's own tool makes the usual one of it.
if [ -n "$bundle" ]; then extra+=(--proto-format); fi
"$tools/aapt2" link ${extra[@]+"${extra[@]}"} -I "$platform/android.jar" --manifest "$out/$name/AndroidManifest.xml" -o "$out/$name.raw"
if [ -n "$libs$code" ]; then bash tools/libs.sh dex "$out/$name.libs" "$out/$name"; fi
if [ -n "$libs$code" ]; then rm -r "$out/$name.libs"; fi
step "packing and signing"
if [ -n "$bundle" ]; then
  python3 tools/bundle.py make "$out/$name.raw" "$out/$name" "$out/$name.aab"
  rm "$out/$name.raw"
  python3 -I tools/pages.py "$out/$name.aab" || { rm "$out/$name.aab"; exit 1; }
  ls -l "$out/$name.aab"
  exit 0
fi
python3 tools/bundle.py add "$out/$name" "$out/$name.raw"
"$tools/zipalign" -f -P 16 4 "$out/$name.raw" "$out/$name.apk"
# Without a key of yours it is signed with one for trying, which no store takes.
key=${BONE_KEY:-$out/debug.keystore}
keytool=keytool; if [ -n "${JAVA_HOME:-}" ]; then keytool="$JAVA_HOME/bin/keytool"; fi
[ -f "$key" ] || "$keytool" -genkeypair -keystore "$key" -storepass android -keypass android -alias bone -dname CN=debug -keyalg RSA -validity 10000 2>/dev/null
# The password goes by its name, or everybody could read it in the list of running programs.
export BONE_KEY_PASS=${BONE_KEY_PASS:-android}
# This is what the SDK's own script `apksigner` calls. On Windows that is a .bat, which reads some signs in a path as its own.
"$java" -jar "$tools/lib/apksigner.jar" sign --ks "$key" --ks-pass env:BONE_KEY_PASS ${BONE_KEY_ALIAS:+--ks-key-alias "$BONE_KEY_ALIAS"} "$out/$name.apk"
rm "$out/$name.raw"
# Newer phones have memory pages of 16 KB. An app whose libraries do not fit them is no good, so the build ends here.
python3 -I tools/pages.py "$out/$name.apk" || { rm "$out/$name.apk"; exit 1; }
ls -l "$out/$name.apk" "$out/$name"/lib/*/libapp.so
