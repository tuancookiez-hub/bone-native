#!/bin/bash
# On a Mac: signs an app and sends it to TestFlight. There is no Xcode project.
#   TEAM=.. ASC_KEY_ID=.. ASC_ISSUER_ID=.. tools/testflight.sh examples/rain
# The key is a file ~/.appstoreconnect/private_keys/AuthKey_ID.p8 from App Store Connect, with the role Admin. The app needs an entry there first.
#   tools/testflight.sh examples/rain         without TEAM: only makes build/store/NAME.xcarchive, to look at
set -eu
app=$(cd "${1:-$(dirname "$0")/../examples/rain}" && pwd)   # from where you are, so it may be anywhere
cd "$(dirname "$0")/.."
# As for a bundle for Google Play: such an app asks this computer for updates, and nobody else has that.
if [ -n "${BONE_UPDATE_LOCAL:-}" ]; then echo "BONE_UPDATE_LOCAL is for trying an app on this computer. Leave it out for TestFlight." >&2; exit 1; fi
name=$(plutil -extract CFBundleExecutable raw "$app/Info.plist")
id=$(plutil -extract CFBundleIdentifier raw "$app/Info.plist")
bash tools/iphone.sh phone "$app"
# Apple refuses an app that does not say why it asks for some things.
python3 tools/privacy.py sure "$app" "build/phone/$name.app"
pack=build/store/$name.xcarchive; rm -rf build/store; mkdir -p "$pack/Products/Applications"
cp -R "build/phone/$name.app" "$pack/Products/Applications/"
inside="$pack/Products/Applications/$name.app"
number=$(date -u +%Y%m%d%H%M)   # Apple wants a higher number each time
sdk=$(xcrun --sdk iphoneos --show-sdk-version); sdkb=$(xcrun --sdk iphoneos --show-sdk-build-version)
# What Xcode would add: with what the app was built. The same for the extensions in it.
for part in "$inside" "$inside"/PlugIns/*.appex; do
  [ -d "$part" ] || continue
  rm -rf "$part/_CodeSignature"
  codesign --remove-signature "$part/$(plutil -extract CFBundleExecutable raw "$part/Info.plist")" 2>/dev/null || true
  set_plist() { plutil -replace "$1" -"$2" "$3" "$part/Info.plist"; }
  set_plist CFBundleVersion string "$number"
  set_plist CFBundleShortVersionString string "$(plutil -extract CFBundleShortVersionString raw "$app/Info.plist")"
  set_plist CFBundleInfoDictionaryVersion string 6.0
  # The app may say another main language, see tools/words.py. $(DEVELOPMENT_LANGUAGE) is a word that only Xcode fills in.
  region=$(plutil -extract CFBundleDevelopmentRegion raw "$part/Info.plist" 2>/dev/null) || region=
  case "$region" in
    [a-zA-Z]*) ;;
    *) set_plist CFBundleDevelopmentRegion string en ;;
  esac
  set_plist CFBundleSupportedPlatforms json '["iPhoneOS"]'
  set_plist DTPlatformName string iphoneos
  set_plist DTPlatformVersion string "$sdk"
  set_plist DTPlatformBuild string "$sdkb"
  set_plist DTSDKName string "iphoneos$sdk"
  set_plist DTSDKBuild string "$sdkb"
  set_plist DTCompiler string com.apple.compilers.llvm.clang.1_0
  set_plist DTXcode string "$(xcodebuild -version | awk 'NR==1{split($2,v,"."); printf "%02d%d%d", v[1], v[2], v[3]}')"
  set_plist DTXcodeBuild string "$(xcodebuild -version | awk 'NR==2{print $3}')"
  set_plist BuildMachineOSBuild string "$(sw_vers -buildVersion)"
  plutil -convert binary1 "$part/Info.plist"
done
# Messages from a server and links of a web site need a right in the signature. The App ID at Apple must have it too.
python3 tools/features.py rights "$app/Info.plist" production > build/store/rights.plist
python3 tools/addon_more.py sign "$inside"   # kits2: the extensions of the add-ons, before the app around them
if [ -s build/store/rights.plist ]; then codesign -s - -f --entitlements build/store/rights.plist "$inside"; fi
# Python writes it, because a name may have an & in it.
python3 - "$pack/Info.plist" "$name" "$id" "$(plutil -extract CFBundleShortVersionString raw "$app/Info.plist")" "$number" <<'E'
import datetime, plistlib, sys
to, name, id_, version, number = sys.argv[1:]
about = {"ApplicationPath": f"Applications/{name}.app", "Architectures": ["arm64"], "CFBundleIdentifier": id_, "CFBundleShortVersionString": version, "CFBundleVersion": number, "SigningIdentity": ""}
now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None, microsecond=0)
with open(to, "wb") as file:
    plistlib.dump({"ApplicationProperties": about, "ArchiveVersion": 2, "CreationDate": now, "Name": name, "SchemeName": name}, file)
E
echo "packed $pack, build $number"
[ -n "${TEAM:-}" ] || exit 0
cat > build/store/export.plist <<E
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>method</key><string>app-store-connect</string>
<key>destination</key><string>upload</string>
<key>teamID</key><string>$TEAM</string>
<key>signingStyle</key><string>automatic</string>
<key>manageAppVersionAndBuildNumber</key><false/>
</dict></plist>
E
xcodebuild -exportArchive -archivePath "$pack" -exportOptionsPlist build/store/export.plist -exportPath build/store/export -allowProvisioningUpdates \
  -authenticationKeyID "$ASC_KEY_ID" -authenticationKeyIssuerID "$ASC_ISSUER_ID" -authenticationKeyPath ~/.appstoreconnect/private_keys/AuthKey_$ASC_KEY_ID.p8 \
  > build/store/upload.log 2>&1 || { grep -E "error|Error|FAILED" build/store/upload.log | cut -c1-500 | head -15; exit 1; }
echo "sent to TestFlight: build $number"
