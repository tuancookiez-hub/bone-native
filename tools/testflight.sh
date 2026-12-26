#!/bin/bash
# On a Mac: signs an app and sends it to TestFlight. There is no Xcode project.
#   TEAM=.. ASC_KEY_ID=.. ASC_ISSUER_ID=.. tools/testflight.sh examples/rain
# The key is a file ~/.appstoreconnect/private_keys/AuthKey_ID.p8 from App Store Connect, with the role Admin. The app needs an entry there first.
#   tools/testflight.sh examples/rain         without TEAM: only makes build/store/NAME.xcarchive, to look at
set -eu
app=$(cd "${1:-$(dirname "$0")/../examples/rain}" && pwd)   # from where you are, so it may be anywhere
cd "$(dirname "$0")/.."
name=$(plutil -extract CFBundleExecutable raw "$app/Info.plist")
id=$(plutil -extract CFBundleIdentifier raw "$app/Info.plist")
bash tools/iphone.sh phone "$app"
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
  set_plist CFBundleDevelopmentRegion string en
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
if [ -s build/store/rights.plist ]; then codesign -s - -f --entitlements build/store/rights.plist "$inside"; fi
cat > "$pack/Info.plist" <<E
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>ApplicationProperties</key><dict>
<key>ApplicationPath</key><string>Applications/$name.app</string>
<key>Architectures</key><array><string>arm64</string></array>
<key>CFBundleIdentifier</key><string>$id</string>
<key>CFBundleShortVersionString</key><string>$(plutil -extract CFBundleShortVersionString raw "$app/Info.plist")</string>
<key>CFBundleVersion</key><string>$number</string>
<key>SigningIdentity</key><string></string>
</dict>
<key>ArchiveVersion</key><integer>2</integer>
<key>CreationDate</key><date>$(date -u +%Y-%m-%dT%H:%M:%SZ)</date>
<key>Name</key><string>$name</string>
<key>SchemeName</key><string>$name</string>
</dict></plist>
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
