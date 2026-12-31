"""Apple's privacy file, PrivacyInfo.xcprivacy. tools/iphone.sh calls this:

    python tools/privacy.py check APP            looks through what the app says, before anything takes long
    python tools/privacy.py write APP NAME.app   writes the file into the finished app and into each extension in it
    python tools/privacy.py answers APP          what to write into the forms of both stores about what the framework itself sends
    python tools/privacy.py sure APP NAME.app    stops when a reason is missing. For tools/testflight.sh, because Apple would refuse the app

A few calls need a reason in that file. Which of them an app has is read from the finished program itself: the linker has left out what nobody calls,
so an app without a part does not name it either. What people should know about data only the app can say, in its Info.plist:

    BoneCollects   a table: the kind of data, and for it `for` (a list of purposes), `linked` to the person or not, and `tracking` when it is used for that
    BoneTracks     the addresses that are used for tracking, as a list
    BoneReasons    codes of Apple for calls that the build cannot explain by itself, as a list

An app with BoneCrashURL sends reports of crashes, and this says so by itself.

An add-on brings its own in ios/PrivacyInfo.xcprivacy, and so can an app: a file PrivacyInfo.xcprivacy beside its Info.plist.

How it works: https://developer.apple.com/documentation/bundleresources/privacy-manifest-files
Where it lies: https://developer.apple.com/documentation/bundleresources/adding-a-privacy-manifest-to-your-app-or-third-party-sdk"""
import pathlib, plistlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME = "PrivacyInfo.xcprivacy"

# The calls, their kinds and all codes are Apple's list as it was on 28 December 2026:
# https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype
# For each kind: what gives it away in a program, the reason of Bone Native itself or None, and every code that Apple takes for it.
# Names with "=" must stand alone, because others contain them. In front of a function of C there is a "_".
KINDS = {
    # C617.1: "to access the timestamps, size, or other metadata of files inside the app container". The store of pictures from the internet
    # (bone/pic_phone.blood) keeps there until when a picture is good.
    "FileTimestamp": (["NSFileModificationDate", "NSFileCreationDate", "NSURLContentModificationDateKey", "NSURLCreationDateKey", "=fileModificationDate", "=modificationDate",
                       "=creationDate", "=_stat", "=_fstat", "=_lstat", "=_fstatat", "=_getattrlist", "=_fgetattrlist", "=_getattrlistat", "=_getattrlistbulk"],
                      "C617.1", ["DDA9.1", "C617.1", "3B52.1", "0A2A.1"]),
    # 35F9.1: "to measure the amount of time that has elapsed between events that occurred within the app or to perform calculations to enable timers".
    # CACurrentMediaTime, by which Bone Native moves things, is not on Apple's list.
    "SystemBootTime": (["=systemUptime", "=_mach_absolute_time"], "35F9.1", ["35F9.1", "8FFB.1", "3D61.1"]),
    # Apple knows a reason for showing it (85F4.1) and one for checking whether a file fits (E174.1). Only the app knows which is true.
    "DiskSpace": (["NSURLVolumeAvailableCapacity", "NSURLVolumeTotalCapacityKey", "NSFileSystemFreeSize", "NSFileSystemSize", "=_statfs", "=_statvfs", "=_fstatfs", "=_fstatvfs"],
                  None, ["85F4.1", "E174.1", "7D9E.1", "B728.1"]),
    "ActiveKeyboards": (["=activeInputModes"], None, ["3EC4.1", "54BD.1"]),
    # CA92.1: "to read and write information that is only accessible to the app itself". That is `cmds.save` and what is like it.
    "UserDefaults": (["NSUserDefaults"], "CA92.1", ["CA92.1", "1C8F.1", "C56D.1", "AC6B.1"]),
}
# 1C8F.1: the same for what the app shares with its own extensions. Then somebody asks for the settings of a group.
SHARED = ("=initWithSuiteName:", "1C8F.1")

# https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatype
DATA = """Name EmailAddress PhoneNumber PhysicalAddress OtherUserContactInfo Health Fitness PaymentInfo CreditInfo OtherFinancialInfo PreciseLocation CoarseLocation
SensitiveInfo Contacts EmailsOrTextMessages PhotosorVideos AudioData GameplayContent CustomerSupport OtherUserContent BrowsingHistory SearchHistory UserID DeviceID
PurchaseHistory ProductInteraction AdvertisingData OtherUsageData CrashData PerformanceData OtherDiagnosticData EnvironmentScanning Hands Head OtherDataTypes""".split()
# https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatypepurposes
PURPOSES = "ThirdPartyAdvertising DeveloperAdvertising Analytics ProductPersonalization AppFunctionality Other".split()

CALLS, REASONS, KIND = "NSPrivacyAccessedAPITypes", "NSPrivacyAccessedAPITypeReasons", "NSPrivacyAccessedAPIType"
TAKEN, TYPE = "NSPrivacyCollectedDataTypes", "NSPrivacyCollectedDataType"
API, FOR = "NSPrivacyAccessedAPICategory", "NSPrivacyCollectedDataTypePurpose"


class Wrong(Exception):
    """What is the matter, in words for a person."""


class Facts:
    """The content of one such file: which reasons there are for each kind of call, and which data is taken."""

    def __init__(self):
        self.calls, self.data, self.track, self.hosts = {}, {}, False, []

    def call(self, kind, codes):
        mine = self.calls.setdefault(kind, [])
        mine += [c for c in codes if c not in mine]

    def take(self, name, purposes, linked, tracking):
        old = self.data.get(name, ([], False, False))
        self.data[name] = sorted({*old[0], *purposes}), old[1] or linked, old[2] or tracking

    def follow(self, on, hosts):
        self.track = self.track or on
        self.hosts += [h for h in hosts if h not in self.hosts]

    def add(self, other):
        for kind, codes in other.calls.items():
            self.call(kind, codes)
        for name, (purposes, linked, tracking) in other.data.items():
            self.take(name, purposes, linked, tracking)
        self.follow(other.track, other.hosts)

    def plist(self):
        # https://developer.apple.com/documentation/bundleresources/app-privacy-configuration
        return {
            "NSPrivacyTracking": self.track,
            "NSPrivacyTrackingDomains": sorted(self.hosts),
            TAKEN: [{TYPE: TYPE + name, TYPE + "Linked": linked, TYPE + "Tracking": tracking, TYPE + "Purposes": [FOR + p for p in purposes]}
                    for name, (purposes, linked, tracking) in sorted(self.data.items())],
            CALLS: [{KIND: API + kind, REASONS: sorted(codes)} for kind, codes in sorted(self.calls.items()) if codes],
        }


def is_host(text):
    return isinstance(text, str) and re.fullmatch(r"([A-Za-z0-9-]+\.)+[A-Za-z0-9-]+", text)


def read(data, where):
    """A file that somebody wrote by hand. Apple refuses an app for one unknown word in it, so everything is looked at."""
    try:
        table = plistlib.loads(data)
        assert isinstance(table, dict)
    except Exception:
        raise Wrong(f"{where} cannot be read as a property list.")
    out = Facts()
    for key in table:
        if key not in ("NSPrivacyTracking", "NSPrivacyTrackingDomains", TAKEN, CALLS):
            raise Wrong(f"{where}: Apple does not know {key}.")
    lists = [table.get(k, []) for k in ("NSPrivacyTrackingDomains", TAKEN, CALLS)]
    if not all(isinstance(one, list) for one in lists) or not isinstance(table.get("NSPrivacyTracking", False), bool):
        raise Wrong(f"{where}: NSPrivacyTracking is true or false, and the other three are lists.")
    hosts, data_, calls = lists
    if not all(is_host(h) for h in hosts):
        raise Wrong(f"{where}: NSPrivacyTrackingDomains has names such as ads.example.com, without https://.")
    out.follow(table.get("NSPrivacyTracking", False), hosts)
    for one in data_:
        if not isinstance(one, dict) or set(one) != {TYPE, TYPE + "Linked", TYPE + "Tracking", TYPE + "Purposes"}:
            raise Wrong(f"{where}: each entry of {TAKEN} has {TYPE}, and the same with Linked, Tracking and Purposes.")
        name, purposes = str(one[TYPE]), one[TYPE + "Purposes"]
        short = name[len(TYPE):] if name.startswith(TYPE) else name
        if not isinstance(purposes, list):
            raise Wrong(f"{where}: {TYPE}Purposes is a list.")
        collected(out, short, {"for": [str(p)[len(FOR):] if str(p).startswith(FOR) else p for p in purposes], "linked": one[TYPE + "Linked"], "tracking": one[TYPE + "Tracking"]}, where)
    for one in calls:
        if not isinstance(one, dict) or set(one) != {KIND, REASONS} or not isinstance(one[REASONS], list) or not one[REASONS]:
            raise Wrong(f"{where}: each entry of {CALLS} has {KIND} and a list {REASONS}.")
        kind = str(one[KIND])
        kind = kind[len(API):] if kind.startswith(API) else kind
        if kind not in KINDS:
            raise Wrong(f"{where}: Apple does not know the kind {one[KIND]}.")
        for code in one[REASONS]:
            if code not in KINDS[kind][2]:
                raise Wrong(f"{where}: {code} is no reason for {kind}. There are {', '.join(KINDS[kind][2])}.")
        out.call(kind, one[REASONS])
    return out


def collected(out, name, about, where):
    if name not in DATA:
        raise Wrong(f"{where}: Apple has no kind of data called {name}. There are: {', '.join(DATA)}")
    if not isinstance(about, dict) or not set(about) <= {"for", "linked", "tracking"}:
        raise Wrong(f"{where}: {name} is a table with `for`, `linked` and `tracking`.")
    purposes = about.get("for")
    if not isinstance(purposes, list) or not purposes or any(p not in PURPOSES for p in purposes):
        raise Wrong(f"{where}: {name} needs `for`, a list of one or more of {', '.join(PURPOSES)}.")
    if not isinstance(about.get("linked"), bool) or not isinstance(about.get("tracking", False), bool):
        raise Wrong(f"{where}: {name} needs `linked`, true when you can tell whose data it is. `tracking` is true or false as well.")
    out.take(name, purposes, about["linked"], about.get("tracking", False))


def said(app):
    """What the app says about itself, and the codes for calls that the build cannot explain."""
    app = pathlib.Path(app)
    info = plistlib.loads((app / "Info.plist").read_bytes())
    out = Facts()
    table, hosts, codes = info.get("BoneCollects", {}), info.get("BoneTracks", []), info.get("BoneReasons", [])
    if not isinstance(table, dict) or not isinstance(hosts, list) or not isinstance(codes, list):
        raise Wrong("Info.plist: BoneCollects is a table, BoneTracks and BoneReasons are lists.")
    for name, about in table.items():
        collected(out, name, about, "Info.plist, BoneCollects")
    if not all(is_host(h) for h in hosts):
        raise Wrong("Info.plist: BoneTracks has names such as ads.example.com, without https://.")
    out.follow(bool(hosts), hosts)
    known = {code: kind for kind, (_, _, all_) in KINDS.items() for code in all_}
    for code in codes:
        if code not in known:
            raise Wrong(f"Info.plist: {code} in BoneReasons is none of Apple's reasons. There are: {', '.join(known)}")
    if info.get("BoneCrashURL"):
        # See bone/crash_send.blood. The app and its framework, the system, the model and the language say nothing about who it was.
        out.take("CrashData", ["AppFunctionality"], False, False)
    if (app / NAME).is_file():
        out.add(read((app / NAME).read_bytes(), str(app / NAME)))
    for file in sorted((ROOT / "build/addons").glob(f"*/ios/{NAME}")):
        out.add(read(file.read_bytes(), f"The add-on {file.parent.parent.name}, ios/{NAME}"))
    if out.track or any(tracking for _, _, tracking in out.data.values()):
        if not out.hosts:
            raise Wrong("Data is used for tracking, so Apple wants to know the addresses: name them in BoneTracks in Info.plist.")
        out.track = True
    return out, {kind: [c for c in codes if known[c] == kind] for kind in KINDS}


def finds(program, sign):
    if sign.startswith("="):
        # Names stand between zeros in a program. Selectors, too.
        return b"\0" + sign[1:].encode() + b"\0" in program
    return sign.encode() in program


def asked(folder):
    """The kinds of calls in the program of a bundle, and the program."""
    program = (folder / plistlib.loads((folder / "Info.plist").read_bytes())["CFBundleExecutable"]).read_bytes()
    return [kind for kind, (signs, _, _) in KINDS.items() if any(finds(program, sign) for sign in signs)], program


def look(folder, own, codes, whole):
    """The facts of one bundle. `whole` is the app itself, which also has what the app and its add-ons say."""
    kinds, program = asked(folder)
    out = Facts()
    if whole:
        out.add(own)
    for kind in kinds:
        ours = KINDS[kind][1]
        shared = [SHARED[1]] if kind == "UserDefaults" and finds(program, SHARED[0]) else []
        # An extension that only knows the settings of its group has no others.
        reasons = shared if shared and not whole else [*([ours] if ours else []), *shared]
        out.call(kind, [*reasons, *codes[kind]])
    return out


def bundles(at):
    at = pathlib.Path(at)
    return [(at, True)] + [(p, False) for p in sorted(at.glob("PlugIns/*.appex"))]


def explain(kind):
    return (f"This app asks for {kind}, and Apple wants to know why. Take the reason that is true and put its code into BoneReasons in Info.plist: {', '.join(KINDS[kind][2])}\n"
            "  What each means: https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype")


def answers(app):
    """What the forms of the stores want to hear about what the framework itself sends. What the app sends besides, only its developer knows."""
    info = plistlib.loads((pathlib.Path(app) / "Info.plist").read_bytes())
    if not info.get("BoneCrashURL"):
        return "Bone Native sends nothing away from a phone in this app. What your own code sends is for you to say."
    choice = "yes, the person can choose: the app asks first (BoneCrashAsk)" if info.get("BoneCrashAsk") else "no choice, unless your app has a switch with cmds.crashes_allow"
    return f"""This app sends reports of crashes to {info["BoneCrashURL"]} (BoneCrashURL). What your own code sends comes on top.

App Store Connect, App Privacy
  Do you collect data from this app?       Yes
  Kind of data                             Diagnostics: Crash Data
  Used for                                 App Functionality
  Linked to the identity of the person     No
  Used for tracking                        No
  The file PrivacyInfo.xcprivacy in the app says the same by itself.

Google Play, Data safety
  Does your app collect any of the data?   Yes
  Encrypted on its way                     Yes, the build takes only https
  Kind of data                             App info and performance: Crash logs. The model, the system and the language are in the same report: Diagnostics
  Collected or shared                      Collected. Shared only when you give the reports to somebody else
  Processed only for a moment              No, your receiver keeps them
  Required, or may the person choose       {choice}
  Why                                      App functionality

Your privacy policy names it too: what is in a report, where it goes, and how long you keep it.
This holds for the receiver of `bone crashes serve`, which writes no addresses of phones down. A web server in front of it may do so: switch that off there."""


def main(words):
    if len(words) == 2 and words[0] == "answers":
        print(answers(words[1]))
        return
    if len(words) < 2 or words[0] not in ("check", "write", "sure") or words[0] != "check" and len(words) != 3:
        sys.exit(__doc__)
    own, codes = said(words[1])
    if words[0] == "check":
        return
    lacks = []
    for folder, whole in bundles(words[2]):
        file = folder / NAME
        # An extension that somebody wrote may bring its own.
        if words[0] == "write" and (whole or not file.is_file()):
            file.write_bytes(plistlib.dumps(look(folder, own, codes, whole).plist()))
        there = read(file.read_bytes(), f"{folder.name}/{NAME}") if file.is_file() else Facts()
        lacks += [kind for kind in asked(folder)[0] if not there.calls.get(kind) and kind not in lacks]
    if lacks:
        text = "\n".join(explain(kind) for kind in lacks)
        if words[0] == "sure":
            raise Wrong(text)
        print(text, file=sys.stderr)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Wrong as error:
        sys.exit(str(error))
