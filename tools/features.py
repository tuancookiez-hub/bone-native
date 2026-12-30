"""What an app may use, from its Info.plist.

    python tools/features.py begin INFO.plist MANIFEST.xml CODE VERSION   writes the manifest from tools/AndroidManifest.xml, with the app's id and name
    python tools/features.py android INFO.plist MANIFEST.xml RES   takes out of the manifest what the app does not ask for, puts its links in, and
                                                              writes the keys of BonePins into the folder RES
    python tools/features.py iphone INFO.plist                 prints the frameworks to link
    python tools/features.py plist INFO.plist BUILT.plist      writes into the iPhone app's own Info.plist what Apple wants for some of our keys
    python tools/features.py classes INFO.plist                prints which Java classes tools/classes.blood should write
    python tools/features.py libs INFO.plist                   prints for what tools/libs.sh should fetch Google's libraries, or nothing
    python tools/features.py rights INFO.plist production     prints the entitlements with which the iPhone app must be signed, or nothing;
                                                              `development` is for apps that do not come from TestFlight or the App Store

An app asks with a key that is true: BoneCamera, BoneLocation, BoneFace, BoneMaps, BoneVideo, BoneWeb, BoneShop, BonePush, BoneApple, BoneBackground, BoneOnline, BoneAudio, BoneMic, BoneRefresh,
BoneMail, BoneReview, BoneSave, BonePhotos, BoneAddress, BoneScreenshots, BoneTrack, BoneSmallVideo, BoneNoBackup. BoneIconMenu and BoneReceive are lists, see bone/icon_menu.blood and bone/drop.blood. Links that open the
app are its CFBundleURLTypes, as on every iPhone app, and BoneDomain for one of its web site."""
import base64, os, pathlib, plistlib, re, sys
from xml.sax.saxutils import escape, quoteattr

import addon_more
import addons

SECTIONS = {"BoneCamera": "camera", "BoneLocation": "location", "BoneFace": "face", "BoneShop": "shop", "BonePush": "push", "BoneBackground": "later", "BoneOnline": "online", "BoneMic": "mic", "BoneRefresh": "refresh", "BoneSave": "save", "BonePhotos": "photos", "BoneScreenshots": "screenshots"}
FRAMES = {"BoneCamera": ["PhotosUI", "UniformTypeIdentifiers", "AVFoundation"], "BoneLocation": ["CoreLocation"], "BoneFace": ["LocalAuthentication"], "BoneMaps": ["MapKit", "CoreLocation"],
          "BoneVideo": ["AVKit", "AVFoundation", "CoreMedia"], "BoneWeb": ["WebKit"], "BoneShop": ["StoreKit"], "BonePush": ["UserNotifications"],
          "BoneApple": ["AuthenticationServices"], "BoneOnline": ["Network"], "BoneRefresh": ["BackgroundTasks"], "BoneMail": ["MessageUI"],
          "BoneReview": ["StoreKit"], "BoneSave": ["Photos"], "BonePhotos": ["Photos"], "BoneAddress": ["CoreLocation"],
          "BoneTrack": ["AppTrackingTransparency"]}

CLASSES = {"BoneAlarm": "alarm", "BoneNotify": "notes", "BoneFace": "face", "BoneCamera": "camera", "BoneWeb": "web", "BonePush": "push", "BoneBackground": "later", "BoneOnline": "online", "BoneRefresh": "later"}
LIBS = {"BoneShop": "shop", "BonePush": "push"}



def pins(info):
    """BonePins: the only keys that the app takes from some servers, as {server: (keys, are they of an authority, also for what is below it)}. Both phones do the
    checking themselves. Whatever is not clear stops the build: a wrong key locks everybody out, and one that is left out by mistake protects nobody."""
    out = {}
    said = info.get("BonePins", {})
    if not isinstance(said, dict):
        sys.exit("BonePins in Info.plist is a dictionary with a server on the left, such as api.example.com, and a dictionary on the right.")
    for server, one in said.items():
        if not re.fullmatch(r"(?!-)[a-z0-9-]+(\.[a-z0-9-]+)+", server) or re.fullmatch(r"[0-9.]+", server):
            sys.exit(f"BonePins in Info.plist: {server} is no name of a server. It has small letters, no https:// and no path.")
        if not isinstance(one, dict) or set(one) - {"Keys", "Authority", "Subdomains"} or not all(isinstance(one.get(k, False), bool) for k in ("Authority", "Subdomains")):
            sys.exit(f"BonePins in Info.plist: {server} takes Keys, and perhaps Authority and Subdomains, which are true or false.")
        keys = one.get("Keys", [])
        for key in keys if isinstance(keys, list) else [keys]:
            try:
                good = isinstance(key, str) and len(base64.b64decode(key, validate=True)) == 32
            except ValueError:
                good = False
            if not good:
                sys.exit(f"BonePins in Info.plist: {key} is no key of {server}. It is the SHA-256 of a public key in base64, with 44 letters. docs/guide/internet.md says how to make it.")
        if len(set(keys)) < 2:
            sys.exit(f"BonePins in Info.plist: {server} needs two different keys at least. The second one is the spare: without it, everybody is locked out on the day the first one is lost or changed.")
        out[server] = (list(dict.fromkeys(keys)), one.get("Authority", False), one.get("Subdomains", False))
    return out


def icon_menu(info):
    """BoneIconMenu: the entries that the menu on the icon always has."""
    out = info.get("BoneIconMenu", [])
    if not isinstance(out, list) or not all(isinstance(e, dict) and e.get("id") and e.get("title") and all(isinstance(x, str) for x in e.values()) for e in out):
        sys.exit("BoneIconMenu in Info.plist is a list of dictionaries, each with an id and a title, and perhaps detail and symbol.")
    if len({e["id"] for e in out}) < len(out):
        sys.exit("BoneIconMenu in Info.plist has two entries with the same id.")
    return out


def receives(info):
    """BoneReceive: what other apps may share with this one."""
    out = info.get("BoneReceive", [])
    if not isinstance(out, list) or set(out) - {"text", "link", "image", "file"}:
        sys.exit("BoneReceive in Info.plist is a list with some of: text, link, image, file.")
    return out


phone, info = sys.argv[1], plistlib.loads(pathlib.Path(sys.argv[2]).read_bytes())
if phone == "iphone":
    names = sorted({f for key, list_ in FRAMES.items() if info.get(key) for f in list_})
    print(" ".join(f"-framework {n}" for n in names))
    sys.exit()

if phone == "begin":
    id_, name = str(info.get("CFBundleIdentifier", "")), str(info.get("CFBundleDisplayName") or info["CFBundleName"])
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+", id_):
        sys.exit(f"CFBundleIdentifier in Info.plist is {id_}. Android wants parts of letters, digits and _ with dots between them, such as com.me.myapp.")
    # For Android a backslash begins a sign of its own, and @ or ? at the beginning the name of something else.
    name = name.replace("\\", "\\\\")
    said = {"id": id_, "name": escape("\\" + name if name[:1] in ("@", "?") else name, {'"': "&quot;", "\n": " "}), "code": sys.argv[4], "version": escape(sys.argv[5], {'"': "&quot;"})}
    text = (pathlib.Path(__file__).resolve().parent / "AndroidManifest.xml").read_text("utf-8")
    pathlib.Path(sys.argv[3]).write_bytes(re.sub(r"\{(id|name|code|version)\}", lambda found: said[found[1]], text).encode())
    sys.exit()

if phone == "plist":
    to = pathlib.Path(sys.argv[3])
    built = plistlib.loads(to.read_bytes())
    modes = built.get("UIBackgroundModes", [])
    more = [mode for key, mode in (("BoneAudio", "audio"), ("BoneSmallVideo", "audio"), ("BoneRefresh", "fetch")) if info.get(key) and mode not in modes]
    if more:
        # Two keys may ask for the same one.
        built["UIBackgroundModes"] = modes + list(dict.fromkeys(more))
    if info.get("BoneRefresh"):
        # See refresh_task_name in bone/refresh_phone.blood.
        tasks = built.setdefault("BGTaskSchedulerPermittedIdentifiers", [])
        if (name := info["CFBundleIdentifier"] + ".bone.refresh") not in tasks:
            tasks.append(name)
    entries, takes = icon_menu(info), receives(info)
    if entries:
        built["UIApplicationShortcutItems"] = [{"UIApplicationShortcutItemType": e["id"], "UIApplicationShortcutItemTitle": e["title"]}
                                               | ({"UIApplicationShortcutItemSubtitle": e["detail"]} if e.get("detail") else {})
                                               | ({"UIApplicationShortcutItemIconSymbolName": e["symbol"]} if e.get("symbol") else {}) for e in entries]
    kinds = [kind for word, kind in (("image", "public.image"), ("file", "public.data")) if word in takes]
    if kinds:
        # Then the app stands in the share sheet for such files, and gets a copy of them.
        built.setdefault("CFBundleDocumentTypes", []).append({"CFBundleTypeName": "Files", "CFBundleTypeRole": "Viewer", "LSHandlerRank": "Alternate", "LSItemContentTypes": kinds})
        built.setdefault("LSSupportsOpeningDocumentsInPlace", False)
    kept = pins(info)
    if kept:
        there = built.setdefault("NSAppTransportSecurity", {}).setdefault("NSPinnedDomains", {})
        for server, (keys, authority, below) in kept.items():
            there[server] = {"NSIncludesSubdomains": below, "NSPinnedCAIdentities" if authority else "NSPinnedLeafIdentities": [{"SPKI-SHA256-BASE64": k} for k in keys]}
    if more or kept or entries or kinds or info.get("BoneRefresh"):
        to.write_bytes(plistlib.dumps(built))
    sys.exit()

if phone == "rights":
    # An App ID at Apple must have the same rights switched on, or the signing fails.
    rights = {}
    if info.get("BonePush"):
        rights["aps-environment"] = "production" if sys.argv[3] == "production" else "development"
    if info.get("BoneApple"):
        rights["com.apple.developer.applesignin"] = ["Default"]
    if info.get("BoneDomain"):
        rights["com.apple.developer.associated-domains"] = [f"applinks:{info['BoneDomain']}"]
    # What the add-ons ask for, see tools/addons.py. Two may want the same list, such as the groups of apps.
    for addon in addons.brought():
        for key, value in (addon["iphone"] or {}).get("rights", {}).items():
            value = addon_more.with_id(value, info["CFBundleIdentifier"])  # kits2: "group.$(id)"
            old = rights.get(key)
            if old is not None and old != value and not (isinstance(old, list) and isinstance(value, list)):
                sys.exit(f"{addon['name']} wants the entitlement {key} as {value}, but this app has it as {old}.")
            rights[key] = old + [v for v in value if v not in old] if isinstance(old, list) else value
    if sys.argv[3] == "simulator":
        # Nobody signs for the simulator. Without a name of its own an app has no keychain there, and could keep no secret.
        rights["application-identifier"] = info["CFBundleIdentifier"]
        rights["keychain-access-groups"] = [info["CFBundleIdentifier"]]
    if rights:
        sys.stdout.write(plistlib.dumps(rights).decode())
    sys.exit()

if phone in ("classes", "libs"):
    print(" ".join(name for key, name in (CLASSES if phone == "classes" else LIBS).items() if info.get(key)))
    sys.exit()

path = pathlib.Path(sys.argv[3])
text = path.read_text("utf-8")
for key, name in [*SECTIONS.items(), ("BoneBackground" if info.get("BoneBackground") else "BoneRefresh", "worker")]:
    if not info.get(key):
        text = re.sub(rf"[ \t]*<!-- {name}:.*?<!-- end of {name} -->\n", "", text, flags=re.S)


def link(data, sure=""):
    return (f'      <intent-filter{sure}><action android:name="android.intent.action.VIEW"/><category android:name="android.intent.category.DEFAULT"/>'
            f'<category android:name="android.intent.category.BROWSABLE"/>{data}</intent-filter>\n')


links = "".join(link(f'<data android:scheme={quoteattr(str(s))}/>') for kind in info.get("CFBundleURLTypes", []) for s in kind.get("CFBundleURLSchemes", []))
if info.get("BoneDomain"):
    links += link(f'<data android:scheme="https" android:host={quoteattr(str(info["BoneDomain"]))}/>', ' android:autoVerify="true"')
kinds = sorted({{"text": "text/plain", "link": "text/plain", "image": "image/*", "file": "*/*"}[word] for word in receives(info)})
if kinds:
    links += "".join(f'      <intent-filter><action android:name="android.intent.action.{act}"/><category android:name="android.intent.category.DEFAULT"/>'
                     + "".join(f'<data android:mimeType="{k}"/>' for k in kinds) + "</intent-filter>\n" for act in ("SEND", "SEND_MULTIPLE"))
entries = icon_menu(info)
if entries:
    if len(sys.argv) < 5:
        sys.exit("BoneIconMenu needs a folder for its files.")
    # Android wants the words among the resources. A backslash before a quote keeps it one.
    said = "".join(f'  <string name="bone_icon_{i}">{escape(e["title"]).replace(chr(92), chr(92) * 2).replace(chr(39), chr(92) + chr(39)).replace(chr(34), chr(92) + chr(34))}</string>\n' for i, e in enumerate(entries))
    menu = "".join(f'  <shortcut android:shortcutId={quoteattr("fixed." + e["id"])} android:enabled="true" android:shortcutShortLabel="@string/bone_icon_{i}">\n'
                   f'    <intent android:action="bone.menu" android:targetPackage="{info["CFBundleIdentifier"]}" android:targetClass="bone.Main">'
                   f'<extra android:name="bone.menu" android:value={quoteattr(e["id"])}/></intent>\n  </shortcut>\n' for i, e in enumerate(entries))
    for name, body in (("values/bone_icon_menu.xml", f"<resources>\n{said}</resources>\n"),
                       ("xml/bone_icon.xml", f'<shortcuts xmlns:android="http://schemas.android.com/apk/res/android">\n{menu}</shortcuts>\n')):
        to = pathlib.Path(sys.argv[4]) / name
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(('<?xml version="1.0" encoding="utf-8"?>\n' + body).encode())
    links += '      <meta-data android:name="android.app.shortcuts" android:resource="@xml/bone_icon"/>\n'
text = text.replace("      <!-- links -->\n", links)
if info.get("BoneSmallVideo"):
    # The page may become a small window above other apps.
    text = text.replace('<activity android:name="bone.Main" ', '<activity android:name="bone.Main" android:supportsPictureInPicture="true" ', 1)
if info.get("BoneNoBackup"):
    # What the app keeps goes into no backup at Google. The iPhone's side is in bone/backup_phone.blood.
    text = text.replace("<application ", '<application android:allowBackup="false" ', 1)
kept = pins(info)
if kept:
    if len(sys.argv) < 5 or "networkSecurityConfig" in text:
        sys.exit("BonePins needs a folder for its file, and no other networkSecurityConfig in the manifest.")
    rules = ""
    for server, (keys, authority, below) in kept.items():
        rules += (f'  <domain-config cleartextTrafficPermitted="false">\n    <domain includeSubdomains="{str(below).lower()}">{server}</domain>\n    <pin-set>\n'
                  + "".join(f'      <pin digest="SHA-256">{k}</pin>\n' for k in keys) + "    </pin-set>\n  </domain-config>\n")
    # With this file Android looks no more at usesCleartextTraffic, which tools/android.sh sets for trying updates from this computer.
    if os.environ.get("BONE_UPDATE_LOCAL"):
        rules = '  <base-config cleartextTrafficPermitted="true"/>\n' + rules
    to = pathlib.Path(sys.argv[4]) / "xml/bone_net.xml"
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_bytes(('<?xml version="1.0" encoding="utf-8"?>\n<network-security-config>\n' + rules + "</network-security-config>\n").encode())
    text = text.replace("<application ", '<application android:networkSecurityConfig="@xml/bone_net" ', 1)
path.write_bytes(text.encode())
