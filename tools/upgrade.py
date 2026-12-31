"""bone upgrade: gets an app ready for the Blood that Bone Native is made with.

    bone upgrade [APP]          says which Blood this computer has, and which one the app and Bone Native want. Then it shows what it would
                                change in the app, and changes it only after a yes
    bone upgrade [APP] --show   only shows it
    bone upgrade [APP] --yes    does not ask, for scripts

It changes names that only became others, from the lists that come with Blood, and from tools/renames.txt for Bone Native. Beside those lists it
knows nothing: what else a new version wants, `bone test` says afterwards. It installs nothing, and Blood itself stays as it is."""
import difflib, pathlib, re, shutil

import doctor
from addons import Wrong, sure
from live import files, plain

ROOT = doctor.ROOT


def number(text):
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def lists():
    """The folder with Blood's own lists, or None."""
    call = doctor.blood()
    for up in pathlib.Path(shutil.which(call[0]) or call[0]).resolve().parents if call else []:
        if (up / "share/blood/migrations").is_dir():
            return up / "share/blood/migrations"
    return None


def rules(since):
    """What has another name after the version `since`, and what only gets a remark: (version, old, new, remark)."""
    names, notes = [], []
    folder = lists()
    for file in sorted(folder.glob("to-*.blood"), key=lambda f: number(f.name)) if folder else []:
        version = file.stem[3:]
        if since and number(version) <= since or number(version) > number(doctor.BLOOD):
            continue
        text = file.read_text("utf-8")
        for old, new in re.findall(r'^\s*\.Rename \{ from: "([^"]+)", to: "([^"]+)", origin: \.Blood', text, re.M):
            names.append((version, old, new))
        for old, why in re.findall(r'^\s*\.Note \{ symbol: "([^"]+)", message: "((?:[^"\\]|\\.)*)"', text, re.M):
            notes.append((version, old, why.replace('\\"', '"')))
    for line in (ROOT / "tools/renames.txt").read_text("utf-8").splitlines():
        found = re.fullmatch(r"\s*([\d.]+)\s+(\S+)\s+->\s+(\S+)\s*", line)
        if found:
            names.append(("Bone Native " + found[1], found[2], found[3]))
        elif line.strip() and not line.startswith("#"):
            raise Wrong(f"tools/renames.txt has a line that says nothing: {line}")
    return names, notes


def pattern(old):
    """The name alone, and not as a part of a longer one or of another package's."""
    before = "" if old.startswith(".") else r"(?<![\w.])"
    return re.compile(before + re.escape(old) + ("" if old.endswith("(") else r"(?!\w)"))


def places(text, old):
    """Where a name is in the code itself: not in a text and not in a comment. In a text, what stands in ${ } is code that this does not see."""
    return [m.span() for m in pattern(old).finditer(plain(text))]


def renew(text, names):
    """The text with all new names, and which of them were needed."""
    used = []
    for version, old, new in names:
        for a, b in reversed(places(text, old)):
            text = text[:a] + new + text[b:]
            if (version, old, new) not in used:
                used.append((version, old, new))
    return text, used


def pin(app):
    """The version that the app itself asks for, in its package.blood. Most apps ask for none."""
    text = (app / "package.blood").read_text("utf-8")
    found = re.search(r'^\s*toolchain:\s*"([^"]+)"', plain_keeps(text), re.M)
    return found[1] if found else None


def plain_keeps(text):
    """Without comments, but with its texts."""
    return re.sub(r"^\s*//.*$", "", text, flags=re.M)


def main(words, take_app):
    if "--help" in words or "-h" in words:
        print(__doc__)
        return 0
    show, yes = "--show" in words, "--yes" in words
    words = [w for w in words if w not in ("--show", "--yes")]
    app = take_app(words)
    if words:
        raise Wrong(f"bone upgrade does not know {' '.join(words)}. See: bone upgrade --help")
    call = doctor.blood()
    said = re.search(r"\d+\.\d+\.\d+", doctor.hear(*call, "--version") or "") if call else None
    here, wants = said[0] if said else None, pin(app)
    print(f"Bone Native {doctor.VERSION} wants Blood {doctor.BLOOD}.")
    print(f"This computer has {'Blood ' + here if here else 'no Blood'}." + ("" if here == doctor.BLOOD else f" Get {doctor.BLOOD}: https://github.com/anomalyco/blood/releases/tag/v{doctor.BLOOD}"))
    print(f"The app asks for Blood {wants}." if wants else "The app asks for no version of its own, which is as it should be.")
    if here and number(here) < number(doctor.BLOOD):
        print("The lists of names come with Blood, so this one does not know the newest.")
    if not lists():
        print("No lists came with this Blood, so only the names of Bone Native are looked at.")

    names, notes = rules(number(wants) if wants else None)
    changes, needed, remarks = [], [], []
    for file in files(app):
        if file.suffix != ".blood" or file.name == "package.blood" or "addons" in file.relative_to(app).parts[:1]:
            continue
        # As it is, with its own ends of lines.
        old = file.read_bytes().decode("utf-8")
        new, used = renew(old, names)
        needed += [u for u in used if u not in needed]
        if new != old:
            changes.append((file, old, new))
        for version, name, why in notes:
            for a, _ in places(old, name):
                remarks.append(f"{file.relative_to(app).as_posix()}, line {old.count(chr(10), 0, a) + 1}: {name}: {why} (Blood {version})")
    if wants and wants != doctor.BLOOD:
        file = app / "package.blood"
        old = file.read_bytes().decode("utf-8")
        changes.append((file, old, re.sub(r'^(\s*toolchain:\s*")[^"]+', lambda m: m[1] + doctor.BLOOD, old, count=1, flags=re.M)))

    if remarks:
        print("\nThese need a thought of your own:\n  " + "\n  ".join(remarks))
    if not changes:
        print("\nNo name in the app has become another one." + (" Whether all of it still fits says: bone test" if here == doctor.BLOOD else ""))
        return 0
    print("\nThis would change:\n")
    for file, old, new in changes:
        name = file.relative_to(app).as_posix()
        print("\n".join(line.rstrip("\r\n") for line in difflib.unified_diff(old.splitlines(), new.splitlines(), name, name, "now", "then", n=1, lineterm="")))
    # A name may have gone to another package, which the app then has to name.
    deps = (app / "package.blood").read_text("utf-8")
    fresh = sorted({new.rsplit(".", 1)[0] for _, old, new in needed if not old.startswith((".", "bone.", "std.")) and new.rsplit(".", 1)[0] != old.rsplit(".", 1)[0]})
    fresh = [p for p in fresh if p and p.split(".")[0] not in ("std", "bone") and f'name: "{p.split(".")[0]}"' not in deps and f'name: "{p}"' not in deps]
    if fresh:
        print("\nSome names are in another package now. Afterwards run in the app: " + "; ".join(f"blood pkg add {p}" for p in fresh))
    if show:
        return 0
    print()
    if not sure(f"Change {len(changes)} file{'s' if len(changes) > 1 else ''}?", yes):
        print("Nothing was changed.")
        return 0
    for file, old, _ in changes:
        if file.read_bytes().decode("utf-8") != old:
            raise Wrong(f"{file} was changed meanwhile, so nothing was written. Try again.")
    for file, _, new in changes:
        file.write_bytes(new.encode())
    print(f"Changed: {', '.join(f.relative_to(app).as_posix() for f, _, _ in changes)}. Whether all of it fits says: bone test")
    return 0
