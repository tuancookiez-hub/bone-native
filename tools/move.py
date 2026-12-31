"""bone move: takes an app to another version of Bone Native, and back.

    bone move [APP]            which versions there are, and what the newer ones change for this app. Changes nothing
    bone move VERSION [APP]    gets that version beside this one, runs `bone check` and the app's tests with it, and only then points the app at it
    bone move here [APP]       the same with the Bone Native that this command belongs to
    bone move back [APP]       to the one before. It is still there, because nothing is ever taken away

    --into FOLDER              where to put a version that is not here yet. Without it, beside this Bone Native

An app remembers its version in the file bone.version, which belongs into its git. Its first line is the version, the lines with `before` are those it had.
The path to Bone Native stands in the app's package.blood, as always. Those two files are changed, and in AGENTS.md the way to the guide. Your code is not.

Versions are the releases at https://github.com/tuancookiez-hub/bone-native/releases. A package whose checksum is not the published one is thrown away."""
import hashlib, io, json, os, pathlib, plistlib, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile

import doctor
from addons import Wrong, put

ROOT = doctor.ROOT
FILE = "bone.version"
RELEASES = "https://api.github.com/repos/tuancookiez-hub/bone-native/releases?per_page=100"
VERSION = re.compile(r"v?(\d+\.\d+\.\d+)")
BONE = re.compile(r'(name: "bone", source: \.Path \{ path: ")([^"]*)')
PATHS = re.compile(r'(source: \.Path \{ path: ")([^"]*)')
MOST = 200_000_000


def number(version):
    return tuple(int(n) for n in version.split("."))


# ---------------------------------------------------------------- what an app remembers


def read(app):
    """The version of the app, or None, and those it had: [(version, where)], the last one at the end."""
    file = app / FILE
    lines = file.read_text("utf-8").splitlines() if file.is_file() else []
    now = VERSION.fullmatch(lines[0].strip()) if lines else None
    return now and now[1], [(m[1], m[2]) for line in lines if (m := re.fullmatch(r"before (\d+\.\d+\.\d+) (.+)", line.strip()))]


def written(version, before=()):
    return "\n".join([version, "# The Bone Native that this app was made with. `bone move` writes it. Keep it with the app.", *(f"before {v} {where}" for v, where in before)]) + "\n"


def remember(app):
    """For an app that is new: it was made with this version."""
    (pathlib.Path(app) / FILE).write_bytes(written(doctor.VERSION).encode())


def place(app):
    """The folder of the Bone Native that the app's package.blood names, or None."""
    found = BONE.search((app / "package.blood").read_text("utf-8"))
    return (app / found[2]).resolve().parent if found else None


def version_of(folder):
    """The version of the Bone Native in a folder, or None when there is none."""
    file = folder / "tools/doctor.py" if folder else None
    found = re.search(r'^VERSION = "([\d.]+)"', file.read_text("utf-8"), re.M) if file and file.is_file() else None
    return found and found[1]


def tell(app):
    """One line when the app belongs to another version. It stops nothing."""
    try:
        said = read(app)[0]
        if not said or said == doctor.VERSION:
            return
        there = place(app)
        other = f"Its own command is {there / 'bin/bone'}" if version_of(there) == said and there != ROOT else "`bone move` says what is different"
        print(f"This app was made with Bone Native {said}, and this is {doctor.VERSION}. {other}.", file=sys.stderr)
    except (OSError, UnicodeDecodeError):
        pass                                    # never a reason to stop


# ---------------------------------------------------------------- versions on GitHub


def ask(url, most=MOST):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bone"}), timeout=120) as answer:
            data = answer.read(most + 1)
    except urllib.error.HTTPError as error:
        raise Wrong(f"GitHub answered {error.code} for {url}" + (". It allows 60 questions an hour from one address: try again later" if error.code in (403, 429) else ""))
    except OSError as error:
        raise Wrong(f"GitHub does not answer: {getattr(error, 'reason', error)}")
    if len(data) > most:
        raise Wrong(f"{url} is larger than a Bone Native can be.")
    return data


def releases():
    """{version: what GitHub says about it}, the newest first."""
    found = [(VERSION.fullmatch(r["tag_name"]), r) for r in json.loads(ask(RELEASES)) if not r["draft"]]
    return dict(sorted(((m[1], r) for m, r in found if m), key=lambda one: number(one[0]), reverse=True))


def package(version, release):
    """The bytes of a release, looked at against every checksum that was published."""
    files = {a["name"]: a for a in release["assets"]}
    name = f"bone-native-{version}.zip"
    if name not in files:
        raise Wrong(f"The release {version} has no file {name}.")
    data = ask(files[name]["browser_download_url"])
    sums = {}
    if str(files[name].get("digest") or "").startswith("sha256:"):
        sums["GitHub"] = files[name]["digest"][7:]
    if name + ".sha256" in files:
        sums[name + ".sha256"] = ask(files[name + ".sha256"]["browser_download_url"], 10_000).decode("utf-8", "replace").split()[0]
    have = hashlib.sha256(data).hexdigest()
    for who, wants in sums.items():
        if wants.lower() != have:
            raise Wrong(f"{name} is not what was published: {who} says {wants}, and this has {have}. Nothing was kept.")
    print(f"  {len(data) / 1e6:.1f} MB, " + (f"checksum as published ({' and '.join(sums)})" if sums else "and no checksum was published for it"))
    return data


def unpack(data, to):
    """The one folder of a package becomes `to`. Either all of it is there afterwards, or nothing."""
    to.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=to.parent, prefix=".bone-") as folder, zipfile.ZipFile(io.BytesIO(data)) as pack:
        tops = set()
        for one in pack.infolist():
            parts = pathlib.PurePosixPath(one.filename.replace("\\", "/")).parts
            # A link in it could lead anywhere.
            if not parts or ".." in parts or one.filename.startswith(("/", "\\")) or ":" in one.filename or one.external_attr >> 16 & 0o170000 == 0o120000:
                raise Wrong(f"The package has a file {one.filename}, which would not stay in its folder.")
            tops.add(parts[0])
        if len(tops) != 1:
            raise Wrong("The package is not one folder.")
        for one in pack.infolist():
            file = pathlib.Path(pack.extract(one, folder))
            # Python leaves out that `bin/bone` may be run.
            if one.external_attr >> 16 & 0o111 and file.is_file():
                file.chmod(0o755)
        put(pathlib.Path(folder) / tops.pop(), to)


def get(version, into):
    """The folder with that version: this one, one that is beside it already, or a new one from GitHub."""
    # A copy from git may be further than its number says, so it is never taken for the release.
    if version == doctor.VERSION and not (ROOT / ".git").exists():
        return ROOT
    to = into / f"bone-native-{version}"
    if version_of(to) == version:
        print(f"Bone Native {version} is in {to} already")
        return to
    if to.exists():
        raise Wrong(f"{to} is there and is not Bone Native {version}. Give it another name, or say --into FOLDER.")
    all_ = releases()
    if version not in all_:
        raise Wrong(f"There is no release {version}. There are: {', '.join(all_)}")
    print(f"Getting Bone Native {version}")
    unpack(package(version, all_[version]), to)
    if version_of(to) != version:
        shutil.rmtree(to, ignore_errors=True)
        raise Wrong(f"The package says that it is another version than {version}, so it was thrown away.")
    print(f"  in {to}")
    return to


# ---------------------------------------------------------------- what changes for this app


def uses(app):
    """The app's own code without comments, and the keys of its Info.plist."""
    from live import files
    code = "\n".join(re.sub(r"//.*", "", f.read_text("utf-8", errors="replace")) for f in files(app) if f.suffix == ".blood" and f.name != "package.blood")
    return code, set(plistlib.loads((app / "Info.plist").read_bytes()))


def concerns(line, code, keys):
    """The names in a line of the changes that the app uses, such as `v.web` or `BoneUpdateAuto`."""
    out = []
    for name in re.findall(r"`([^`]+)`", line):
        call = re.match(r"(?:v|cmds|t)\.(\w+)", name)
        if call and re.search(rf"\.{call[1]}\b", code) or re.fullmatch(r"bone\.\w+", name) and re.search(rf"\b{re.escape(name)}\b", code) \
                or re.match(r"Bone\w+$|NS\w+$", name) and name in keys or re.fullmatch(r"[a-z]+(_[a-z]+)+", name) and re.search(rf"\b{name}\b", code):
            out.append(name)
    return out


def changes(notes, code, keys):
    """The lines of a release's notes that count for this app: those for everybody who moves, and those that name what it uses."""
    all_, mine, head = [], [], ""
    for line in notes.replace("\r", "").splitlines():
        bold = re.match(r"\*\*([^*]+)\*\*", line)
        if bold:
            head = bold[1].strip(": ")
        text = line.strip()
        if head.startswith("If your app") and bold or re.match(r"(Security|Changed|Renamed|Removed)", head) and text.startswith("- ") and not concerns(text, code, keys):
            all_.append(text)
        elif text.startswith("- ") and (names := concerns(text, code, keys)):
            mine.append(f"{text}  [{', '.join(dict.fromkeys(names))}]")
    return all_, mine


def short(text, most=260):
    text = text.replace("**", "").removeprefix("- ")
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + " ..."


def show(app):
    now, before = read(app)
    from_ = now or version_of(place(app)) or doctor.VERSION
    print(f"This app {'was made' if now else 'is'} with Bone Native {from_}" + (f", and this command is {doctor.VERSION}." if from_ != doctor.VERSION else "."))
    if before:
        print(f"Before it had {before[-1][0]}: bone move back")
    all_ = releases()
    for version, r in all_.items():
        print(f"  {version:<8} {r['published_at'][:10]}{'  for trying' if r['prerelease'] else ''}{'  this app' if version == from_ else ''}")
    newer = [v for v in all_ if number(v) > number(from_)]
    if not newer:
        print("There is no newer one.")
        return 0
    code, keys = uses(app)
    for version in reversed(newer):
        notes = all_[version]["body"] or ""
        everybody, mine = changes(notes, code, keys)
        blood = re.search(r"Needs Blood (\d+\.\d+\.\d+)", notes)
        print(f"\nBone Native {version}" + (f", needs Blood {blood[1]}" + ("" if blood[1] == doctor.BLOOD else f" instead of {doctor.BLOOD}") if blood else ""))
        for title, lines in (("What names something that this app uses:", mine), ("For everybody:", everybody)):
            if lines:
                print("  " + title)
                print("\n".join("  - " + short(line) for line in lines))
        if not everybody and not mine:
            print("  Nothing in its notes names what this app uses.")
        print(f"  All of it: {all_[version]['html_url']}")
    if keys & {"BoneUpdateURL", "BoneUpdateKey"}:
        print("\nThis app takes updates without a store. The one that people have takes none that is made with another Bone Native, so bring a new version into the stores first.")
    print(f"\nTo try it, and to move when all is well: bone move {newer[0]}")
    return 0


# ---------------------------------------------------------------- moving


def way(from_, to):
    """A path as package.blood wants it."""
    try:
        return pathlib.PurePath(os.path.relpath(to, from_)).as_posix()
    except ValueError:
        raise Wrong(f"{to} is on another drive than the app, and Blood wants both on one. Say --into with a folder on the drive of the app.")


def pointed(app, folder):
    """The files of the app as they are with the Bone Native in `folder`: {file: bytes}. Nothing is written here."""
    old, out = place(app), {}
    if not old:
        raise Wrong("package.blood does not say where bone is, as `Dep { name: \"bone\", source: .Path { path: \"..\" } }`, so there is nothing to point elsewhere.")

    def other(found):
        there = (app / found[2]).resolve()
        if not there.is_relative_to(old):
            return found[0]
        new = folder / there.relative_to(old)
        # What only the old one has stays as it is, and then `bone check` says so.
        return found[1] + way(app, new) if new.exists() else found[0]
    file = app / "package.blood"
    out[file] = PATHS.sub(other, file.read_bytes().decode("utf-8")).encode()
    guide = app / "AGENTS.md"
    if guide.is_file():
        text, was = guide.read_bytes().decode("utf-8"), way(app, old)
        # Only the whole path between the signs for code. A bare `..` could mean anything.
        out[guide] = re.sub(rf"`{re.escape(was)}(?=[/`])", lambda _: "`" + way(app, folder), text).encode() if was.strip("./") else guide.read_bytes()
    return out


def point(app, folder, version, before):
    new = {**pointed(app, folder), app / FILE: written(version, before).encode()}
    old = {file: file.read_bytes() if file.is_file() else None for file in new}
    try:
        for file, data in new.items():
            if data != old[file]:
                file.write_bytes(data)
    except OSError as error:
        for file, data in old.items():
            if data is not None:
                file.write_bytes(data)
        raise Wrong(f"{error}. The app is as it was.")
    return [file.name for file, data in new.items() if data != old[file]]


def tried(app, folder, version):
    """Runs the check and the tests of that version on the app, which stays as it is. True when all is well."""
    if not app.is_relative_to(folder):
        return run(app, folder, version)        # tools/names.py makes a copy that fits
    # An app inside the folder of Bone Native is built where it is, so a copy beside it gets the new way already now.
    with tempfile.TemporaryDirectory(dir=app.parent, prefix="bone-trying-") as there:
        there = pathlib.Path(there)
        shutil.copytree(app, there, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".*", "build", "recordings"))
        for file, data in pointed(app, folder).items():
            (there / file.name).write_bytes(data)
        return run(there, folder, version)


def run(app, folder, version):
    tool = folder / "tools/bone.py"
    jobs = [("check", "It compiles for both phones, and has what it needs"), ("test", "Its tests")]
    if '"check"' not in tool.read_text("utf-8"):
        print(f"  Bone Native {version} has no `bone check` yet, so only the tests run. They compile the app for this computer, and not for the phones")
        jobs = jobs[1:]
    for what, title in jobs:
        begun = time.time()
        done = subprocess.run([sys.executable, str(tool), what, str(app)], cwd=app, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(f"  {'ok   ' if not done.returncode else 'WRONG'}  {title}, {time.time() - begun:.0f} s", flush=True)
        if done.returncode:
            text = re.sub(r"\x1b\[[0-9;]*m", "", done.stdout + "\n" + done.stderr).strip()
            print("\n".join("         " + line for line in text.splitlines()[-40:]))
            return False
    return True


def blood_of(folder):
    found = re.search(r'^BLOOD = "([\d.]+)"', (folder / "tools/doctor.py").read_text("utf-8"), re.M)
    return found and found[1]


def command(folder):
    return f'"{folder / "bin/bone"}"' if " " in str(folder) else str(folder / "bin/bone")


def after(app, folder, version, files):
    print(f"The app is with Bone Native {version} now. Changed: {', '.join(files) or 'nothing'}.")
    if folder != ROOT:
        print(f"From now on its command is {command(folder)}. Put that folder on your PATH, or this one goes on and says so each time.")


def move(app, folder, version):
    now, before = read(app)
    old = place(app)
    if old == folder:
        if now != version:
            point(app, folder, version, before)
        print(f"The app is with Bone Native {version} already.")
        return 0
    pointed(app, folder)                        # what cannot be done is said before the long part
    wants = blood_of(folder)
    said = doctor.hear(*doctor.blood(), "--version") if doctor.blood() else None
    if wants and wants not in (said or ""):
        raise Wrong(f"Bone Native {version} needs Blood {wants}, and this computer has {said or 'none'}. Get it first: https://github.com/anomalyco/blood/releases/tag/v{wants}\nThe app is as it was.")
    print(f"Trying the app with Bone Native {version}")
    if not tried(app, folder, version):
        print(f"\nSo the app stays with {now or version_of(old) or 'the one it has'}, and nothing in it was changed. The new one stays in {folder}.")
        print(f"What only got another name: {command(folder)} upgrade --show")
        return 1
    # Without a version in the file and without the old folder nobody could say where `back` is.
    was = now or version_of(old)
    files = point(app, folder, version, [*before, (was, way(app, old))] if was else before)
    after(app, folder, version, files)
    if was:
        mine = "bone" if (folder / "tools/move.py").is_file() else command(ROOT)
        print(f"Back again: {mine} move back")
    return 0


def back(app, into):
    now, before = read(app)
    if not before:
        raise Wrong("This app has had no other version that it remembers.")
    version, where = before[-1]
    folder = (app / where).resolve()
    if version_of(folder) != version:
        print(f"Bone Native {version} is no longer in {folder}, so it is fetched again")
        folder = get(version, into)
    after(app, folder, version, point(app, folder, version, before[:-1]))
    return 0


def main(words, take_app):
    if "--help" in words or "-h" in words:
        print(__doc__)
        return 0
    into = ROOT.parent
    if "--into" in words[:-1]:
        at = words.index("--into")
        into = pathlib.Path(words[at + 1]).resolve()
        del words[at:at + 2]
    what = words.pop(0) if words and (words[0] in ("back", "here") or VERSION.fullmatch(words[0])) else ""
    app = take_app(words)
    if words:
        raise Wrong(f"bone move does not know {' '.join(words)}. See: bone move --help")
    if not what:
        return show(app)
    if what == "back":
        return back(app, into)
    if what == "here":
        return move(app, ROOT, doctor.VERSION)
    version = VERSION.fullmatch(what)[1]
    return move(app, get(version, into), version)
