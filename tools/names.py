"""Writes the names that Blood may call into the two package files, from the code itself, and chooses the app
that is built: python tools/names.py [examples/rain]

The app may be in a folder of its own, anywhere. Blood wants everything it builds inside one folder, so such an app is copied
to build/app first."""
import base64, os, pathlib, plistlib, re, shutil, subprocess, sys

import addons

root = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "tools/ota"))
from mark import mark
from doctor import VERSION
from style import write as write_style
from words import book
from icons import Start
from numbers_twice import clashes, without_comments
source = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "examples/rain"
if not (source / "package.blood").is_file():
    sys.exit(f"{source} has no package.blood")
# Its add-ons, each a package of its own in build/addons. They are looked through first: a changed one stops everything.
try:
    extras = addons.prepare(source)
except addons.Wrong as error:
    sys.exit(str(error))
kept_apart = addons.folder_of(source)
if source.is_relative_to(root) and not kept_apart:
    app = source.relative_to(root).as_posix()
else:
    app = "build/app"
    shutil.rmtree(root / app, ignore_errors=True)
    skip = shutil.ignore_patterns(".*", "build")
    # Blood takes every file below an app for a part of it, and the add-ons are none.
    shutil.copytree(source, root / app, ignore=lambda at, names: skip(at, names) | ({"addons"} if kept_apart and pathlib.Path(at) == source else set()))

    def from_here(found):
        other = (source / found[2]).resolve()
        if found[1] == "bone":
            other = root / "bone"
        # Only the path at the end: the package may have the same name.
        return found[0][:len(found[0]) - len(found[2])] + pathlib.PurePath(os.path.relpath(other, root / app)).as_posix() if other.is_relative_to(root) else found[0]

    # Wherever the app says bone is, from here it is two folders up. So is what else it names in this folder.
    package = root / app / "package.blood"
    text = re.sub(r'name: "(\w+)", source: \.Path \{ path: "([^"]*)', from_here, package.read_text("utf-8"))
    # So the app can call the functions of its add-ons, such as `contacts.pick(mut cmds)`.
    more = addons.deps([a for a in extras if not re.search(rf'name: "{a.name}", source', text)], pathlib.PurePath(os.path.relpath(root, root / app)).as_posix() + "/")
    text = re.sub(r"\bdeps:\s*\[", lambda found: found[0] + ("\n" + more if more else ""), text, count=1)
    package.write_bytes(text.encode())


def write(path, text):
    # Bytes, so that Windows does not change the ends of the lines. Only what is different, so that Blood need not look at the rest again.
    if not (root / path).is_file() or (root / path).read_bytes() != text.encode():
        (root / path).write_bytes(text.encode())


def names(folder):
    text = "\n".join(p.read_text("utf-8") for p in sorted((root / folder).glob("*.blood")) if p.name != "package.blood")
    found = re.findall(r'@objc\("([^"]+)"\)', text)
    found += re.findall(r'^\s*fn .*= "([^"]+)";', text, re.M)
    found += re.findall(r'@c_symbol\("([^"]+)"\)', text)
    found += re.findall(r'@c_fn\("([^"]+)"', text)
    found += re.findall(r'@export\("([^"]+)"\)', text)
    if "@indirect" in text:
        found.append("@indirect")
    return sorted(set(found))


def ffi(folder):
    lines = "".join(f'            "{n}"\n' for n in names(folder))
    return f"    ffi: Ffi {{\n        symbols: [\n{lines}        ]\n    }}\n"



def ota_words(info):
    """Where updates come from and whose they are. An app with `BoneUpdateURL` and `BoneUpdateKey` takes them, also without `v.updates`.
    An update can not change these, because they are in the compiled app.
    BONE_UPDATE_LOCAL=http://10.0.2.2:8377 (localhost for the simulator) builds an app that asks this computer instead, for trying it. Only such a one
    does without https. BONE_UPDATE_KEY may then name another public key."""
    url = key = name = ""
    base, local = 0, os.environ.get("BONE_UPDATE_LOCAL", "") if info is not None else ""
    if info is not None:
        url = local or info.get("BoneUpdateURL", "")
        key = "".join(((local and os.environ.get("BONE_UPDATE_KEY")) or info.get("BoneUpdateKey", "")).split())
        name, base = info.get("CFBundleIdentifier", ""), info.get("BoneUpdateNumber", 0)
        if local and not re.fullmatch(r"http://(localhost|127\.0\.0\.1|10\.0\.2\.2)(:\d+)?(/[\w./~-]*)?", local):
            sys.exit(f"BONE_UPDATE_LOCAL is for this computer, such as http://10.0.2.2:8377, and not {local}")
        if not local and not re.fullmatch(r"https://[\w.-]+(:\d+)?(/[\w./~%-]*)?", url):
            sys.exit("Updates need the folder of the updates in Info.plist, as BoneUpdateURL. It begins with https://")
        try:
            whole = base64.b64decode(key, validate=True)
        except ValueError:
            whole = b""
        if len(whole) != 91 or whole[:27].hex() != "3059301306072a8648ce3d020106082a8648ce3d03010703420004":
            sys.exit("Updates need your public key in Info.plist, as BoneUpdateKey. `bone update keys` makes one and says what to write.")
        if not re.fullmatch(r"[\w.-]+", name) or not isinstance(base, int) or not 0 <= base < 4_000_000_000:
            sys.exit("Updates need a CFBundleIdentifier in Info.plist, and BoneUpdateNumber is a whole number.")
        when = info.get("BoneUpdateWhen", "quiet")
        if when not in ("quiet", "now"):
            sys.exit("BoneUpdateWhen in Info.plist is quiet or now. Without it, quiet: the update waits until nobody looks and no sound plays.")
        auto = info.get("BoneUpdateAuto", False)
        if auto not in (True, False):
            sys.exit("BoneUpdateAuto in Info.plist is true or false. Without it, false: the app asks only with v.updates.")
        if auto and not url:
            sys.exit("BoneUpdateAuto needs BoneUpdateURL and BoneUpdateKey in Info.plist.")
    else:
        when, auto = "quiet", False
    return [f'pub const OTA_URL: str = "{url}"', f'pub const OTA_KEY: str = "{key}"', f'pub const OTA_APP: str = "{name}"',
            f"pub const OTA_BASE: u32 = {base}", f"pub const OTA_LOCAL: bool = {'true' if local else 'false'}",
            f'pub const OTA_WHEN: str = "{when}"', f"pub const OTA_AUTO_ON: bool = {'true' if auto else 'false'}"]


def crash_words(info):
    """Where the reports of crashes go, see bone/crash_send.blood: only with BoneCrashURL, and never from a build of `bone dev`. BONE_CRASH_LOCAL=http://10.0.2.2:8378
    (localhost for the simulator) builds an app that sends to this computer instead, for trying it. Only such a one does without https."""
    url, ask = info.get("BoneCrashURL", ""), info.get("BoneCrashAsk", False)
    if url and not (isinstance(url, str) and re.fullmatch(r"https://[\w.-]+(:\d+)?(/[\w./~%-]*)?", url)):
        sys.exit("BoneCrashURL in Info.plist is the address of your receiver for reports of crashes. It begins with https://")
    if ask not in (True, False) or ask and not url:
        sys.exit("BoneCrashAsk in Info.plist is true or false, and belongs to BoneCrashURL.")
    local = os.environ.get("BONE_CRASH_LOCAL", "") if url else ""
    if local and not re.fullmatch(r"http://(localhost|127\.0\.0\.1|10\.0\.2\.2)(:\d+)?(/[\w./~-]*)?", local):
        sys.exit(f"BONE_CRASH_LOCAL is for this computer, such as http://10.0.2.2:8378, and not {local}")
    return "" if os.environ.get("BONE_DEVELOPS") == "1" or info.get("BonePlayer") else local or url, ask


def crash_blood(info):
    url, ask = crash_words(info)
    name = info.get("CFBundleIdentifier", "") if url else ""
    if url and not re.fullmatch(r"[\w.-]+", name):
        sys.exit("Reports of crashes need a CFBundleIdentifier in Info.plist.")
    # In an app that sends none this is empty, so that not even a number is kept for it.
    book = ("@derive(Copy)", "pub struct CrashBook { box: u64 = 0 }", "pub fn CrashBook.post(mut b: CrashBook) -> u64 {", "    if b.box == 0 { b.box = std.hot.box_new<CrashPost>(CrashPost {}) }", "    b.box", "}") if url else \
        ("@derive(Copy)", "pub struct CrashBook {}", "pub fn CrashBook.post(mut b: CrashBook) -> u64 { 0 }")
    return [f'pub const CRASH_URL: str = "{url}"', flag("CRASH_ASK", url and ask), f'pub const CRASH_APP: str = "{name}"', f'pub const CRASH_BONE: str = "{VERSION if url else ""}"',
            "/// What waits to be sent, see crash_send.blood.", *book]


def own_on(sends):
    """What the front doors give to the app as its `on` when it sends reports of crashes: first the name of the message is noted, never what is in it."""
    arms = []
    if sends:
        from live import types
        msg = types(source).get("app.Msg")
        arms = [f'        .{name}{dict([("()", "(" + ", ".join("_" for _ in inside) + ")"), ("{}", " { .. }")]).get(shape, "")} => "{name}"' for name, shape, inside in msg.variants] if msg else []
    note = "    cmds.crash_note(match msg {\n" + "\n".join(arms) + "\n    })\n" if arms else ""
    return ("\n/// See bone/crash_send.blood.\n"
            f"fn own_on(mut s: app.State, move msg: app.Msg, mut cmds: bone.Cmds<app.Msg>) {{\n{note}    app.on(mut s, move msg, mut cmds)\n}}\n")


def own(kind, code, sends):
    """What the app may have besides `draw` and `on`, for the front doors: `work` runs beside the main thread, `away` runs without a page. An app without them has
    empty ones."""
    return (f"/// What the app has besides `draw` and `on`. Written by tools/names.py.\nnamespace {kind}\n\n"
            f"fn own_work(job: bone.Work) -> str {{ {'app.work(job)' if has_own('work', code) else chr(34) * 2} }}\n\n"
            "/// A fault of Blood in it gives 0, and then only this piece of work is lost: see bone/heavy.blood.\n"
            '@c_fn("bone_work_guarded")\n'
            "pub fn work_guarded(job: u64) -> u64 {\n    if !bone.HAS_WORK { return 0 }\n    bone.work_does(job) { w => own_work(w) }\n}\n\n"
            f"fn own_away(mut a: bone.Away) {{ {'app.away(mut a)' if has_own('away', code) else ''} }}\n\n"
            "/// The same for the code without a page: see bone/away.blood.\n"
            '@c_fn("bone_away_guarded")\n'
            "pub fn away_guarded(box: u64) -> u64 {\n    if !bone.HAS_AWAY { return 0 }\n    bone.away_does(box) { mut a => own_away(mut a) }\n}\n" + own_on(sends))


def has_own(name, code):
    kind = {"work": r"\w+: bone\.Work", "away": r"mut \w+: bone\.Away"}[name]
    return bool(re.search(rf"^pub fn {name}\({kind}\)", code, re.M))


# What Bone Player cannot lend to an app: shops, push, signing in and add-ons belong to the app itself, and work without the app to its Info.plist.
NOT_PLAYED = ("SHOP", "SIGN", "LATER", "REFRESH", "AUDIO", "ADDON", "OWN_JAVA", "DEVICE_TRACK", "CRASH", "CRASH_SEND")


def field(names):
    """A field of one of our types, however the app writes it: `Style { glow: 4.0 }`, `s.glow = 4.0`, or `Style { glow }` with a value of the same name."""
    return rf"\b(?:{names})\s*:(?!:)|\.(?:{names})\s*=(?!=)|\b[A-Z]\w*\s*\{{(?:[^{{}}]*[,\s])?(?:{names})\s*[,}}]"


def by_hand(info, out):
    """BoneParts: parts that the app uses and that cannot be seen in its code, such as those of an add-on. A development build names them, see bone/left_out.blood."""
    more = info.get("BoneParts", [])
    # What needs a permission or a function of the app has a key or a sign of its own.
    own = ("LATER", "MIC", "AUDIO", "WORK", "AWAY", "ONLINE", "OTA", "PLAY", "OWN_JAVA", "INSIDE", "NO_BACKUP", "RECORD", "REFRESH", "SHARED", "CRASH_SEND")
    known = [name for line in out for name in re.findall(r"^pub const HAS_(\w+):", line) if name not in own]
    if not isinstance(more, list) or set(more) - set(known):
        sys.exit(f"BoneParts in Info.plist is a list with some of: {', '.join(sorted(known))}.")
    return [re.sub(r"^(pub const HAS_(\w+): bool = )false$", lambda m: m[1] + ("true" if m[2] in more else "false"), line) for line in out]


def flag(name, yes):
    return f"pub const {name}: bool = {'true' if yes else 'false'}"


# The parts that are seen in the app's code, each with the sign of it. Behind every name of a call stands a bracket, see `parts`.
SIGNS = (
    # Asking the internet is a call of "http" or a picture's address. Looks of texts are fields of a style, and small sounds a single call.
    ("NET", r"\.fetch\(|\.image\(|\.picture(?:_icon|_ahead)?\(|\.pictures_ahead\(|\.updates\(|\"http\"|" + field("picture|picture_on")), ("LOOKS", field("color_to|outline|glow")), ("BLIP", r"\.blip\("), ("LOG", r"\.log\(|\"console\""), ("KEEP", r"\.keep_state\("),
    # Room around a view for fingers, views that let them through, the cross in a field, who fills it in, and texts to select.
    ("AREA", field("press_area")), ("TOUCHES", r"\.touches\(|\.tip\(|\.fly\(|" + field("open_behind|system")), ("CLEAR", r"\.header_search\(|" + field("clear_button")),
    ("FILL", field("purpose")), ("LIMIT", field("max_length")), ("SELECT", field("selectable")), ("TEST_NAME", r"\.test_name(?:_of)?\("),
    # Pictures with looks, and GIFs that move.
    ("PICTURE", r"\.picture(?:_icon)?\("), ("GIF", field("moving")),
    # Rare looks of a box, and other colors for a picture.
    ("PAINT", r"\.(?:gradient|mask|shadows|dashed|turned|mixed)\("), ("FILTER", r"\bbone\.Filter\b"),
    # Parts of a page that are drawn only when their value changes, see bone/kept.blood.
    ("KEPT", r"\.keep_drawn\("),
    # Two taps, and Android's ripple.
    ("TWICE", r"\.on_double_press\("), ("RIPPLE", r"\.ripple\("),
    # Links in a text.
    ("FINDS", r"\.linked\("),
    # The cursor, who has the keyboard, lines that shrink, and a limit for large text.
    ("TYPING", r"\.(?:on_marked|on_keyboard|mark|mark_all|fitting|most_letters)\("),
    # Blur behind a view.
    ("BLUR", r"\.blur_behind\(|\.glass\(|" + field("system")),
    # The phone's own bars, its glass and its colors, see bone/bars.blood.
    ("BARS", r"\.glass\(|\.yours\b|" + field("system")),
    # Views that come and go, and layouts that slide.
    ("ANIMATE", r"\.(?:animate(?:_bouncy|_for)?|comes|goes|fly)\("),
    # Views that an add-on makes, see bone/own_view.blood.
    ("OWN", r"\.own_view\("),
    # Where the phone folds, see bone/fold.blood. Two pages side by side keep clear of it.
    ("FOLD", r"\.(?:phone_fold\(|on_fold\(|at_fold\(|side_by_side\()"),
    # A screen inside another app, see bone/inside.blood. tools/inside.py says so too.
    ("INSIDE", r"\.(?:on_host|tell_host)\(" if os.environ.get("BONE_INSIDE") != "1" else ""),
    # What flies from page to page, see bone/fly.blood.
    ("FLY", r"\.fly\("),
    # More for a screen reader, and what the person has switched on.
    ("READER", r"\.(?:action|on_adjust|unheard|read_order|language)\(|\brole\(\s*\.(?:Tab|Slider|Search|Alert)\b|(?<=\.)(?:reader|bold_text|more_contrast|less_clear)\b|" + field("reader|bold_text|more_contrast|less_clear|clear_button")),
    # The phone's menus and choices from below, see bone/menu.blood.
    ("MENU", r"\.(?:menu|hold_menu|action_sheet|dropdown)\("),
    # Light or dark signs at the top, for which the iPhone asks the page.
    ("STATUS", r"\.status_bar\("),
    # What a page asks of the whole screen, and a search field in its header.
    ("HOLD", r"\.(?:hide_status_bar|lock_direction)\("), ("SEARCH", r"\.header_search\("), ("SPLIT", r"\.side_by_side\("),
    # The look of the whole app, see bone/theme.blood.
    ("THEME", r"\.theme\("),
    # What lists tell the app.
    ("HEARS", r"\.(?:on_scroll|on_rows|on_near_top|on_near_end|pages|pages_by)\("),
    # Views that the phone moves along with a page.
    ("PAGES", r"\.pages(?:_by)?\(|" + field("paging|snap|fast")), ("ZOOM", r"\.zoom\("),
    ("FOLLOW", r"\.(?:sections|sections_by|with_scroll|shrink_header)\(|" + field("system")),
    # A free canvas, and shaders.
    ("SKETCH", r"\.sketch(?:_with)?\("),
    # The menu on the icon, and things from other apps and for them.
    ("ICON", r"\.(?:icon_menu|on_icon_menu)\("), ("SHARED", r"\.on_shared\("), ("DROP", r"\.(?:on_drop|on_drop_over|drags)\("),
    # Areas, circles, pictures and joined pins of maps, and the part that is seen.
    ("MAPS", r"\b(?:MapArea|MapCircle)\b|\.join_pins\s*=(?!=)|\bjoin_pins\s*:|\.(?:map_fit|map_fit_spots|on_map_part)\(|\bMapPin\s*\{[^}]*\bpicture:"),
    # Subtitles, and the small window of a film.
    ("CUES", r"\.video_words\("), ("SMALL", r"\.video_small\("),
    # Real keys, the pencil and the mouse, and a right click for a menu.
    ("KEYS", r"\.(?:shortcut|key_moves)\("), ("POINTER", r"\.(?:on_pen|on_hover|on_wheel)\("), ("RIGHT", r"\.hold_menu\("),
    # Movements that the phone carries out alone.
    ("GLIDE", r"\.(?:glide|holds_finger|with_finger|with_keyboard)\("),
    ("SHADE", r"\.shade(?:_with)?\("),
    ("RTL", r"\.(?:rtl|is_rtl)\b|" + field("padding_start|padding_end|margin_start|margin_end")),
)


def parts():
    """Which of the larger parts the app uses: those of which it calls something, or that its Info.plist asks for. The others stay out."""
    keys = {"pick": ["BoneCamera"], "frame": ["BoneVideo", "BoneWeb", "BoneMaps"], "person": ["BoneLocation", "BoneFace", "BoneDomain", "CFBundleURLTypes"],
            "shop": ["BoneShop", "BonePush"], "sock": [], "files": [], "db": [], "netsend": [], "crash": [], "allow": [], "player": [], "record": [], "refresh": [], "cookies": [], "hash": [], "sign": ["BoneApple"],
            "money": [], "device_out": [], "notes_more": [], "photo": [], "device": [], "device_place": [], "device_screen": [], "device_track": []}
    info = plistlib.loads((source / "Info.plist").read_bytes()) if (source / "Info.plist").is_file() else {}
    # The app's own code, and that of packages beside it which it names.
    folders, code = [source], ""
    for folder in folders:
        for file in sorted(folder.rglob("*.blood")):
            if kept_apart and kept_apart in file.parents:
                continue
            text = file.read_text("utf-8")
            # What a comment names is not used.
            # `v.on_shared { it => .. }` is the same call as `v.on_shared({ it => .. })`, and all signs look for the bracket.
            code += re.sub(r"(\.[a-z]\w*)(\s*\{\s*(?:mut |move )*\w+(?:\s*,[^{}=]*)?\s*=>)", r"\1(\2", without_comments(text)) + "\n"
            if file.name == "package.blood":
                # The framework itself is none of them, also when this is a copy of it and the app names the one it was copied from.
                folders += [f for name, p in re.findall(r'(?:name: "(\w+)", source: )?\.Path \{ path: "([^"]+)"', text) if name != "bone" and (f := (file.parent / p).resolve()) != root / "bone" and f.is_dir() and f not in folders]
    # Reports of crashes that go to an address: that part keeps them, and asks the internet.
    sends = bool(crash_words(info)[0])
    out = ["/// Which of the larger parts this app uses. Written by tools/names.py.", "namespace bone", ""]
    for part, wants in keys.items():
        offers = (root / f"bone/{part}.blood").read_text("utf-8")
        calls = re.findall(r"^pub fn (?:View|Cmds)\.(\w+)", offers, re.M)
        others = re.findall(r"^pub (?:fn|struct|enum) (\w+)\b(?!\.)", offers, re.M)
        if part == "pick":
            # A day of the calendar is only a value, which `View.day_text` takes too.
            others = [name for name in others if name not in ("Day", "read_day")]
        used = part == "crash" and sends or any(info.get(k) for k in wants) or re.search(r"\.(?:" + "|".join(calls) + r")\b", code) or re.search(r"\bbone\.(?:" + "|".join(others) + r")\b", code)
        out.append(flag(f"HAS_{part.upper()}", used))
    # Work without the app is a question of Info.plist, because Android gets a service for it. It serves transfers.
    out.append(flag("HAS_LATER", info.get('BoneBackground') and 'pub const HAS_NETSEND: bool = true' in out))
    # The microphone. Without the reason iOS would end the app.
    if "pub const HAS_RECORD: bool = true" in out and not (info.get("BoneMic") and info.get("NSMicrophoneUsageDescription")):
        sys.exit("cmds.record_start needs <key>BoneMic</key><true/> in Info.plist, and a reason for the person in NSMicrophoneUsageDescription.")
    out.append(flag("HAS_MIC", info.get('BoneMic')))
    if "pub const HAS_REFRESH: bool = true" in out and not info.get("BoneRefresh"):
        sys.exit("cmds.refresh_every needs <key>BoneRefresh</key><true/> in Info.plist.")
    if re.search(r"\.on_shared\(", code) and not info.get("BoneReceive"):
        sys.exit("v.on_shared needs the key BoneReceive in Info.plist, a list with some of: text, link, image, file.")
    if re.search(r"\.video_small\(", code) and not info.get("BoneSmallVideo"):
        sys.exit("v.video_small needs <key>BoneSmallVideo</key><true/> in Info.plist.")
    # Sound files that go on without the app.
    out.append(flag("HAS_AUDIO", info.get('BoneAudio')))
    # Heavy work beside the main thread is a function of the app.
    if re.search(r"\.(?:on_work|work_stop)\(|\b(?:v|c|cmds)\.work\(", code) and not has_own("work", code):
        sys.exit("v.work and cmds.work need a function in the app: pub fn work(job: bone.Work) -> str { .. }")
    out.append(flag("HAS_WORK", has_own('work', code)))
    out.append(flag("HAS_AWAY", has_own('away', code)))
    for door in ("entry", "droid"):
        write(f"{door}/own.blood", own(door, code, sends))
    # Whether there is internet needs a framework of the iPhone and a permission of Android.
    if re.search(r"\.on_net\(|\.net_look\(", code) and not info.get("BoneOnline"):
        sys.exit("v.on_net needs <key>BoneOnline</key><true/> in Info.plist.")
    out.append(flag("HAS_ONLINE", info.get('BoneOnline')))
    # Signing in keeps its tokens as `keep_secret` does, hears links and asks a server.
    signs = "pub const HAS_SIGN: bool = true" in out
    if signs:
        out = [line.replace("HAS_PERSON: bool = false", "HAS_PERSON: bool = true") for line in out]
    # Bone Player runs other apps, so it has all parts that need no account and no key of Info.plist that it lacks. See bone/ota_play.blood.
    play = bool(info.get("BonePlayer"))
    # Updates without a store bring their own calls of the internet. Keys alone are enough for an app that asks with v.updates.
    # BoneUpdateAuto, off by default, lets Android ask by itself.
    ota = bool(re.search(r"\.updates\(", code) or info.get("BoneUpdateURL") or info.get("BoneUpdateKey") or info.get("BoneUpdateAuto"))
    words = book(source, folders)
    write("bone/wordbook.blood", words.blood())
    for name, sign in SIGNS:
        out.append(flag(f"HAS_{name}", re.search(sign, code) or (signs or sends) and name == "NET"))
    out.append(flag("HAS_CRASH_SEND", sends))
    # Pictures from an address. Those of the app itself, `asset:`, need none of it when the code says so in the same place.
    sign = r'\bimage\((?!\s*"[^"]*"\s*,\s*"asset:)|\bpicture(?:_on)?\s*:(?!\s*"asset:)|\.picture(?:_on)?\s*=(?!=)(?!\s*"asset:)|\.picture(?:_icon)?\((?!\s*"[^"]*"\s*,\s*"asset:)|\.pictures?_ahead\('
    out.append(flag("HAS_PIC", re.search(sign, code)))
    # A class of its own, and a line in the manifest, only for an app that shares a file.
    out.append(flag("HAS_SHARE", re.search(r"\.share_file\(|\bDragOut\s*\{[^}]*\bfile:", code)))
    # Printing a PDF needs a class of its own too.
    out.append(flag("HAS_PAPER", re.search(r"\.print_pdf\(", code)))
    # Add-ons. An app that asks for one it does not have hears so. Its own class `BoneAddon` in Java or Kotlin is another thing.
    out.append(flag("HAS_ADDON", extras or re.search(r"\.(?:ask|on)_addon\(|\"addon\"", code)))
    out.append(flag("HAS_OWN_JAVA", addons.own_java(source)))
    # Parts of the app's own in Swift or Java may have any names, see bone/calls.blood.
    out.append(flag("OWN_CALLS", addons.own_java(source) or (source / "ios/build.sh").is_file()))
    # A development build for a real iPhone has the interpreter too, because new code comes to it as a module. See tools/live.py.
    out.append(flag("HAS_OTA", ota or module or play))
    out.append(flag("HAS_PLAY", play))
    out.append(flag("HAS_NO_BACKUP", info.get('BoneNoBackup')))
    out = by_hand(info, out)
    if play:
        out = [line if any(f"HAS_{name}:" in line for name in NOT_PLAYED) else re.sub(r"^(pub const HAS_\w+: bool = )false$", r"\1true", line) for line in out]
    out += ota_words(info if ota else None)
    out += Start(source, info).blood()
    out += crash_blood(info)
    # What an update must have been made for. tools/ota_module.py makes the inside of an update, of a copy.
    has = [line for line in out if line.startswith("pub const HAS_")] + (["words"] if words.tags else [])
    out.append(f'pub const OTA_MARK: str = "{mark(root, source, has, info) if ota or play else ""}"')
    out.append(flag("OTA_INSIDE", inside))
    # `bone dev` asks for this. Such a build says what it misses.
    out.append(flag("DEVELOPS", os.environ.get('BONE_DEVELOPS') == '1'))
    write("bone/parts.blood", "\n".join(out) + "\n")
    return ota or module or play


# The inside of an update needs no interpreter. All other apps with updates have it as one more package behind their front doors, see ota/ota.blood.
inside = os.environ.get("BONE_OTA_INSIDE") == "1"
module = os.environ.get("BONE_LIVE_MODULE") == "1"
write_style()
wrong = clashes(root)
if wrong:
    sys.exit("\n".join(["Bone Native itself: a number is used twice, or is not clear. `python tools/numbers_twice.py free` says which are free.", *wrong]))
engine = parts() and not inside
if engine:
    subprocess.run([sys.executable, root / "tools/ota/fetch.py"], check=True)
# A development build has the door all the same, with nothing behind it: see tools/ota/none.
engine_at = "ota" if engine else "tools/ota/none" if os.environ.get("BONE_DEVELOPS") == "1" and not inside else ""
more = f'        Dep {{ name: "ota", source: .Path {{ path: "../{engine_at}" }}, allow_ffi: true }}\n' if engine_at else ""
more += "" if inside else addons.deps(extras, "../")
write("bone/package.blood", 
    'Package {\n    name: "bone"\n    version: "' + VERSION + '"\n' + ffi("bone") + "}\n")
first = (f'"{engine_at}", ' if engine_at else "") + "".join(f'"build/addons/{a.name}", ' for a in extras if a.code)
write("workspace.blood", f'Workspace {{ members: ["bone", {first}"entry", "droid", "{app}"] }}\n')
# One front door for each phone.
for door in ("entry", "droid"):
    write(f"{door}/package.blood",
        'Package {\n    name: "' + door + '"\n    version: "' + VERSION + '"\n    deps: [\n'
        '        Dep { name: "bone", source: .Path { path: "../bone" }, allow_ffi: true }\n'
        '        Dep { name: "app", source: .Path { path: "../' + app + '" }, allow_ffi: true, caps: [.Fs] }\n' + more + '    ]\n' + ffi(door) + "}\n")
print(len(names("bone")), "names for bone")
