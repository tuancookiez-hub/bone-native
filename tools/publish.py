"""bone publish: is the app ready for the stores? And then a test there.

    bone publish [APP]             looks at everything and sends nothing. Ends with 1 when something would stop a store
    bone publish ios [APP]         the same, then builds, shows what goes out, asks, and sends it to TestFlight. Needs a Mac
    bone publish android [APP]     the same for the internal test of Google Play
    bone publish pictures [APP]    pictures for both stores, from the browser preview. See: bone publish pictures --help

    --quick                only the first one: without compiling, which takes the most time
    --json                 only the first one: one line for a script
    --yes                  does not ask, for scripts
    --google-may-review    for an app where Google looks at every change by itself, see docs/guide/publishing.md

Only tests are reached from here. Nothing is ever sent to review or released: that click is yours, in App Store Connect and in the Play Console.

For the iPhone:    TEAM, ASC_KEY_ID and ASC_ISSUER_ID, and the key ~/.appstoreconnect/private_keys/AuthKey_ID.p8, as for tools/testflight.sh
For Google Play:   BONE_KEY and BONE_KEY_PASS, as for `bone build android --bundle`, and BONE_PLAY_KEY, the .json file of a service account

What was sent last is remembered in the file bone.sent of the app. It has no secrets, so keep it in the app's git."""
import datetime, hashlib, ipaddress, json, os, pathlib, plistlib, re, struct, subprocess, sys

import doctor
import weight
from addons import Wrong, sure
from live import files
from numbers_twice import without_comments

ROOT = doctor.ROOT
SENT = "bone.sent"
# What stops a store, what deserves a look, what is missing only on this computer, and what is good.
STOP, LOOK, LATER, GOOD = "stop", "look", "later", "good"
SIGN = {STOP: "STOP ", LOOK: "look ", LATER: "later", GOOD: "ok   "}
STORES = ("ios", "android")
# Both stores show at most so many letters: https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/
# and https://support.google.com/googleplay/android-developer/answer/9859152
NAME = 30
# Above this Apple asks people who are not in a WLAN first, and Google wants the rest of an app apart from its first part.
LARGE = 200_000_000


def finding(level, about, what, do="", on=STORES):
    return {"level": level, "about": about, "what": what, "do": do, "on": list(on)}


# ---------------------------------------------------------------- the checks. Each gives a list of findings


def icon(app, info):
    out = []

    def one(name, on, must):
        file = app / name
        if not file.is_file():
            if must:
                out.append(finding(STOP, "icon", f"There is no {name}", "Put one beside app.blood: PNG, 1024 by 1024, without round corners. See docs/guide/icon-and-start.md", on))
            return
        data = file.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 33:
            out.append(finding(STOP, "icon", f"{name} is no PNG, whatever its name says", "Save it as PNG", on))
            return
        wide, high, _, color, _, _, laced = struct.unpack(">IIBBBBB", data[16:29])
        if (wide, high) != (1024, 1024):
            out.append(finding(STOP, "icon", f"{name} is {wide} by {high}", "Both stores begin with 1024 by 1024", on))
        if laced:
            out.append(finding(STOP, "icon", f"{name} is interlaced, which the build cannot read", "Save it without that", on))
        elif name == "icon.png" and (color in (4, 6) or b"tRNS" in data[:data.find(b"IDAT")]):
            import png
            if any(min(row[3::4]) < 255 for row in png.read(file).rows):
                out.append(finding(STOP, "icon", f"{name} is clear in some places, such as round corners", "Apple refuses that. Fill the square to its corners: the phones cut the shape themselves", on))
            else:
                out.append(finding(LOOK, "icon", f"{name} says that it can be clear, although it is not", "Apple may refuse the icon for it. Save it without an alpha channel", ("ios",)))
    one("icon.png", STORES, True)
    for name in ("icon-dark.png", "icon-tinted.png"):
        one(name, ("ios",), False)
    for name in ("icon-front.png", "icon-back.png", "icon-mono.png"):
        one(name, ("android",), False)
    return out or [finding(GOOD, "icon", "1024 by 1024")]


def name(app, info):
    said = str(info.get("CFBundleDisplayName") or info.get("CFBundleName") or "").strip()
    if not said:
        return [finding(STOP, "name", "The app has no name", "CFBundleName in Info.plist")]
    if len(said) > NAME:
        return [finding(STOP, "name", f"{said} has {len(said)} letters, and both stores take {NAME}", "Take a shorter CFBundleName")]
    if len(said) > 12:
        return [finding(LOOK, "name", f"{said} has {len(said)} letters", "Below the icon there is room for about 12. A shorter one can stand in CFBundleDisplayName")]
    return [finding(GOOD, "name", said)]


def identity(app, info):
    said = str(info.get("CFBundleIdentifier") or "")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(\.[A-Za-z][A-Za-z0-9]*)+", said):
        return [finding(STOP, "id", f"{said or 'Nothing'} is no id that both stores take", "CFBundleIdentifier in Info.plist, of letters and digits with dots between, such as com.yourname.shopping")]
    if said.lower().startswith("com.example.") or ".example." in said:
        return [finding(STOP, "id", f"{said} is only an example, and Google Play refuses it", "Take a name of your own for CFBundleIdentifier. It cannot change after the first upload")]
    return [finding(GOOD, "id", said)]


def android_number(info):
    """The number of the build for Android, as tools/android.sh makes it, or None."""
    said = str(info.get("CFBundleVersion", "1"))
    if not re.fullmatch(r"\d+(\.\d{1,3}){0,2}", said):
        return None
    parts = [int(x) for x in said.split(".")]
    n = parts[0] if len(parts) == 1 else parts[0] * 1000000 + parts[1] * 1000 + (parts[2] if len(parts) == 3 else 0)
    return n if 1 <= n <= 2100000000 else None


def sent(app):
    try:
        table = json.loads((app / SENT).read_text("utf-8"))
        return table if isinstance(table, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(app, store, version, number):
    table = {**sent(app), store: {"version": version, "number": number, "when": datetime.date.today().isoformat()}}
    (app / SENT).write_bytes((json.dumps(table, indent=1) + "\n").encode())


def version(app, info):
    out, last = [], sent(app)
    said = str(info.get("CFBundleShortVersionString") or "")
    if not re.fullmatch(r"\d+(\.\d+){0,2}", said):
        out.append(finding(STOP, "version", f"{said or 'Nothing'} is no version", "CFBundleShortVersionString in Info.plist: up to three numbers with dots, such as 1.2"))
    else:
        def steps(text):
            return [int(n) for n in (text.split(".") + ["0", "0"])[:3]]
        before = str(last.get("ios", {}).get("version", ""))
        if re.fullmatch(r"\d+(\.\d+){0,2}", before) and steps(said) < steps(before):
            out.append(finding(STOP, "version", f"{said} is lower than {before}, which was sent last", "Raise CFBundleShortVersionString", ("ios",)))
        else:
            out.append(finding(GOOD, "version", said))
    number = android_number(info)
    if number is None:
        out.append(finding(STOP, "build number", f"{info.get('CFBundleVersion')} is none that Android takes", "CFBundleVersion in Info.plist: a whole number, or up to three with dots, such as 1.2.3", ("android",)))
    else:
        before = last.get("android", {}).get("number", 0)
        if isinstance(before, int) and number <= before:
            out.append(finding(STOP, "build number", f"{number} is not higher than {before}, which was sent last", "Raise CFBundleVersion in Info.plist", ("android",)))
        else:
            out.append(finding(GOOD, "build number", f"{number} for Android" + (f", after {before}" if before else "") + ". For the iPhone it is the time of the build"))
    return out


def reasons(app, info):
    """The sentences with which the iPhone asks. Which are missing says tools/fits.py, and here is whether they say something."""
    out = []
    for key, text in info.items():
        if not re.fullmatch(r"NS\w+UsageDescription", key):
            continue
        text = str(text).strip()
        if len(text) < 12 or re.search(r"\b(TODO|FIXME|lorem|test|xxx)\b", text, re.I):
            out.append(finding(LOOK, "questions", f"{key} says: {text or 'nothing'}", "Apple refuses an app that does not tell people what it does with it. Say it in one sentence, with an example", ("ios",)))
    import words
    b = words.Book(app)
    asks = [k for k in info if re.fullmatch(r"NS\w+UsageDescription", k)]
    lacks = {}
    for tag in b.tags[1:] if not b.wrong else ():
        lacks.setdefault(tuple(k for k in asks if k not in b.phone[tag]), []).append(f"words/{tag}.txt")
    for keys, where in lacks.items():
        if keys:
            more = f" and {len(keys) - 3} more" if len(keys) > 3 else ""
            out.append(finding(LOOK, "questions", f"Not translated: {', '.join(keys[:3])}{more}. In {', '.join(where)}", "The iPhone asks in the main language there", ("ios",)))
    return out


def privacy(app, info, net):
    import privacy as own
    try:
        facts, _ = own.said(app)
    except own.Wrong as error:
        return [finding(STOP, "privacy file", str(error), "See docs/guide/building.md, Apple's privacy file", ("ios",))]
    out = []
    if net and not facts.data:
        out.append(finding(LOOK, "privacy file", "The app speaks with the internet and says that it takes no data from people",
                           "Right when nothing about a person goes out. Else name it in BoneCollects in Info.plist, and say the same in the questions of both stores"))
    out.append(finding(GOOD, "privacy file", f"is written by the build. Data that the app takes: {', '.join(sorted(facts.data)) or 'none'}. Reasons for calls are read from the finished iPhone app, on a Mac", on=("ios",)))
    return out


def languages(app, info):
    import words
    b = words.Book(app)
    out = [finding(STOP, "languages", text, "Correct it in the folder words") for text in b.wrong]
    out += [finding(LOOK, "languages", text) for text in b.notes]
    if not b.tags:
        return [finding(GOOD, "languages", "one, without a folder words")]
    return out or [finding(GOOD, "languages", ", ".join(b.tags))]


def near(host):
    """Whether an address is one of this computer or of the network at home."""
    if host == "localhost" or host.endswith((".local", ".lan", ".localhost", ".test")):
        return True
    try:
        it = ipaddress.ip_address(host.strip("[]"))
        return it.is_private or it.is_loopback or it.is_link_local
    except ValueError:
        return False


def leftovers(app, info):
    out = []
    for key in ("BONE_UPDATE_LOCAL", "BONE_DEVELOPS", "BONE_LIVE_MODULE", "BONE_INSIDE"):
        if os.environ.get(key):
            out.append(finding(STOP, "leftovers", f"{key} is set here, which makes a build for developing", f"unset {key}"))
    if info.get("BonePlayer"):
        out.append(finding(LOOK, "leftovers", "BonePlayer is on, so the app runs apps of others", "Take it out of Info.plist, unless this is a player"))
    talks = net = False
    for file in files(app):
        where = file.relative_to(app).as_posix()
        if file.suffix in (".p8", ".p12", ".jks", ".keystore", ".mobileprovision") or file.suffix == ".json" and b'"private_key"' in file.read_bytes():
            out.append(finding(STOP, "leftovers", f"{where} is a key, and lies in the app's folder", "Move it out of there. When it was in git, make a new one"))
        if file.suffix not in (".blood", ".plist", ".txt", ".json") or file.name.endswith("_tests.blood") or where.startswith("addons/"):
            continue
        text = file.read_text("utf-8", errors="replace")
        if file.suffix == ".blood":
            text = without_comments(text)
            net = net or bool(re.search(r"\.fetch\(|\"http\"|\.socket", text))
            talks = talks or bool(re.search(r"\.log\(", text))
        for scheme, host in re.findall(r"\b(https?|wss?)://(\[[0-9a-fA-F:]+\]|[\w.-]+)", text):
            net = net or file.suffix == ".blood"
            if near(host):
                out.append(finding(STOP, "leftovers", f"{where} asks {scheme}://{host}, which is an address of your own network", "Nobody else has it. Put the real one there"))
            elif scheme in ("http", "ws") and file.suffix == ".blood":
                out.append(finding(LOOK, "leftovers", f"{where} asks {scheme}://{host} without encryption", f"Both phones refuse that by themselves. Take {scheme}s"))
    if talks:
        out.append(finding(LOOK, "leftovers", "The app writes into the phone's log with `log`", "Fine, as long as nothing about a person is in it"))
    return list({json.dumps(f): f for f in out}.values()) or [finding(GOOD, "leftovers", "none found")], net


def size(app, info):
    own = sum(f.stat().st_size for f in (app / "assets").rglob("*") if f.is_file()) if (app / "assets").is_dir() else 0
    out = []
    if own > LARGE:
        out.append(finding(LOOK, "size", f"The folder assets has {weight.size(own)}", "Above 200 MB Google wants parts of it apart, which Bone Native cannot do. Load large things from the internet"))
    for made in (made_file(app, info, "android"), ROOT / f"build/phone/{info.get('CFBundleExecutable')}.app"):
        if made.exists():
            whole = weight.parts(made)[0]
            out.append(finding(LOOK if whole > LARGE else GOOD, "size", f"{made.name} was {weight.size(whole)} when it was built last"))
    return out or [finding(GOOD, "size", f"{weight.size(own)} of pictures, sounds and fonts. The whole is known after a build")]


def made_file(app, info, store):
    return ROOT / f"build/android/{app.name[:1].upper()}{app.name[1:]}.aab"


def signing(store):
    """What is missing on this computer to sign and send."""
    env, out = os.environ, []
    if store == "ios":
        lack = [k for k in ("TEAM", "ASC_KEY_ID", "ASC_ISSUER_ID") if not env.get(k)]
        if lack:
            out.append(("Not set here: " + ", ".join(lack), "TEAM is in your account at developer.apple.com, the other two are in App Store Connect under Users and Access, Integrations"))
        elif not (key := pathlib.Path.home() / f".appstoreconnect/private_keys/AuthKey_{env['ASC_KEY_ID']}.p8").is_file():
            out.append((f"There is no {key}", "Apple gives it out once, when you make the key"))
        if not doctor.MAC:
            out.append(("This computer is no Mac", "Only a Mac can build and send for the iPhone. The GitHub setup of a new app has one: docs/guide/without-a-mac.md"))
    else:
        for key, do in (("BONE_KEY", "The file of your own key: docs/guide/building.md, Google Play"), ("BONE_PLAY_KEY", "The .json file of a service account: docs/guide/publishing.md")):
            if not env.get(key):
                out.append((f"{key} is not set here", do))
            elif not pathlib.Path(env[key]).is_file():
                out.append((f"{key} names {env[key]}, which is not there", do))
        if env.get("BONE_KEY") and not env.get("BONE_KEY_PASS"):
            out.append(("BONE_KEY_PASS is not set here", "The password of your key"))
        if env.get("BONE_PLAY_KEY") and pathlib.Path(env["BONE_PLAY_KEY"]).is_file():
            import to_google
            try:
                to_google.numbers(to_google.account(env["BONE_PLAY_KEY"])["private_key"])
            except Wrong as error:
                out.append((str(error), "BONE_PLAY_KEY"))
    title = "signing, " + ("iPhone" if store == "ios" else "Android")
    return [finding(LATER, title, what, do, (store,)) for what, do in out] or [finding(GOOD, title, "all files and settings are here", on=(store,))]


def phones(app):
    """What tools/fits.py says, in short."""
    import fits
    said = json.loads(fits.said(app))
    if "wrong" in said:
        return [finding(STOP, "code", said["wrong"], "bone check says it in full")]
    out = [finding(STOP, "code", f"Not so: {what}. {text.strip().splitlines()[0] if text.strip() else ''}", "bone check says it in full") for what, good, text in said["built"] if not good]
    names, same = {p["id"]: p for p in fits.phones()}, {}
    for id_, list_ in said["phones"].items():
        for one in list_:
            same.setdefault((one["level"], one["what"], one["why"], names[id_]["kind"]), []).append(names[id_]["name"])
    for (level, what, why, kind), on in same.items():
        out.append(finding(STOP if level == "fix" else LOOK, "phones", f"{what}: {why}" + ("" if level == "fix" else f" ({len(on)} of the models)"), "" if level != "fix" else "Add it to Info.plist", ("ios" if kind == "iphone" else "android",)))
    return out or [finding(GOOD, "code", "compiles for both phones, and every model has what the app uses")]


def look(app, quick=False):
    info = plistlib.loads((app / "Info.plist").read_bytes())
    # The phones first: that also puts the add-ons where the privacy file looks for them.
    last = [finding(LATER, "code", "was not compiled, because of --quick", "bone publish")] if quick else phones(app)
    left, net = leftovers(app, info)
    return [*icon(app, info), *name(app, info), *identity(app, info), *version(app, info), *reasons(app, info), *privacy(app, info, net), *languages(app, info), *left,
            *size(app, info), *last, *signing("ios"), *signing("android")]


def stops(found, store):
    return [f for f in found if f["level"] == STOP and store in f["on"]]


def show(found):
    wide = max(len(f["about"]) for f in found)
    for level in (STOP, LOOK, LATER, GOOD):
        for f in found:
            if f["level"] == level:
                only = {("ios",): " (iPhone)", ("android",): " (Android)"}.get(tuple(f["on"]), "") if level != GOOD and "signing" not in f["about"] else ""
                lines = f["what"].splitlines()
                print(f"{SIGN[level]}  {f['about']:<{wide}}  {lines[0]}{only}")
                for line in [*lines[1:12], *([f["do"]] if f["do"] else [])]:
                    print(" " * (wide + 9) + line)


# ---------------------------------------------------------------- sending, to a test only


def what_goes(app, info, more):
    print("\nThis goes out:")
    for title, text in (("app", f"{info.get('CFBundleDisplayName') or info['CFBundleName']}, {info['CFBundleIdentifier']}"), ("version", info["CFBundleShortVersionString"]), *more):
        print(f"  {title:<9}{text}")


def ios(app, info, yes, kept):
    import bone
    bone.need(doctor.iphone()[1] + doctor.code()[1], "An iPhone app")
    what_goes(app, info, (("build", "a number from the time, such as 202701311200, higher each time"), ("signed", f"for the team {os.environ['TEAM']}, by Xcode with your key {os.environ['ASC_KEY_ID']}"),
                          ("to", "TestFlight in App Store Connect, for your own testers. Not to review, and not into the App Store")))
    if not sure("Build and send it?", yes):
        print("Nothing was sent.")
        return 0

    def work():
        with subprocess.Popen(["bash", "tools/testflight.sh", app.as_posix()], cwd=ROOT, env=doctor.settings(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace") as run:
            number = None
            for line in run.stdout:
                print(line, end="", flush=True)
                number = (re.search(r"sent to TestFlight: build (\d+)", line) or [None, number])[1]
        return run.returncode, number
    code, number = kept(work)
    if code or not number:
        raise Wrong("It was not sent. What Apple or Xcode said is above, and in full in build/store/upload.log.")
    remember(app, "ios", info["CFBundleShortVersionString"], int(number))
    print("Apple works on it for some minutes, then it is under TestFlight in App Store Connect. Sending it to review is your own click there, and so is the release.")
    return 0


def android(app, info, yes, may_review, google=None):
    import to_google
    google = google or to_google.Google
    number, id_, version_ = android_number(info), info["CFBundleIdentifier"], info["CFBundleShortVersionString"]
    table = to_google.account(os.environ["BONE_PLAY_KEY"])
    # Before the long part: does Google know the app and the account, and is the number free? What is opened for that is dropped again.
    with google(table, id_) as play:
        known, _ = play.known()
    if known and number <= max(known):
        raise Wrong(f"Google Play has a build {max(known)} already, and this one is {number}. Raise CFBundleVersion in Info.plist.")
    bundle = made_file(app, info, "android")
    bundle.unlink(missing_ok=True)
    if subprocess.run([sys.executable, str(ROOT / "tools/bone.py"), "build", "android", "--bundle", str(app)]).returncode or not bundle.is_file():
        raise Wrong("The bundle was not built, so nothing was sent.")
    what_goes(app, info, (("build", number), ("file", f"{bundle}, {weight.size(bundle.stat().st_size)}, sha256 {hashlib.sha256(bundle.read_bytes()).hexdigest()[:16]}"),
                          ("as", table["client_email"]), ("to", "the internal test of Google Play, for the testers you have named there. Not to the people in the store")))
    if not sure("Send it?", yes):
        print("Nothing was sent.")
        return 0
    with google(table, id_) as play:
        done = play.send(bundle, f"{version_} ({number})", number, may_review)
    remember(app, "android", version_, number)
    if done == "draft":
        print("It is there as a draft, because this app was never released: Google takes nothing else then. Press the last button in the Play Console, under Testing, Internal testing.")
    else:
        print("Sent to the internal test. A release for everybody is your own click in the Play Console.")
        if not may_review:
            print("When it does not show there, look under Publishing overview: Google may want you to send the change on by hand.")
    return 0


def main(words, take_app, kept):
    if words[:1] == ["pictures"]:
        import pictures
        return pictures.main(words[1:], take_app)
    if "--help" in words or "-h" in words:
        print(__doc__)
        return 0
    flags = {f: f in words for f in ("--quick", "--json", "--yes", "--google-may-review")}
    words = [w for w in words if w not in flags]
    store = words.pop(0) if words and words[0] in STORES else ""
    app = take_app(words)
    if words:
        raise Wrong(f"bone publish does not know {' '.join(words)}. See: bone publish --help")
    if store == "ios" and not doctor.MAC:
        raise Wrong("Only a Mac can build and send for the iPhone, because Apple's tools run on nothing else. The GitHub setup of a new app has one: docs/guide/without-a-mac.md\n`bone publish` without `ios` checks everything here.")
    if not flags["--quick"] or store:
        import bone
        bone.need(doctor.code()[1], "This check")
        if not flags["--json"]:
            print("Looking at the app and compiling it for both phones. This takes a minute or more.", flush=True)
    found = look(app, flags["--quick"] and not store)
    ready = {s: not stops(found, s) for s in STORES}
    if flags["--json"] and not store:
        print(json.dumps({"findings": found, "ready": ready}))
        return 0 if all(ready.values()) else 1
    if store:
        found = [f for f in found if store in f["on"]]
    print()
    show(found)
    print()
    if not store:
        bad = [f for f in found if f["level"] == STOP]
        looks = sum(f["level"] == LOOK for f in found)
        print((f"Not ready: {len(bad)} thing{'s' if len(bad) > 1 else ''} would stop it. " if bad else "Nothing here would stop it. ") + (f"{looks} deserve{'s' if looks == 1 else ''} a look. " if looks else "") + "Nothing was sent.")
        print("Not checked, because only you can do it: both stores want the address of a page about privacy, a description, an age rating and pictures (bone publish pictures).")
        return 1 if bad else 0
    lacks = stops(found, store) + [f for f in found if f["level"] == LATER]
    if lacks:
        raise Wrong("Not sent: " + "; ".join(f["what"].splitlines()[0] for f in lacks))
    info = plistlib.loads((app / "Info.plist").read_bytes())
    return ios(app, info, flags["--yes"], kept) if store == "ios" else android(app, info, flags["--yes"], flags["--google-may-review"])
