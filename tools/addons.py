"""Add-ons: features of the phone that others add to an app. tools/bone.py has the commands for people, tools/names.py calls `prepare` before every
build and test, and the two build scripts ask for the rest:

    python tools/addons.py check iphone|android INFO.plist   stops when the app or this computer lacks what an add-on needs
    python tools/addons.py code iphone|android               prints which add-ons bring code that is not Blood, or libraries
    python tools/addons.py compile iphone                    compiles their Objective-C and Swift into $PARTS
    python tools/addons.py compile android OUT ANDROID.jar TOOLS   and their Java and Kotlin into OUT/jars, after tools/libs.sh open
    python tools/addons.py manifest MANIFEST.xml             writes their permissions and pages into Android's manifest

An add-on is a folder with a file addon.json, Blood files in the namespace of its name, and perhaps the folders `ios` and `android`. See
examples/addons/README.md. An app has its add-ons in the folder `addons`, and beside them addons/lock.json: from where each came, and the SHA-256 of its
content. A build takes nothing that does not fit it.

Nothing of an add-on is ever run here: it is read, copied and compiled. There is no script in one that anybody would call."""
import hashlib, io, json, os, pathlib, plistlib, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile
import xml.etree.ElementTree as xml

import addon_more
import privacy

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build/addons"
WINDOWS = os.name == "nt"
SHOPS = ("https://dl.google.com/dl/android/maven2/", "https://repo1.maven.org/maven2/")
ANDROID = "http://schemas.android.com/apk/res/android"
# Names that mean something else in a build, and words of Blood.
TAKEN = {"app", "audio", "bone", "core", "droid", "entry", "ota", "ota_module", "std", "tools", "build", "lock", "say"}
TAKEN |= {"and", "as", "break", "catch", "const", "continue", "else", "enum", "extern", "fail", "fails", "false", "fn", "for", "fork", "if", "impl", "in", "is", "layer", "let",
          "linear", "loop", "match", "move", "mut", "namespace", "needs", "not", "or", "priv", "provide", "pub", "return", "self", "service", "struct", "test", "trait", "true",
          "try", "type", "view", "while"}
# As names of files and folders, Windows takes these for something else.
DEVICES = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.I)
MOST_BYTES, MOST_FILES = 50_000_000, 2000


class Wrong(Exception):
    """What is the matter, in words for a person."""


# ---------------------------------------------------------------- reading an add-on: its files are a dict of names with "/" and their bytes


def fits(name):
    """Whether this is a plain path inside the add-on, on every system."""
    parts = name.split("/")
    return all(re.fullmatch(r"[\w+@-][\w .+@-]*", part) and part[-1] not in " ." and not DEVICES.match(part) for part in parts) and len(name) < 200


def put_file(files, name, data):
    if not fits(name):
        raise Wrong(f"{name!r} is no name for a file of an add-on: it could leave the folder, or not every computer can write it.")
    if name.lower() in {n.lower() for n in files}:
        raise Wrong(f"There are two files called {name}, large and small letters aside.")
    files[name] = data
    if len(files) > MOST_FILES or sum(map(len, files.values())) > MOST_BYTES:
        raise Wrong(f"An add-on has at most {MOST_FILES} files and {MOST_BYTES // 1_000_000} MB.")


def read_folder(folder):
    """All files but hidden ones. A link could show anything on this computer, so there may be none."""
    files, top = {}, os.path.realpath(folder)
    if not os.path.isdir(top):
        raise Wrong(f"There is no folder {folder}.")

    def walk(at, before):
        for item in sorted(os.scandir(at), key=lambda i: i.name):
            if item.name.startswith(".") or item.name in ("__pycache__", "Thumbs.db"):
                continue
            # A junction of Windows is no symbolic link, but leads elsewhere too.
            if item.is_symlink() or os.path.normcase(os.path.realpath(item.path)) != os.path.normcase(os.path.join(at, item.name)):
                raise Wrong(f"{before}{item.name} is a link. An add-on may not have any.")
            if item.is_dir():
                walk(item.path, f"{before}{item.name}/")
            elif item.is_file():
                if item.stat().st_size > MOST_BYTES:
                    raise Wrong(f"{before}{item.name} is too large for an add-on.")
                put_file(files, before + item.name, pathlib.Path(item.path).read_bytes())
    walk(top, "")
    return files


def read_zip(data, inside):
    """The files of GitHub's archive that are below the folder `inside`."""
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as pack:
        for entry in pack.infolist():
            # The first folder is the name of the repository and the commit.
            name = entry.filename.split("/", 1)[1] if "/" in entry.filename else ""
            if inside:
                if not name.startswith(inside + "/"):
                    continue
                name = name[len(inside) + 1:]
            if not name or entry.is_dir() or any(part.startswith(".") for part in name.split("/") if part not in (".", "..")) or "__pycache__" in name:
                continue
            kind = entry.external_attr >> 16 & 0o170000
            if kind not in (0, 0o100000):
                raise Wrong(f"{name} is a link. An add-on may not have any.")
            if entry.file_size > MOST_BYTES:
                raise Wrong(f"{name} is too large for an add-on.")
            put_file(files, name, pack.read(entry))
    return files


def digest(files):
    """The SHA-256 of all names and contents. Git may change the ends of lines, so those of texts do not count."""
    h = hashlib.sha256()
    for name in sorted(files):
        data = files[name]
        if b"\0" not in data:
            data = data.replace(b"\r\n", b"\n")
        h.update(f"{name}\n{len(data)}\n".encode() + data)
    return h.hexdigest()


def text_of(files, name):
    try:
        return files[name].decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise Wrong(f"{name} is not UTF-8.")


def bare(text):
    """Blood without its comments."""
    return "\n".join("" if line.lstrip().startswith("//") else line for line in text.split("\n"))


def check_type(where, value, kind, about):
    if not isinstance(value, kind) or isinstance(value, bool) and kind is not bool:
        raise Wrong(f"addon.json: {where} is {about}.")
    return value


def only(where, table, known):
    check_type(where, table, dict, "a table { ... }")
    for key in table:
        if key not in known:
            raise Wrong(f"addon.json: nobody knows {where + '.' if where != 'the file' else ''}{key}. There are {', '.join(known)}.")


def reasons(where, table, form, more):
    """Names, each with the reason: a sentence, or a table with the reason as `why` and what else may be said, see `more`."""
    check_type(where, table, dict, "a table of names, each with its reason")
    out = {}
    for key, said in table.items():
        if not re.fullmatch(form, key):
            raise Wrong(f"addon.json: {where} has {key!r}, which is no such name.")
        said = dict(said) if isinstance(said, dict) else {"why": said}
        only(f"{where}.{key}", said, ("why", *more))
        why = said.get("why")
        if not isinstance(why, str) or len(why.strip()) < 8:
            raise Wrong(f"addon.json: {where}.{key} needs its reason, in a sentence.")
        for name, (kind, about) in more.items():
            if name in said:
                check_type(f"{where}.{key}.{name}", said[name], kind, about)
        out[key] = {**said, "why": " ".join(why.split())}
    return out


KEY_MORE = {"optional": (bool, "true when the add-on does the rest without this key")}
PERMISSION_MORE = {"with": (str, "the key of Info.plist with which the app wants this permission"), "until": (int, "the last Android that needs it, such as 30"),
                   "flags": (str, 'what Android has for it, such as "neverForLocation"')}
# What Android's machine calls the types that a `teller` can hand on, and those that it can give back.
SIGN = re.compile(r"\(((?:\[*(?:L[\w/$]+;)|\[+[ZBCSIJFD]|[ZIJF])*)\)(V|Z|L[\w/$]+;)")


def names(where, list_, form):
    check_type(where, list_, list, "a list [ ... ]")
    for one in list_:
        if not isinstance(one, str) or not re.fullmatch(form, one):
            raise Wrong(f"addon.json: {where} has {one!r}, which is no such name.")
    return list_


def symbols_of(code):
    """The functions of the phone that Blood calls, which its package must name."""
    found = re.findall(r'@objc\("([^"]+)"\)', code) + re.findall(r'^\s*fn .*= "([^"]+)";', code, re.M)
    found += re.findall(r'@(?:c_symbol|c_fn|export)\("([^"]+)"\)', code)
    return sorted(set(found) | ({"@indirect"} if "@indirect" in code else set()))


class Addon:
    """One add-on, looked through. Everything that a person should know before it is added is in here."""

    def __init__(self, files):
        if "addon.json" not in files:
            raise Wrong("There is no addon.json, so this is no add-on.")
        try:
            said = json.loads(text_of(files, "addon.json"))
        except ValueError as error:
            raise Wrong(f"addon.json cannot be read: {error}")
        only("the file", said, ("name", "version", "about", "license", "iphone", "android", "each"))  # kits2: each
        self.files = files
        self.name = check_type("name", said.get("name"), str, "the name of the add-on")
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,30}", self.name) or self.name in TAKEN or DEVICES.match(self.name):
            raise Wrong(f"{self.name!r} cannot be the name of an add-on: it has 2 to 31 small letters, digits and _, begins with a letter, and is no word that a build uses.")
        self.version = check_type("version", said.get("version"), str, 'a text such as "1.0.0"')
        if not re.fullmatch(r"\d+(\.\d+){1,3}(-[\w.]+)?", self.version):
            raise Wrong('addon.json: version is a text such as "1.0.0".')
        self.about = " ".join(check_type("about", said.get("about", ""), str, "a text").split())
        self.license = " ".join(check_type("license", said.get("license", ""), str, "a text").split())
        self.blood()
        self.iphone = self.for_iphone(said["iphone"]) if "iphone" in said else None
        self.android = self.for_android(said["android"]) if "android" in said else None
        if not self.iphone and not self.android:
            raise Wrong('addon.json: say on which phones it works, with "iphone": {}, "android": {} or both.')
        for phone, table, folder in (("iPhone", self.iphone, "ios/"), ("Android", self.android, "android/")):
            if not table and any(n.startswith(folder) for n in files):
                raise Wrong(f"There is a folder {folder[:-1]}, but addon.json says nothing about {phone}.")

    def blood(self):
        """Its code may only be in its own namespace, or it could take the place of something in the app or the framework."""
        whole = []
        for name in sorted(self.files):
            if name.endswith("/package.blood") or name in ("package.blood", "workspace.blood"):
                raise Wrong(f"{name} does not belong into an add-on: the build writes its own.")
            if not name.endswith(".blood") or addon_more.is_beside(name):  # receive: see check_extension
                continue
            if name.startswith(("ios/", "android/")):
                raise Wrong(f"{name}: these folders are for other languages. Blood is beside addon.json.")
            text = bare(text_of(self.files, name))
            spaces = re.findall(r"\bnamespace\s+([\w.]+)", text)
            if not spaces or any(s.split(".")[0] != self.name for s in spaces):
                raise Wrong(f"{name}: all Blood of this add-on belongs into `namespace {self.name}`.")
            for given in re.findall(r'@(?:c_fn|export)\(\s*"([^"]*)"', text):
                if not re.fullmatch(self.name + r"_\w+", given):
                    raise Wrong(f"{name}: the name {given!r} for other languages must begin with \"{self.name}_\", so that it is nobody else's.")
            if not name.endswith("_tests.blood"):
                whole.append(text)
        self.code = "\n".join(whole)
        self.has = {what for what in ("phone", "phone_heard", "phone_work", "phone_job", "phone_sight", "droid", "droid_heard", "droid_any", "droid_work", "droid_job", "droid_sight", "phone_view", "droid_view") if re.search(rf"^\s*pub\s+fn\s+Addon\.{what}\s*\(", self.code, re.M)}
        if self.has and not re.search(r"^\s*pub\s+struct\s+Addon\b", self.code, re.M):
            raise Wrong("Its Blood needs a `pub struct Addon`, which holds what it remembers. It may be empty.")
        self.services = re.findall(r"^\s*pub\s+extern\s+service\s+(\w+)", self.code, re.M)
        self.symbols = symbols_of(self.code)

    def sources(self, folder, kinds, more=()):
        """The files for the phone's own languages. Whatever else lies there would be left out without a word, so it is refused."""
        out = []
        for name in sorted(self.files):
            if name.startswith(folder + "/"):
                if addon_more.is_beside(name):  # receive
                    continue
                if name.endswith(kinds):
                    out.append(name)
                elif name[len(folder) + 1:] not in more and not addon_more.is_res(name):  # kits2
                    raise Wrong(f"{name}: in {folder} there may only be {', '.join('*' + k for k in kinds)}{' and ' + ', '.join(more) if more else ''}. No script of an add-on is ever run.")
        return out

    def for_iphone(self, table):
        only("iphone", table, ("min", "keys", "frameworks", "rights", "class"))
        out = {"min": check_type("iphone.min", table.get("min", "17.4"), str, 'a text such as "17.4"'), "class": table.get("class")}
        if not re.fullmatch(r"\d+(\.\d+){0,2}", out["min"]):
            raise Wrong('addon.json: iphone.min is a text such as "17.4".')
        out["keys"] = reasons("iphone.keys", table.get("keys", {}), r"[A-Za-z][\w.-]*", KEY_MORE)
        out["frameworks"] = names("iphone.frameworks", table.get("frameworks", []), r"[A-Za-z]\w*")
        out["rights"] = check_type("iphone.rights", table.get("rights", {}), dict, "a table of entitlements")
        for key in out["rights"]:
            if not re.fullmatch(r"com\.apple\.[\w.-]+", key):
                raise Wrong(f"addon.json: iphone.rights has {key!r}. Only Apple's own, com.apple.*, can be asked for.")
        out["sources"] = self.sources("ios", (".swift", ".m", ".c", ".h"), (privacy.NAME, "extension/Info.plist"))  # receive
        addon_more.check_extension(self)  # receive
        out["takes"] = self.privacy()
        return self.native("iphone", out, r"[A-Za-z_]\w*", "phone")

    def privacy(self):
        """Which data it takes, by its own words. tools/privacy.py puts them into the app's file for Apple."""
        name = "ios/" + privacy.NAME
        if name not in self.files:
            return []
        try:
            facts = privacy.read(self.files[name], name)
        except privacy.Wrong as error:
            raise Wrong(str(error))
        return [f"{kind} for {', '.join(purposes)}" + (", linked to the person" if linked else "") + (", used for tracking" if tracking else "")
                for kind, (purposes, linked, tracking) in sorted(facts.data.items())] + [f"the address {host}, used for tracking" for host in facts.hosts]

    def for_android(self, table):
        only("android", table, ("min", "permissions", "libraries", "class", "tellers", "closed"))  # kits2: closed
        out = {"min": check_type("android.min", table.get("min", 28), int, "a number such as 28, which is Android 9"), "class": table.get("class")}
        out["permissions"] = reasons("android.permissions", table.get("permissions", {}), r"[A-Za-z]\w*(\.\w+)+", PERMISSION_MORE)
        for key, said in out["permissions"].items():
            if not re.fullmatch(r"[\w.|-]*", said.get("with", "") + said.get("flags", "")):
                raise Wrong(f"addon.json: android.permissions.{key} has signs in `with` or `flags` that do not belong there.")
        out["tellers"] = self.tellers(table.get("tellers", {}))
        out["libraries"] = names("android.libraries", table.get("libraries", []), r"[\w.-]+:[\w.-]+:[\w.+-]+")
        out["sources"] = self.sources("android", (".java", ".kt"), ("AndroidManifest.xml", "keep.pro"))
        out["files"] = self.libraries(out["libraries"])
        out["parts"] = self.manifest()
        out["keep"] = self.keep()
        addon_more.check_res(self)  # kits2
        out["closed"] = addon_more.check_closed(self, table)  # kits2
        return self.native("android", out, r"([A-Za-z_]\w*\.)*[A-Za-z_]\w*", "droid")

    def tellers(self, table):
        """Callbacks of Android that are abstract classes: tools/classes.blood writes a class for each. One line for each method: the class, the one above it, the
        method, what it gives, and what it takes."""
        check_type("android.tellers", table, dict, "a table of classes")
        out = []
        for name, said in table.items():
            if not re.fullmatch(r"[A-Z]\w{0,30}", name):
                raise Wrong(f"addon.json: android.tellers has {name!r}. Such a name begins with a large letter.")
            only(f"android.tellers.{name}", said, ("above", "methods"))
            above, methods = said.get("above"), said.get("methods")
            if not isinstance(above, str) or not re.fullmatch(r"\w+(/[\w$]+)+", above) or not isinstance(methods, dict) or not methods:
                raise Wrong(f'addon.json: android.tellers.{name} needs "above", such as "android/bluetooth/BluetoothGattCallback", and "methods".')
            for method, sign in methods.items():
                found = SIGN.fullmatch(sign) if isinstance(sign, str) else None
                if not re.fullmatch(r"[a-z]\w*", method) or not found:
                    raise Wrong(f"addon.json: android.tellers.{name}.{method} is a method with its types, such as \"(Ljava/lang/String;I)V\". It takes objects, lists, I, J, F and Z, and gives V, Z or an object.")
                takes = [m[0] for m in re.finditer(r"\[*(?:L[^;]+;|[ZBCSIJFD])", found[1])]
                if len(takes) + takes.count("J") > 11:
                    raise Wrong(f"addon.json: android.tellers.{name}.{method} takes too much for one of these.")
                out.append(" ".join([f"Kit_{self.name}_{name}", f"L{above};", method, found[2], *takes]))
        return out

    def native(self, phone, out, form, what):
        if out["class"] is not None and (not isinstance(out["class"], str) or not re.fullmatch(form, out["class"])):
            raise Wrong(f"addon.json: {phone}.class is the name of a class.")
        sources = addon_more.split_swift(out["sources"])[0]  # receive: an extension alone needs no class in the app
        if sources and not out["class"]:
            raise Wrong(f"addon.json: {phone}.class must name the class that answers, because there is code for it.")
        if out["class"] and not sources:
            raise Wrong(f"addon.json: {phone}.class names {out['class']}, but there is no code for it.")
        if not out["class"] and what not in self.has and what + "_view" not in self.has:
            raise Wrong(f"Nobody answers on this phone: it needs `pub fn Addon.{what}` or `Addon.{what}_view` in Blood, or {phone}.class.")
        return out

    def libraries(self, wanted):
        """The files from Maven that somebody looked up with `bone addon-libs`, each with its checksum."""
        lines = [line.split() for line in text_of(self.files, "libraries.lock").split("\n") if line.strip() and line[0] != "#"] if "libraries.lock" in self.files else []
        if bool(lines) != bool(wanted):
            raise Wrong("libraries.lock does not fit android.libraries. `bone addon-libs FOLDER` writes it anew.")
        for line in lines:
            if len(line) != 2 or not re.fullmatch(r"[0-9a-f]{64}", line[0]) or not line[1].startswith(SHOPS) or not re.fullmatch(r"https://[\w./+-]+\.(jar|aar)", line[1]) or ".." in line[1]:
                raise Wrong(f"libraries.lock: {' '.join(line)[:200]!r} is not a checksum and a file in the shop of Google or of Maven.")
        for one in wanted:
            group, name, _ = one.split(":")
            if not any(f"/{group.replace('.', '/')}/{name}/" in url for _, url in lines):
                raise Wrong(f"libraries.lock does not have {one}. `bone addon-libs FOLDER` writes it anew.")
        return lines

    def manifest(self):
        """Pages, services and the like. Permissions stand in addon.json, where a person sees them with their reasons."""
        if "android/AndroidManifest.xml" not in self.files:
            return []
        text = text_of(self.files, "android/AndroidManifest.xml")
        if "<!DOCTYPE" in text or "<!ENTITY" in text:
            raise Wrong("android/AndroidManifest.xml: a DOCTYPE does not belong there.")
        try:
            whole = xml.fromstring(text)
        except xml.ParseError as error:
            raise Wrong(f"android/AndroidManifest.xml cannot be read: {error}")
        out = []
        for part in whole:
            if part.tag == "uses-feature":
                # A part that a phone must have would keep the app from others in the store.
                if part.get(f"{{{ANDROID}}}required") != "false":
                    raise Wrong('android/AndroidManifest.xml: <uses-feature> needs android:required="false". Whether a phone must have it is up to the app.')
                out.append(["uses-feature", part.get(f"{{{ANDROID}}}name", ""), False])
                continue
            if part.tag not in ("application", "queries"):
                raise Wrong(f"android/AndroidManifest.xml: <{part.tag}> does not belong there. Permissions are in addon.json, with their reasons.")
            for one in part if part.tag == "application" else [part]:
                if one.tag not in ("activity", "activity-alias", "service", "receiver", "provider", "meta-data", "queries"):
                    raise Wrong(f"android/AndroidManifest.xml: <{one.tag}> does not belong there.")
                out.append([one.tag, one.get(f"{{{ANDROID}}}name", ""), one.get(f"{{{ANDROID}}}exported") == "true"])
        return out

    def keep(self):
        """Rules for the tool that leaves out unused code. It knows others that read and write files anywhere."""
        text = text_of(self.files, "android/keep.pro") if "android/keep.pro" in self.files else ""
        for line in text.split("\n"):
            rule = line.split("#")[0].strip()
            for word in re.findall(r"(?<!\w)-(\w+)", rule):
                if word not in ("keep", "keepclassmembers", "keepclasseswithmembers", "keepnames", "keepclassmembernames", "keepclasseswithmembernames", "keepattributes", "dontwarn"):
                    raise Wrong(f"android/keep.pro: -{word} does not belong there, only -keep..., -keepattributes and -dontwarn.")
            if re.search(r"(?:^|\})\s*@(?!interface\b)", rule):
                raise Wrong("android/keep.pro: it may not name other files.")
        return text

    def brings(self):
        """What a person should know, line by line."""
        out = []
        for phone, table in (("iPhone", self.iphone), ("Android", self.android)):
            if not table:
                out.append(f"{phone}: does not work there")
                continue
            least = f"iOS {table['min']}" if phone == "iPhone" else f"Android {release(table['min'])}"
            out.append(f"{phone}: needs {least} or later")
            for key, said in table.get("keys", {}).items():
                out.append(f"    the key {key} in Info.plist{', if you want this' if said.get('optional') else ''}: {said['why']}")
            for key in table.get("rights", {}):
                out.append(f"    the entitlement {key}, which your App ID at Apple must have too")
            for what in table.get("takes", []):
                out.append(f"    data it takes: {what}")
            if table.get("frameworks"):
                out.append(f"    Apple's {', '.join(table['frameworks'])}")
            for key, said in table.get("permissions", {}).items():
                when = [f"with {said['with']} in Info.plist"] if said.get("with") else []
                when += [f"up to Android {release(said['until'])}"] if said.get("until") else []
                out.append(f"    the permission {key}{', only ' + ' and '.join(when) if when else ''}: {said['why']}")
            for kind, name, open_ in table.get("parts", []):
                out.append(f"    in the manifest: {kind} {name}" + (", which other apps can open" if open_ else ""))
            if table.get("files"):
                out.append(f"    {len(table['files'])} libraries from Maven, each with its checksum: {', '.join(table['libraries'])}")
            if table["sources"]:
                kinds = {".swift": "Swift", ".m": "Objective-C", ".c": "C", ".java": "Java", ".kt": "Kotlin"}
                langs = sorted({kinds[pathlib.PurePosixPath(n).suffix] for n in table["sources"] if not n.endswith(".h")})
                out.append(f"    code that is not Blood: {' and '.join(langs)}, {sum(len(self.files[n]) for n in table['sources']) / 1000:.1f} KB")
        lines = self.code.count("\n") + 1 if self.code else 0
        out.append(f"Blood: {lines} lines" + (f", which call {len(self.symbols)} functions of the iPhone" if self.symbols else "") if lines else "Blood: none")
        out += addon_more.brings(self)  # kits2
        return out

    def summary(self):
        """What the build scripts want to know."""
        return {"name": self.name, "version": self.version, "iphone": self.iphone, "android": self.android}


def release(sdk):
    """Android's number for people."""
    known = {28: "9", 29: "10", 30: "11", 31: "12", 32: "12L", 33: "13", 34: "14", 35: "15", 36: "16"}
    return f"{known[sdk]} (API {sdk})" if sdk in known else f"API {sdk}"


# ---------------------------------------------------------------- the add-ons of an app


def folder_of(app):
    """The app's add-ons, or None. A folder with this name that has nothing of an add-on is the app's own."""
    at = pathlib.Path(app) / "addons"
    return at if at.is_dir() and ((at / "lock.json").is_file() or any(p.is_file() for p in at.glob("*/addon.json"))) else None


def read_lock(app):
    file = pathlib.Path(app) / "addons/lock.json"
    if not file.is_file():
        return {}
    try:
        table = json.loads(file.read_text("utf-8"))["addons"]
        assert isinstance(table, dict) and all(isinstance(v, dict) and isinstance(v.get("sha256"), str) for v in table.values())
        return table
    except (ValueError, KeyError, TypeError, AssertionError):
        raise Wrong(f"{file} cannot be read. Take it from an earlier version of your project.")


def write_lock(app, table):
    file = pathlib.Path(app) / "addons/lock.json"
    if not table:
        file.unlink(missing_ok=True)
        return
    note = "Written by `bone add`. Keep it in your project: a build stops when an add-on is not what it was."
    file.write_bytes((json.dumps({"note": note, "addons": dict(sorted(table.items()))}, indent=2, ensure_ascii=False) + "\n").encode())


def installed(app):
    """All add-ons of an app, looked through and compared with the lock file, by name."""
    at = folder_of(app)
    if not at:
        return []
    lock, out = read_lock(app), []
    for item in sorted(at.iterdir()):
        if item.name.startswith(".") or item.name in ("lock.json", "Thumbs.db"):
            continue
        if not item.is_dir():
            raise Wrong(f"{item} does not belong there: the folder `addons` has only what `bone add` puts in.")
        if item.name not in lock:
            raise Wrong(f"The add-on {item.name} was never looked at. `bone add {item}` shows what it brings, and adds it.")
        files = read_folder(item)
        if digest(files) != lock[item.name]["sha256"]:
            raise Wrong(f"The add-on {item.name} is not what it was when you added it, so nothing was built. When the change is yours, `bone add {item}` looks at it again. "
                        "Otherwise add it anew from where it came: " + str(lock[item.name].get("from")))
        addon = Addon(addon_more.expand(files, app))  # kits2: parts that are there once for each entry of a list in the app
        if addon.name != item.name:
            raise Wrong(f"The folder {item} has the add-on {addon.name}. Both must have one name.")
        out.append(addon)
    for name in lock:
        if name not in {a.name for a in out}:
            raise Wrong(f"The add-on {name} is in addons/lock.json, but its folder is gone. `bone remove {name}` forgets it.")
    apart(out)
    return out


def apart(addons):
    """No two may answer the same name, and none may bring a class that another one has."""
    seen = {}
    for addon in addons:
        for phone, table in (("iPhone", addon.iphone), ("Android", addon.android)):
            wanted = [table["class"]] if table and table["class"] else []
            for name in wanted:
                other = seen.setdefault((phone, name), addon.name)
                if other != addon.name:
                    raise Wrong(f"The add-ons {other} and {addon.name} both have the class {name} for {phone}, so only one of them can answer.")
        other = seen.setdefault(("name", addon.name.replace("_", "")), addon.name)
        if other != addon.name:
            raise Wrong(f"The add-ons {other} and {addon.name} have nearly the same name. Only one of them can be in an app.")


def missing_keys(addons, info):
    """What the app's Info.plist must say, in the words of the app."""
    return [(a.name, key, said["why"]) for a in addons if a.iphone for key, said in a.iphone["keys"].items() if not info.get(key) and not said.get("optional")]


# ---------------------------------------------------------------- before a build: tools/names.py


def prepare(source):
    """Checks the app's add-ons and puts a copy of each into build/addons, as a package of Blood. Returns them."""
    addons = installed(source)
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for addon in addons:
        for name, data in addon.files.items():
            file = addon_more.place_of(OUT, addon.name, name)  # receive: the Blood of an extension is a package of its own
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        if addon.code:
            (OUT / addon.name / "package.blood").write_bytes(package(addon).encode())
        addon_more.write_package(OUT, addon)  # receive
    # What was looked through just now, for the scripts that follow.
    info = plistlib.loads((pathlib.Path(source) / "Info.plist").read_bytes()) if addons and (pathlib.Path(source) / "Info.plist").is_file() else {}
    whole = [a.summary() for a in addons]
    for a in whole:
        if a["android"]:
            # A permission that the app does not want does not get into it.
            a["android"]["permissions"] = {key: said for key, said in a["android"]["permissions"].items() if not said.get("with") or info.get(said["with"])}
    (OUT / "brings.json").write_text(json.dumps(whole), "utf-8")
    # For tools/classes.blood.
    (OUT / "tellers.txt").write_bytes("".join(line + "\n" for a in addons if a.android for line in a.android["tellers"]).encode())
    (OUT / "closed.txt").write_bytes(" ".join(addon_more.classes(whole)).encode())  # kits2
    write_door(ROOT / "entry/addons.blood", door_iphone(addons) + addon_more.door_iphone(addons))  # kits2
    write_door(ROOT / "droid/addons.blood", door_android(addons) + addon_more.door_android(addons))  # kits2
    return addons


def write_door(path, text):
    if not path.is_file() or path.read_bytes() != text.encode():
        path.write_bytes(text.encode())


def package(addon):
    symbols = "".join(f'            "{s}"\n' for s in addon.symbols)
    return (f'Package {{\n    name: "{addon.name}"\n    version: "{addon.version}"\n'
            '    deps: [Dep { name: "bone", source: .Path { path: "../../../bone" }, allow_ffi: true }]\n'
            f"    ffi: Ffi {{\n        symbols: [\n{symbols}        ]\n    }}\n}}\n")


def deps(addons, up):
    """The lines for a package that calls the add-ons. `up` leads from it to the folder of the framework."""
    return "".join(f'        Dep {{ name: "{a.name}", source: .Path {{ path: "{up}build/addons/{a.name}" }}, allow_ffi: true }}\n' for a in addons if a.code)


NOTE = "/// {0}. Written by tools/addons.py before each build, for the add-ons of the app at hand.\n"


def door_iphone(addons):
    ours = [(i, a) for i, a in enumerate(addons)]
    blood = [(i, a) for i, a in ours if a.iphone and a.has & {"phone", "phone_view"}]
    heard = "".join(f'    if name == "{a.name}" {{ it.a{i}.phone_heard(heard) }}\n' for i, a in blood if "phone_heard" in a.has)
    sight = "".join(f"        it.a{i}.phone_sight(seen)\n" for i, a in blood if "phone_sight" in a.has)
    work = "".join(f'    if name == "{a.name}" {{ {a.name}.Addon.{"phone_job(what.to_u32(), text)" if "phone_job" in a.has else "phone_work(what)"} }}\n' for _, a in blood if a.has & {"phone_work", "phone_job"})
    state = "\n".join(f"    a{i}: {a.name}.Addon = {a.name}.Addon {{}}" for i, a in blood)
    needs = ", ".join(["bone.Kit", "bone.AddonKit", "bone.OwnKit", *(f"{a.name}.{s}" for _, a in blood for s in a.services)])
    asks, views = [], []
    for i, a in ours:
        if a.iphone and "phone_view" in a.has:
            views.append(f'    if ask.addon == "{a.name}" {{ return it.a{i}.phone_view(ask) }}\n')
        elif a.iphone and a.iphone["class"]:
            views.append(f'    if ask.addon == "{a.name}" {{ return bone.own_native(c"{a.iphone["class"]}", ask) }}\n')
        if a.iphone and "phone" not in a.has and not a.iphone["class"]:
            asks.append(f'    if ask.addon == "{a.name}" {{ return .Unknown }}\n')
            continue
        answer = f'bone.addon_not_here(ask, "the iPhone")' if not a.iphone else f"it.a{i}.phone(ask)" if "phone" in a.has else f'bone.addon_native(c"{a.iphone["class"]}", ask)'
        asks.append(f'    if ask.addon == "{a.name}" {{ return {answer} }}\n')
    return (NOTE.format("How the iPhone's front door asks the add-ons") + "namespace entry\n\n/// What they remember.\n"
            + (f"struct Addons {{\n{state}\n}}\n" if state else "struct Addons {}\n") + f'''
fn addons_ask(mut it: Addons, ask: bone.AddonAsk) -> bone.AddonSaid needs {{ {needs}, std.Unsafe }} {{
{"".join(asks)}    bone.addon_none(ask)
}}

/// About a view of an add-on, see bone/own_view.blood. For a new one the view itself, otherwise 0.
fn addons_view(mut it: Addons, ask: bone.OwnAsk) -> u64 needs {{ {needs}, std.Unsafe }} {{
{"".join(views)}    0
}}

/// The host asks this in the middle of a drawing, on the main thread.
@c_fn("bone_own_door")
pub fn own_door(text: u64, view: u64) -> u64 {{
    if !bone.HAS_OWN {{ return 0 }}
    provide {{ std.Unsafe }} {{ provide {{ {needs} }} {{
        if bone.addon_box() == 0 {{ bone.set_addon_box(std.hot.box_new<Addons>(Addons {{}})) }}
        let box = bone.addon_box()
        let .Some(it) = std.hot.try_box_take<Addons>(box) else {{ return 0 }}
        let made = addons_view(mut it, bone.own_asked(text, view))
        std.hot.box_put<Addons>(box, move it)
        made
    }} }}
}}

/// What one of them told itself, or without a name whether the app is in sight.
fn addons_inside(mut it: Addons, name: str, seen: bool, heard: bone.AddonPhoneHeard) needs {{ {needs}, std.Unsafe }} {{
    if name.len() == 0 {{
{sight}        return
    }}
{heard}}}

fn addons_phone_work(name: str, what: u64, text: str) needs {{ {needs}, std.Unsafe }} {{
{work}}}

/// `boneAddonWork:` of the page, on a thread of its own.
@c_fn("bone_addon_work")
pub fn hear_addon_work(this: u64, cmd: u64, text: u64) {{
    provide {{ std.Unsafe }} {{ provide {{ {needs} }} {{
        let pool = bone.Kit.pool()
        let (name, what, said) = bone.addon_worker(text)
        addons_phone_work(name, what, said)
        bone.Kit.end_pool(pool)
    }} }}
}}

/// `boneAddon:` of the page, on the main thread: a question of the app, or news of an add-on for itself.
@c_fn("bone_addon")
pub fn hear_addon(this: u64, cmd: u64, text: u64) {{
    provide {{ std.Unsafe }} {{ provide {{ {needs} }} {{
        if bone.addon_box() == 0 {{ bone.set_addon_box(std.hot.box_new<Addons>(Addons {{}})) }}
        let box = bone.addon_box()
        let .Some(it) = std.hot.try_box_take<Addons>(box) else {{
            // Another question is still being asked, so this one comes again.
            bone.again_later(this, c"boneAddon:", text)
            return
        }}
        if bone.addon_inside(text) is .Some(own) {{
            addons_inside(mut it, own.0, own.1, own.2)
        }} else if bone.addon_asked(text) is .Some(ask) {{
            let said = addons_ask(mut it, ask)
            bone.addon_said(ask, said)
        }}
        std.hot.box_put<Addons>(box, move it)
    }} }}
}}
''')


def door_android(addons):
    ours = [(i, a) for i, a in enumerate(addons) if a.android]
    blood = [(i, a) for i, a in ours if a.has & {"droid", "droid_view"}]
    native = [(i, a) for i, a in ours if "droid" not in a.has and a.android["class"]]
    state = "\n".join([*(f"    a{i}: {a.name}.Addon = {a.name}.Addon {{}}" for i, a in blood), *(f"    asked{i}: bool = false" for i, _ in native)])
    asks, heard, work, views, jobs, any_, sight = [], [], [], [], [], [], []
    for i, a in enumerate(addons):
        me = f"bone.AddonDroid {{ d, me: {i} }}"
        if a.android and "droid_view" in a.has:
            views.append(f'    if ask.addon == "{a.name}" {{ return it.a{i}.droid_view({me}, ask) }}\n')
        elif a.android and a.android["class"]:
            views.append(f'    if ask.addon == "{a.name}" {{ return {me}.own_native("{a.android["class"]}", ask) }}\n')
        if not a.android:
            asks.append(f'    if ask.addon == "{a.name}" {{ return bone.addon_not_here(ask, "Android") }}\n')
        elif a.has & {"droid", "droid_view"}:
            if "droid" in a.has:
                asks.append(f'    if ask.addon == "{a.name}" {{ return it.a{i}.droid({me}, ask) }}\n')
            elif a.android["class"]:
                asks.append(f'    if ask.addon == "{a.name}" {{ return {me}.native("{a.android["class"]}", ask, false) }}\n')
            else:
                asks.append(f'    if ask.addon == "{a.name}" {{ return .Unknown }}\n')
            if "droid_heard" in a.has:
                heard.append(f"    if me == {i} {{ return it.a{i}.droid_heard({me}, heard) }}\n")
            if "droid_any" in a.has:
                any_.append(f"    if me == {i} {{ return {a.name}.Addon.droid_any({me}, heard) }}\n")
            if "droid_sight" in a.has:
                sight.append(f"        it.a{i}.droid_sight({me}, seen)\n")
            if "droid_job" in a.has:
                jobs.append(f"    if j.me == {i} {{ {a.name}.Addon.droid_job({me}, j.what, j.text) }}\n")
            if "droid_work" in a.has:
                work.append(f"    if me == {i} {{ {a.name}.Addon.droid_work({me}, what) }}\n")
        else:
            asks.append(f'''    if ask.addon == "{a.name}" {{
        let first = !it.asked{i}
        it.asked{i} = true
        return {me}.native("{a.android["class"]}", ask, first)
    }}
''')
    return (NOTE.format("How Android's front door asks the add-ons") + "namespace droid\n\n/// What they remember.\n"
            + (f"struct Addons {{\n{state}\n}}\n" if state else "struct Addons {}\n") + f'''
fn addons_ask(mut it: Addons, d: bone.Droid, ask: bone.AddonAsk) -> bone.AddonSaid needs {{ bone.Vm, std.Unsafe }} {{
{"".join(asks)}    bone.addon_none(ask)
}}

/// About a view of an add-on, see bone/own_view.blood. For a new one the view itself, otherwise 0.
fn addons_view(mut it: Addons, d: bone.Droid, ask: bone.OwnAsk) -> u64 needs {{ bone.Vm, std.Unsafe }} {{
{"".join(views)}    0
}}

/// The host asks this in the middle of a drawing, on the main thread.
@c_fn("bone_own_door_droid")
pub fn own_door(env: u64, at: u64, text: u64, view: u64) -> u64 {{
    if !bone.HAS_OWN {{ return 0 }}
    provide {{ std.Unsafe }} {{ provide {{ bone.Vm }} {{
        let d = bone.Droid {{ env, at }}
        let box = addons_box(d)
        let .Some(it) = std.hot.try_box_take<Addons>(box) else {{ return 0 }}
        let made = addons_view(mut it, d, d.own_asked(text, view))
        std.hot.box_put<Addons>(box, move it)
        made
    }} }}
}}

/// Something that the add-on with this number waited for.
fn addons_pass(mut it: Addons, d: bone.Droid, me: u32, heard: bone.AddonHeard) -> u64 needs {{ bone.Vm, std.Unsafe }} {{
{"".join(heard)}    0
}}

/// On a thread of its own, without what they remember.
fn addons_work(d: bone.Droid, me: u32, what: u32) needs {{ bone.Vm, std.Unsafe }} {{
{"".join(work)}}}

/// The same with a text.
fn addons_job(d: bone.Droid, j: bone.AddonJob) needs {{ bone.Vm, std.Unsafe }} {{
{"".join(jobs)}}}

/// On a thread of Android's. True when that was all.
fn addons_any(d: bone.Droid, me: u32, heard: bone.AddonHeard) -> bool needs {{ bone.Vm, std.Unsafe }} {{
{"".join(any_)}    false
}}

/// The app went out of sight, or is back.
fn addons_sight(d: bone.Droid, seen: bool) needs {{ bone.Vm, std.Unsafe }} {{
{"" if not sight else f"""    d.frame()
    let box = addons_box(d)
    if std.hot.try_box_take<Addons>(box) is .Some(it) {{
{"".join(sight)}        std.hot.box_put<Addons>(box, move it)
    }}
    d.end_frame()
"""}}}

fn addons_box(d: bone.Droid) -> u64 needs {{ std.Unsafe }} {{
    if d.get(bone.D_ADDON) == 0 {{ d.set(bone.D_ADDON, std.hot.box_new<Addons>(Addons {{}})) }}
    d.get(bone.D_ADDON)
}}

/// News for the add-ons: a question of the app, what a listener heard, or work for this thread. The answer is what Android gets back.
fn addons_heard(d: bone.Droid, e: bone.Ear, name: str, args: u64) -> u64 needs {{ bone.Vm, std.Unsafe }} {{
    if d.addon_told(e.kind, e.what, name, args) {{ return 0 }}
    if e.kind == bone.AT_ADDON_ANY {{
        let (who, heard) = d.addon_any(e.what, name, args)
        if !addons_any(d, who, heard) {{ d.addon_pass_on(e.what, heard) }}
        return 0
    }}
    if e.kind == bone.AT_ADDON_JOB {{
        addons_job(d, bone.addon_job_of(e.what))
        return 0
    }}
    let me = (e.what >> 32).to_u32()
    let what = (e.what & 0xFFFF_FFFF).to_u32()
    if e.kind == bone.AT_ADDON_WORK {{
        addons_work(d, me, what)
        return 0
    }}
    let box = addons_box(d)
    let .Some(it) = std.hot.try_box_take<Addons>(box) else {{
        // Another question is still being asked, so this one comes again.
        if e.kind == bone.AT_ADDON_ASK || e.kind == bone.AT_ADDON_PASSED {{ d.later(e.kind, e.what, 5) }}
        return 0
    }}
    let back: u64 = 0
    if e.kind == bone.AT_ADDON_HEARD {{
        back = addons_pass(mut it, d, me, bone.AddonHeard {{ what, name: name.clone(), args }})
    }} else if e.kind == bone.AT_ADDON_PASSED {{
        let (who, heard, kept) = d.addon_passed(e.what)
        let _ = addons_pass(mut it, d, who, heard)
        d.let_go(kept)
    }} else if d.addon_asked(e.what) is .Some(ask) {{
        let said = addons_ask(mut it, d, ask)
        d.addon_said(ask, said)
    }}
    std.hot.box_put<Addons>(box, move it)
    back
}}

/// Another page answered, or the person did. True when an add-on had asked.
fn addons_result(d: bone.Droid, kind: u32, about: u64, args: u64) -> bool needs {{ bone.Vm, std.Unsafe }} {{
    let .Some(asked) = bone.addon_requested(about) else {{ return false }}
    let box = addons_box(d)
    let name = if kind == bone.AT_RESULT {{ "result" }} else {{ "allowed" }}
    let heard = bone.AddonHeard {{ what: asked.1, name, args, code: (about & 0xFFFF_FFFF).to_u32().to_i32() }}
    if std.hot.try_box_take<Addons>(box) is .Some(it) {{
        let _ = addons_pass(mut it, d, asked.0, heard)
        std.hot.box_put<Addons>(box, move it)
    }} else {{ d.addon_answered_late(asked.0, heard) }}
    true
}}
''')


# ---------------------------------------------------------------- for the build scripts


def brought():
    """What `prepare` wrote."""
    file = OUT / "brings.json"
    return json.loads(file.read_text("utf-8")) if file.is_file() else []


def number(version):
    return [int(n) for n in re.findall(r"\d+", version)]


def own_java(app):
    """The app's own class `BoneAddon` in Java or Kotlin, see bone/addondroid.blood."""
    at = pathlib.Path(app) / "android"
    return sorted(p for p in at.rglob("*") if p.suffix in (".java", ".kt") and p.is_file()) if at.is_dir() else []


def tool(name, home=None):
    """Where a program is, or None. On Windows some are .exe and others .bat."""
    for at in [pathlib.Path(home) / "bin"] if home else []:
        for end in (("", ".exe", ".bat", ".cmd") if WINDOWS else ("",)):
            if (at / (name + end)).is_file() and (end or not WINDOWS):
                return str(at / (name + end))
    return shutil.which(name)


def check(phone, plist):
    info, lack = plistlib.loads(pathlib.Path(plist).read_bytes()), []
    files = []
    for a in brought():
        table = a[phone]
        if not table:
            print(f"The add-on {a['name']} does nothing on this phone. Whoever asks it hears that.", file=sys.stderr)
            continue
        files += table["sources"]
        if phone == "iphone":
            least = str(info.get("MinimumOSVersion", "17.4"))
            if number(least) < number(table["min"]):
                lack.append(f"{a['name']} needs iOS {table['min']}. Your Info.plist says MinimumOSVersion {least}: raise it, and older iPhones no longer get the app.")
            for key, said in table["keys"].items():
                if not info.get(key) and not said.get("optional"):
                    lack.append(f"{a['name']} needs the key {key} in your Info.plist, for this: {said['why']}\n    What you write there for a NS...UsageDescription is what the person reads.")
            addon_more.extension_plist(a, info)  # receive: whatever is wrong in it is said before anything takes long
    if phone == "android":
        files += [p.name for p in own_java(pathlib.Path(plist).resolve().parent)]
        if any(f.endswith((".java", ".kt")) for f in files) and not tool("javac", os.environ.get("JAVA_HOME")):
            lack.append("There is Java or Kotlin in this app, so it needs a JDK with javac (JAVA_HOME), not only a Java that runs programs.")
        if any(f.endswith(".kt") for f in files) and not tool("kotlinc", os.environ.get("KOTLIN_HOME")):
            lack.append("There is Kotlin in this app, so it needs kotlinc, on the PATH or in KOTLIN_HOME.")
    if lack:
        sys.exit("\n".join(lack))


def compile_iphone():
    """With what tools/iphone.sh exports. The class of each add-on is found by its name when the app runs."""
    sdk, triple, parts = os.environ["SDK"], os.environ["TRIPLE"], pathlib.Path(os.environ["PARTS"])
    root = subprocess.run(["xcrun", "--sdk", sdk, "--show-sdk-path"], check=True, stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
    for a in brought():
        table = a["iphone"]
        if not table:
            continue
        # The app starts only where all of its add-ons do.
        target = re.sub(r"ios[\d.]+", "ios" + max(re.search(r"ios([\d.]+)", triple)[1], table["min"], key=number), triple)
        at = OUT / a["name"]
        ours, other = addon_more.split_swift(table["sources"])  # kits2: the extension is a program of its own
        swift = [str((at / n).resolve()) for n in ours if n.endswith(".swift")]
        for i, name in enumerate(n for n in ours if n.endswith((".m", ".c"))):
            more = ["-fobjc-arc", "-fmodules"] if name.endswith(".m") else []
            subprocess.run(["xcrun", "--sdk", sdk, "clang", "-target", target, "-isysroot", root, "-Os", *more, "-I", str(at / "ios"), "-c", str(at / name), "-o", str(parts / f"addon-{a['name']}-{i}.o")], check=True)
        if swift:
            # kits2: with its actions for Siri and the like, if it has any
            addon_more.compile_swift(f"Addon_{a['name']}", swift, target, root, ["-c", "-o", str(parts / f"addon-{a['name']}.o")], os.environ["OUT"], pathlib.Path(os.environ["APP"]) / "Info.plist")
        if other or addon_more.has_extension(a):
            addon_more.extension(a, [str((at / n).resolve()) for n in other], target, root)  # kits2


def compile_android(out, android, tools, app):
    """Into jars beside those of the libraries. tools/libs.sh then makes one file for Android of them all."""
    out, jars = pathlib.Path(out), pathlib.Path(out) / "jars"
    todo = [(a["name"], [OUT / a["name"] / n for n in a["android"]["sources"]], a["android"]["class"], a["android"]["keep"]) for a in brought() if a["android"] and a["android"]["sources"]]
    mine = own_java(app)
    if mine:
        todo.append(("own", mine, "BoneAddon", ""))
    libraries = sorted(jars.glob("*.jar"))
    # What Android's own Java lacks of the tools that write short functions.
    stubs = pathlib.Path(tools) / "core-lambda-stubs.jar"
    system = [str(android), *([str(stubs)] if stubs.is_file() else [])]
    rules = ["-dontobfuscate"]
    for name, sources, class_, keep in todo:
        classes = out / "classes" / name
        classes.mkdir(parents=True)
        kotlin, java = [str(p) for p in sources if p.suffix == ".kt"], [str(p) for p in sources if p.suffix == ".java"]
        beside = [str(p) for p in libraries]
        if kotlin:
            if not any(p.name.startswith("kotlin-stdlib") for p in libraries):
                sys.exit(f"The Kotlin of {name} needs Kotlin's own library: put \"org.jetbrains.kotlin:kotlin-stdlib:2.1.21\" into android.libraries, then `bone addon-libs`.")
            subprocess.run([tool("kotlinc", os.environ.get("KOTLIN_HOME")), "-no-stdlib", "-no-reflect", "-no-jdk", "-jvm-target", "1.8", "-cp", os.pathsep.join(system + beside),
                            "-d", str(classes), *kotlin, *java], check=True)
        if java:
            # -proc:none: a library may bring a program that javac would run.
            subprocess.run([tool("javac", os.environ.get("JAVA_HOME")), "-proc:none", "-nowarn", "-Xlint:-options", "-encoding", "UTF-8", "-source", "8", "-target", "8",
                            "-bootclasspath", os.pathsep.join(system), "-cp", os.pathsep.join([str(classes), *beside]), "-d", str(classes), *java], check=True)
        with zipfile.ZipFile(jars / f"addon-{name}.jar", "w") as jar:
            for file in sorted(classes.rglob("*.class")):
                jar.write(file, file.relative_to(classes).as_posix())
        # Blood finds the class by its name, so nobody else seems to call it.
        rules += [f"# {name}", f"-keep class {class_} {{ public static *; }}", keep]
    with (out / "rules.pro").open("a", encoding="utf-8") as file:
        file.write("\n" + "\n".join(rules) + "\n")


def manifest(path):
    """Runs after tools/features.py, and before the libraries' own."""
    path = pathlib.Path(path)
    text = path.read_text("utf-8")
    app_id = re.search(r'package="([^"]+)"', text)[1]
    xml.register_namespace("android", ANDROID)
    least = int(re.search(r'minSdkVersion="(\d+)"', text)[1])
    for a in brought():
        table = a["android"]
        if not table:
            continue
        if table["min"] > least:
            least = table["min"]
            print(f"{a['name']} needs Android {release(least)}, so the app does too.", file=sys.stderr)
        for name, said in table["permissions"].items():
            more = (f' android:usesPermissionFlags="{said["flags"]}"' if said.get("flags") else "") + (f' android:maxSdkVersion="{said["until"]}"' if said.get("until") else "")
            line = f'<uses-permission android:name="{name}"{more}/>'
            old = re.search(rf'<uses-permission android:name="{re.escape(name)}"[^>]*/>', text)
            if not old:
                text = text.replace("  <application ", f"  {line}\n  <application ", 1)
            elif old[0] != line:
                # Two want the same and one of them wants it whole, so it is whole.
                text = text.replace(old[0], f'<uses-permission android:name="{name}"/>', 1)
        text = addon_more.on_main(a["name"], text)  # kits2: what its shortcuts say to assistants
        file = OUT / a["name"] / "android/AndroidManifest.xml"
        if table["parts"]:
            for part in xml.fromstring(file.read_text("utf-8").replace("${applicationId}", app_id)):
                whole = "".join(xml.tostring(one, "unicode").strip() for one in (part if part.tag == "application" else [part]))
                if part.tag == "application":
                    text = text.replace("  </application>", f"    {whole}\n  </application>", 1)
                else:
                    text = text.replace("  <application ", f"  {whole}\n  <application ", 1)
    text = re.sub(r'minSdkVersion="\d+"', f'minSdkVersion="{least}"', text, count=1)
    path.write_bytes(text.encode())


# ---------------------------------------------------------------- `bone add`, `bone remove`, `bone addons`


def ask_web(url):
    try:
        with urllib.request.urlopen(url, timeout=120) as answer:
            data = answer.read(MOST_BYTES + 1)
    except (urllib.error.URLError, OSError) as error:
        raise Wrong(f"{url} did not come: {error}")
    if len(data) > MOST_BYTES:
        raise Wrong(f"{url} is too large for an add-on.")
    return data


def from_github(source):
    """github:owner/repo@tag, github:owner/repo/folder@tag, or a whole commit after the @. A tag can be moved later, so the commit is what counts."""
    found = re.fullmatch(r"github:([A-Za-z0-9][\w-]*)/([\w.-]+)((?:/[\w.+-]+)*)@([\w][\w./+-]*)", source)
    if not found or ".." in source or found[2] in (".", ".."):
        raise Wrong("From GitHub it is github:owner/repo@tag, or github:owner/repo/folder@tag. A branch would be something else tomorrow, so it takes a tag or a whole commit.")
    owner, repo, inside, tag = found.groups()
    if re.fullmatch(r"[0-9a-f]{40}", tag):
        commit = tag
    else:
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        try:
            done = subprocess.run(["git", "ls-remote", "--", f"https://github.com/{owner}/{repo}.git", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
                                  env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Wrong(f"Git could not ask GitHub: {error}")
        if done.returncode:
            raise Wrong(f"GitHub does not show {owner}/{repo}: {done.stderr.strip()[-300:]}")
        refs = dict(reversed(line.split("\t")) for line in done.stdout.splitlines() if "\t" in line)
        # A tag with a message of its own points to the commit in a second line.
        commit = refs.get(f"refs/tags/{tag}^{{}}") or refs.get(f"refs/tags/{tag}")
        if not commit or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise Wrong(f"{owner}/{repo} has no tag {tag}.")
    return read_zip(ask_web(f"https://codeload.github.com/{owner}/{repo}/zip/{commit}"), inside.strip("/")), commit


def sure(question, yes):
    if yes:
        return True
    try:
        if sys.stdin.isatty():
            return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        print()
    raise Wrong("Nobody is here to say yes, so nothing was changed. A script says --yes.")


def flags(words, *known):
    """Takes the flags out of `words`."""
    out = {flag: flag in words for flag in known}
    words[:] = [w for w in words if w not in known]
    for word in words:
        if word.startswith("-"):
            raise Wrong(f"Nobody knows {word}. See: bone help")
    return out


def has_git(folder):
    """Whether somebody works in this folder with Git. `read_folder` leaves hidden files out, so the checksum does not know of it."""
    return any(".git" in dirs or ".git" in names for _, dirs, names in os.walk(folder))


def nothing_lost(name, target, lock, new):
    """Stops before `bone add` puts the files `new` in the place of work that is only in this folder."""
    if not target.is_dir():
        return
    if has_git(target):
        raise Wrong(f"{target} has a .git, which would be deleted with all that is in it, so nothing was changed. Move the folder out of the app first, then add it anew.")
    there = read_folder(target)
    if there and digest(there) not in (lock.get(name, {}).get("sha256"), digest(new)):
        raise Wrong(f"{target} has changes that are only there, so nothing was changed. To keep them, move the folder out of the app. "
                    f"If you do not need them: `bone remove {name}`. Then add it anew.")


def put(folder, target):
    """Moves a new folder to its place. On Windows a scanner may still hold a file that was just written, so it tries for some seconds."""
    for _ in range(20):
        try:
            return os.replace(folder, target)
        except PermissionError:
            time.sleep(0.25)
    os.replace(folder, target)


def add(words, take_app):
    said = flags(words, "--yes")
    if not words:
        raise Wrong("bone add FOLDER, or bone add github:owner/repo@tag")
    source, commit = words.pop(0), None
    # From where the person is, before the app is looked for.
    here = pathlib.Path(source).resolve()
    app = take_app(words)
    if words:
        raise Wrong(f"bone add does not know {' '.join(words)}.")
    if source.startswith("github:"):
        files, commit = from_github(source)
    else:
        files = read_folder(here)
    addon = Addon(files)
    others = app / "addons"
    if others.is_dir() and not folder_of(app) and any(others.iterdir()):
        raise Wrong(f"{others} has files of your own. Give that folder another name first: bone keeps add-ons there.")
    lock = read_lock(app)
    old, target = lock.get(addon.name), others / addon.name
    in_place = here == target.resolve() if not commit else False
    if commit:
        origin = source
    elif in_place:
        origin = (old or {}).get("from", "here")
    else:
        try:
            origin = pathlib.PurePath(os.path.relpath(here, app)).as_posix()
        except ValueError:
            origin = here.as_posix()
    # Without its tag, so that a newer one of the same place takes the place of the old.
    if old and not in_place and old.get("from", "").split("@")[0] != origin.split("@")[0]:
        raise Wrong(f"This app has an add-on {addon.name} already, from {old.get('from')}, and two cannot answer the same name. `bone remove {addon.name}` first.")
    if not in_place:
        nothing_lost(addon.name, target, lock, files)
    before, rest = None, []
    for item in sorted(others.iterdir()) if others.is_dir() else []:
        if not item.is_dir() or item.name.startswith("."):
            continue
        if item.name.lower() == addon.name:
            try:
                before = Addon(read_folder(item))
            except Wrong:
                pass
        else:
            rest.append(Addon(read_folder(item)))
    apart([*rest, addon])

    print(f"{addon.name} {addon.version}" + (f", {addon.license} licence" if addon.license else ", which names no licence"))
    if addon.about:
        print(addon.about)
    print(f"from {source}" + (f"\ncommit {commit}" if commit else ""))
    print()
    known = set(before.brings()) if before and old else None
    for line in addon.brings():
        print(("+ " if known is not None and line not in known else "  ") + line)
    if known is not None:
        print("\nIt takes the place of the one that you have. A + is new.")
    print("\nIt becomes a part of your app and can do whatever the app can. Read its code before you trust it.")
    sum_ = digest(files)
    if old and old["sha256"] == sum_ and target.is_dir() and before and digest(before.files) == sum_:
        print("It is the same as before.")
    if not sure("Add it?", said["--yes"]):
        print("Nothing was changed.")
        return 1
    if not in_place:
        others.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".new-", dir=others) as part:
            for name, data in files.items():
                file = pathlib.Path(part) / addon.name / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
            if target.is_dir():
                shutil.rmtree(target)
            put(pathlib.Path(part) / addon.name, target)
    lock[addon.name] = {"version": addon.version, "from": origin, **({"commit": commit} if commit else {}), "sha256": sum_}
    write_lock(app, lock)
    print(f"{addon.name} is in {target}. In your code: cmds.ask_addon(\"{addon.name}.…\", …), or what its README says.")
    info = plistlib.loads((app / "Info.plist").read_bytes()) if (app / "Info.plist").stat().st_size else {}
    for _, key, why in missing_keys([addon], info):
        print(f"Your Info.plist still needs {key}: {why}")
    return 0


def remove(words, take_app):
    said = flags(words, "--yes")
    if not words:
        raise Wrong("bone remove NAME")
    name = words.pop(0)
    app = take_app(words)
    # The name becomes a path that is deleted.
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,30}", name):
        raise Wrong(f"{name} is no name of an add-on. `bone addons` lists them.")
    lock, target = read_lock(app), app / "addons" / name
    if name not in lock and not (target / "addon.json").is_file():
        raise Wrong(f"This app has no add-on {name}. `bone addons` lists them.")
    if target.is_symlink():
        raise Wrong(f"{target} is a link. Take it away yourself.")
    if target.is_dir():
        if has_git(target):
            raise Wrong(f"{target} has a .git, which would be deleted with all that is in it, so nothing was changed. Move the folder out of the app first, then say this again.")
        changed = name not in lock or digest(read_folder(target)) != lock[name]["sha256"]
        if changed and not sure(f"{target} has changes that are only there. Delete it?", said["--yes"]):
            print("Nothing was changed.")
            return 1
        shutil.rmtree(target)
    lock.pop(name, None)
    write_lock(app, lock)
    at = app / "addons"
    if at.is_dir() and not any(at.iterdir()):
        at.rmdir()
    print(f"{name} is gone. Its code in your app, such as ask_addon(\"{name}.…\"), is still there.")
    return 0


def list_all(words, take_app):
    app = take_app(words)
    if not folder_of(app):
        print("This app has no add-ons. bone add FOLDER, or bone add github:owner/repo@tag")
        return 0
    info, lock = plistlib.loads((app / "Info.plist").read_bytes()), read_lock(app)
    wrong = 0
    for item in sorted(set(lock) | {p.name for p in (app / "addons").iterdir() if p.is_dir() and not p.name.startswith(".")}):
        about = lock.get(item, {})
        print(f"{item} {about.get('version', '')}  from {about.get('from', 'nobody knows where')}" + (f", commit {about['commit'][:12]}" if about.get("commit") else ""))
        try:
            files = read_folder(app / "addons" / item)
            addon = Addon(files)
            for line in addon.brings():
                print("    " + line)
            for _, key, why in missing_keys([addon], info):
                print(f"    ! your Info.plist needs {key}: {why}")
            if digest(files) != about.get("sha256"):
                raise Wrong(f"It is not what was added, so a build stops. When the change is yours: bone add {app / 'addons' / item}")
        except Wrong as why:
            print(f"    ! {why}")
            wrong = 1
    return wrong


# ---------------------------------------------------------------- `bone new-addon`


def new(words):
    said = flags(words, "--native")
    if len(words) != 1:
        raise Wrong("bone new-addon NAME, or bone new-addon NAME --native for one with Swift and Java")
    at = pathlib.Path(words[0]).resolve()
    name = at.name
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,30}", name) or name in TAKEN or DEVICES.match(name):
        raise Wrong(f"{name!r} cannot be the name of an add-on: it has 2 to 31 small letters, digits and _, begins with a letter, and is no word that a build uses.")
    if at.exists() and (not at.is_dir() or any(at.iterdir())):
        raise Wrong(f"{at} is there already. Take a new name.")
    title = "".join(w[:1].upper() + w[1:] for w in name.split("_"))
    files = {}
    for file in sorted((ROOT / "tools/addon").rglob("*")):
        if not file.is_file():
            continue
        path = file.relative_to(ROOT / "tools/addon").as_posix()
        kind, _, path = path.partition("/")
        if kind == "both" or kind == ("native" if said["--native"] else "blood"):
            # The endings keep these from being taken for a part of the framework.
            path = path.replace("NAME", name).replace("Name", title)
            files[path[:-4] if path.endswith(".txt") else path] = file.read_text("utf-8").replace("NAME", name).replace("Name", title).encode()
    Addon(files)
    for path, data in files.items():
        (at / path).parent.mkdir(parents=True, exist_ok=True)
        (at / path).write_bytes(data)
    print(f"{name} is in {at}. It works: go into an app and say `bone add {at}`, then ask it with cmds.ask_addon(\"{name}.hello\", \"[\\\"you\\\"]\").")
    return 0


def libs(words):
    """Looks up android.libraries of an add-on that you make, with all that they need, and writes libraries.lock into it."""
    if len(words) != 1:
        raise Wrong("bone addon-libs FOLDER")
    return subprocess.run([sys.executable, str(ROOT / "tools/libs/lock.py"), str(ROOT / "build/libs"), str(pathlib.Path(words[0]).resolve())]).returncode


def main(words):
    what = words[0] if words else ""
    if what == "check":
        check(*words[1:])
    elif what == "code":
        phone = words[1]
        print(" ".join([a["name"] for a in brought() if a[phone] and (a[phone]["sources"] or a[phone].get("files"))] + (["own"] if phone == "android" and own_java(words[2]) else [])))
    elif what == "compile" and words[1] == "iphone":
        compile_iphone()
    elif what == "compile":
        compile_android(*words[2:])
    elif what == "manifest":
        manifest(words[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Wrong as error:
        sys.exit(str(error))
    except subprocess.CalledProcessError as error:
        # The compiler has said what is wrong.
        sys.exit(error.returncode or 1)
