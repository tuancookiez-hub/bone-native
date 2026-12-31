#!/usr/bin/env python3
"""Makes an app of your own and shows it: python tools/new.py ../my-app

It copies examples/hello or one of tools/starters, gives it your name, an AGENTS.md for coding agents and what GitHub needs to build it, and starts tools/live.py:
from then on every save shows on the phone at once.

    --starter shop       begins with more than a counter. --starters says which there are
    --name "My App"      the name below the icon. Without it, the name of the folder
    --id com.me.myapp    the id in the stores. It cannot change after the first release
    --browser            shows it in the browser, without a phone
    --no-run             only make it
    --no-github          without the files for GitHub. `bone github` brings them later
"""
import argparse, os, pathlib, plistlib, re, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor
import github

ROOT = doctor.ROOT
STARTERS = {
    "list": "notes: a list with search, a page for each, deleting with undo, saved on the phone",
    "signin": "signing in: a checked form, a session kept in the safe store, and what to say when something fails",
    "tabs": "three tabs with pages of their own, a list to tick, and settings that are saved",
    "shop": "a shop: products, a cart that stays, and a checkout without a real payment",
}
IGNORED = """# What a computer makes by itself, and keys, which never belong into a git.
build/
.DS_Store
*.p8
*.p12
*.keystore
*.jks
"""


def main():
    p = argparse.ArgumentParser(prog="bone new", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=pathlib.Path, nargs="?")
    p.add_argument("--name")
    p.add_argument("--id")
    p.add_argument("--starter", choices=STARTERS)
    for flag in ("starters", "browser", "no-run", "no-github"):
        p.add_argument("--" + flag, action="store_true")
    said = p.parse_args()
    if said.starters:
        for name, about in STARTERS.items():
            print(f"  {name:8}{about}")
        print("For example: bone new my-shop --starter shop. Without --starter it is a small counter.")
        return
    if not said.folder:
        p.error("which folder? For example: bone new my-app")
    app = said.folder.resolve()
    words = re.findall(r"[A-Za-z0-9]+", app.name)
    if not words or not words[0][0].isalpha():
        sys.exit("The folder's name must begin with a letter, for example my-app.")
    if app.exists() and (not app.is_dir() or any(app.iterdir())):
        sys.exit(f"{app} is there already. Take a new folder.")
    id_ = said.id or "com.example." + "".join(words).lower()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(\.[A-Za-z][A-Za-z0-9]*)+", id_):
        sys.exit("An id has parts of letters and digits with dots between them, for example com.me.myapp.")
    try:
        bone = pathlib.PurePath(os.path.relpath(ROOT / "bone", app)).as_posix()
    except ValueError:
        sys.exit("The app must be on the same drive as Bone Native.")

    app.mkdir(parents=True, exist_ok=True)
    source = ROOT / "tools/starters" / said.starter if said.starter else ROOT / "examples/hello"
    for name in ("app.blood", "app_tests.blood", "package.blood", "Info.plist"):
        shutil.copyfile(source / name, app / name)
    package = app / "package.blood"
    package.write_bytes(re.sub(rb'path: "(?:\.\./)+bone"', lambda _: f'path: "{bone}"'.encode("utf-8"), package.read_bytes()))
    (app / ".gitignore").write_bytes(IGNORED.encode())
    info = plistlib.loads((app / "Info.plist").read_bytes())
    info["CFBundleName"] = said.name or " ".join(w[0].upper() + w[1:] for w in words)
    info["CFBundleExecutable"] = "".join(w[0].upper() + w[1:] for w in words)
    info["CFBundleIdentifier"] = id_
    (app / "Info.plist").write_bytes(plistlib.dumps(info, sort_keys=False))
    # What a coding agent has to know, with the way to Bone Native from this app.
    guide = (ROOT / "tools/agents.md").read_text("utf-8").replace("{bone}", pathlib.PurePath(os.path.relpath(ROOT, app)).as_posix()).replace("{name}", info["CFBundleName"])
    (app / "AGENTS.md").write_bytes(guide.encode("utf-8"))
    whole = github.top(app)
    if said.no_github or whole and whole != app:
        # Another git around it is not ours to write into.
        (app / "bone.version").write_bytes(f"{doctor.VERSION}\n# The Bone Native that this app was made with. Keep it with the app.\n".encode())
        if whole and not said.no_github:
            print(f"The app is inside the git of {whole}. So that GitHub builds it: `git init` in the app, if it is to have one of its own, and then `bone github`")
    else:
        github.write(app, app)
    print(f"{info['CFBundleName']} is in {app}. Your code is app.blood, and AGENTS.md tells a coding agent how to work on it.")

    lacks = doctor.missing()
    if not doctor.blood():
        sys.exit(f"To run it you need Blood {doctor.BLOOD}: bone setup fetches it and what else is missing.")
    if said.browser and not said.no_run:
        sys.exit(subprocess.run([sys.executable, str(ROOT / "tools/bone.py"), "dev", "--browser", str(app)]).returncode)
    if all(lacks.values()):
        print("To see it in the browser, go into that folder and run: bone dev --browser")
        if said.no_run:
            return
        print("To see it on a phone you need one of these:")
        for phone, what in lacks.items():
            print(f"  {phone}: " + "; ".join(what))
        return
    live = [sys.executable, str(ROOT / "tools/live.py"), str(app)]
    if said.no_run:
        # The whole path: on Windows there is no other from one drive to the next.
        print(f'To see it: python "{live[1]}" "{app}"')
        return
    sys.exit(subprocess.run(live, env=doctor.settings()).returncode)


if __name__ == "__main__":
    main()
