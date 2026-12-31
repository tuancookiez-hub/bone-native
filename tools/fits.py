"""Can this app work on that phone? For `bone check`, and for the page of `bone dev --browser`.

    bone check [APP]                 every phone of tools/live/phones.js
    bone check [APP] --phone ID      only that one, for example iphone-13. More of them: --phone again

Two things are looked at here: whether the code compiles for the processors of the phones, and whether each phone has what the app uses. The third, running the
app and pressing everything, is the button Check in `bone dev --browser`. None of them is a phone: what only the system itself does shows on a simulator."""
import json, os, pathlib, plistlib, re, subprocess, sys, tempfile

import doctor
import explain

ROOT = doctor.ROOT
LEAST = {"iphone": 17.4, "android": 9}
NEWEST = {"iphone": 27, "android": 17}
# The system with which a phone was sold, so nobody has an older one on it. Those that are not here may have any that the framework takes.
SOLD = {"iphone-18": 27, "iphone-17e": 18, "iphone-17": 26, "iphone-air": 26, "iphone-16": 18, "pixel-10": 16, "pixel-8": 14, "galaxy-s25": 15}
API = {28: 9, 29: 10, 30: 11, 31: 12, 32: 12, 33: 13, 34: 14, 35: 15, 36: 16, 37: 17}
# What the app uses: a part of bone/parts.blood, a key of Info.plist or a kit. Then what it is called, from which system on each phone has it, and what
# happens before that. The numbers are those that the framework's own code asks for.
WANTS = [
    ("key", "BoneAlarm", "Alarms that ring", {"iphone": 26}, "no alarm is set, and the app is told so"),
    ("part", "SHADE", "Shaders (v.shade)", {"android": 13}, "nothing is drawn there"),
    ("part", "BLUR", "Blur behind a view", {"android": 12}, "a plain color stands there"),
    ("kit", "health", "Health data", {"android": 14}, "the kit says that it is not there"),
    ("kit", "speech", "Understanding speech", {"android": 12}, "listening may fail, reading aloud works"),
]
# What not every phone has built in.
LACKS = [("kit", "nfc", "Reading tags (NFC)", lambda p: p["id"] == "ipad", "an iPad has no reader"),
         ("kit", "nfc", "Reading tags (NFC)", lambda p: p["id"].startswith("android-"), "many simple Android phones and tablets have no reader")]
# iOS ends an app that asks for one of these without a reason for the person.
REASONS = {"BoneCamera": "NSCameraUsageDescription", "BoneLocation": "NSLocationWhenInUseUsageDescription", "BoneFace": "NSFaceIDUsageDescription", "BoneSave": "NSPhotoLibraryAddUsageDescription",
           "BonePhotos": "NSPhotoLibraryUsageDescription", "BoneTrack": "NSUserTrackingUsageDescription", "BoneMic": "NSMicrophoneUsageDescription"}


def phones():
    """The phones of the preview, from its own table."""
    text = (ROOT / "tools/live/phones.js").read_text("utf-8")
    out = []
    for id_, name in re.findall(r'\["([\w-]+)", "([^"]+)", \d', text):
        kind = "iphone" if id_.startswith("ip") else "android"
        # The longest name that fits: the 17e stands here for the 16e too.
        begin = max((b for b in SOLD if id_.startswith(b)), key=len, default="")
        oldest = SOLD.get(begin, LEAST[kind])
        out.append({"id": id_, "name": name, "kind": kind, "oldest": oldest, "newest": NEWEST[kind]})
    return out


def systems():
    """The oldest system of each phone, as the app sees it in `v.env.system`: iOS 26 is 26, and Android 9 is 28."""
    return {p["id"]: int(p["oldest"]) if p["kind"] == "iphone" else min(api for api, v in API.items() if v == p["oldest"]) for p in phones()}


def said(app):
    """What `bone check --json` says, for the page. A program of its own, because it writes into the framework's folder for a while."""
    done = subprocess.run([sys.executable, str(ROOT / "tools/bone.py"), "check", str(app), "--json"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = done.stdout.strip().splitlines()
    return lines[-1] if lines and lines[-1].startswith("{") else json.dumps({"wrong": (done.stderr or done.stdout).strip()[-600:] or "The check of the code did not run"})


def needs(app, parts):
    """What each phone lacks for this app. `parts` is the text of bone/parts.blood after tools/names.py. {phone: [{level, what, why}]}; `no` never works, `some`
    works from some system on, `fix` is a fault in the app itself."""
    import addons
    info = plistlib.loads((app / "Info.plist").read_bytes())
    kits = {a.name: a for a in addons.installed(app)}
    has = {"part": lambda n: f"HAS_{n}: bool = true" in parts, "key": lambda n: bool(info.get(n)), "kit": lambda n: n in kits}
    wants = [(what, least, then) for kind, name, what, least, then in WANTS if has[kind](name)]
    for name, kit in kits.items():
        least = {}
        if kit.iphone and float(kit.iphone.get("min") or 0) > LEAST["iphone"]:
            least["iphone"] = float(kit.iphone["min"])
        if kit.android and int(kit.android.get("min") or 0) > 28:
            least["android"] = API.get(int(kit.android["min"]), 99)
        if least:
            wants.append((f"The add-on {name}", least, "the add-on cannot be used"))
    out = {}
    for p in phones():
        said, system = [], "iOS" if p["kind"] == "iphone" else "Android"
        for what, least, then in wants:
            v = least.get(p["kind"], 0)
            if v > p["newest"]:
                said.append({"level": "no", "what": what, "why": f"needs {system} {v:g}, which this phone does not get: {then}"})
            elif v > p["oldest"]:
                said.append({"level": "some", "what": what, "why": f"needs {system} {v:g}. Before that, {then}"})
        said += [{"level": "no", "what": what, "why": why} for kind, name, what, on, why in LACKS if has[kind](name) and on(p)]
        if p["kind"] == "iphone":
            said += [{"level": "fix", "what": key, "why": f"Info.plist lacks {reason}, and iOS ends the app when it asks for this"} for key, reason in REASONS.items() if info.get(key) and not info.get(reason)]
            said += [{"level": "fix", "what": f"The add-on {name}", "why": f"Info.plist lacks {key}"} for name, key, _ in addons.missing_keys(list(kits.values()), info)]
        out[p["id"]] = said
    return out


def compiles(blood):
    """Whether the code is right, and whether it becomes machine code for both phones. No Xcode and no Android SDK is needed for that: only the last step, which
    puts the pieces together with the files of Apple and Google, needs them, and `bone build` does it."""
    out = []

    def ran(*words, **more):
        done = subprocess.run([*blood, *words], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", **more)
        return done.returncode, (done.stdout + done.stderr).strip()
    code, text = ran("check", "--all-errors")
    out.append(("The code is right", not code, text))
    if code:
        return out
    with tempfile.TemporaryDirectory() as folder:
        # Blood asks for the folder of Apple's files before it begins, and looks into it only at the end.
        env = {**os.environ, "BLOOD_IOS_SDK": os.environ.get("BLOOD_IOS_SDK") or folder}
        for name, door, kind, target in (("an iPhone", "entry", "staticlib", "ios-arm64"), ("an Android phone", "droid", "cdylib", "android-arm64")):
            code, text = ran("build", door, "--release", "--emit", kind, "--target", target, "-o", str(pathlib.Path(folder) / door), env=env)
            out.append((f"It becomes machine code for {name}", not code or text.startswith("error: native link failed for"), text))
    return out


def main(words, take_app, kept):
    only = []
    while "--phone" in words[:-1]:
        at = words.index("--phone")
        only.append(words[at + 1])
        del words[at:at + 2]
    raw = "--json" in words
    if raw:
        words.remove("--json")
    app = take_app(words)
    known = {p["id"]: p for p in phones()}
    if words or set(only) - set(known):
        sys.exit(f"bone check does not know {' '.join(words) or ', '.join(sorted(set(only) - set(known)))}. The phones: {', '.join(known)}")

    def work():
        done = subprocess.run([sys.executable, "tools/names.py", str(app)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if done.returncode:
            return [("The app's settings", False, (done.stderr or done.stdout).strip())], {}
        subprocess.run([*doctor.blood(), "pkg", "lock"], cwd=ROOT, capture_output=True)
        return compiles(doctor.blood()), needs(app, (ROOT / "bone/parts.blood").read_text("utf-8"))
    built, lacks = kept(work)
    if raw:
        built = [(what, good, text if good else text + explain.below(text)) for what, good, text in built]
        print(json.dumps({"built": built, "phones": lacks}))
        return 0
    bad = False
    for what, good, text in built:
        print(f"{'ok   ' if good else 'WRONG'}  {what}")
        if not good:
            bad = True
            print("\n".join("       " + line for line in text.splitlines()[:40]))
            print(explain.below(text))
    if not bad:
        same = {}
        for id_, said in lacks.items():
            if not only or id_ in only:
                same.setdefault(tuple((s["level"], s["what"], s["why"]) for s in said), []).append(known[id_]["name"])
        for said, names in same.items():
            print("\n" + ", ".join(names))
            for level, what, why in said:
                bad = bad or level == "fix"
                print(f"  {dict(no='cannot', some='not on all', fix='FAULT')[level]:<11}{what}: {why}")
            if not said:
                print("  has all that this app uses")
        print("\nNot run yet. `bone dev --browser` runs the app on each of them: press Check there.")
    return 1 if bad else 0
