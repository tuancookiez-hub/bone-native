#!/usr/bin/env python3
"""Makes an app of your own and shows it: python tools/new.py ../my-app

It copies examples/hello, gives it your name and an AGENTS.md for coding agents, and starts tools/live.py: from then on every save shows on the phone at once.

    --name "My App"      the name below the icon. Without it, the name of the folder
    --id com.me.myapp    the id in the stores. It cannot change after the first release
    --no-run             only make it
"""
import argparse, os, pathlib, plistlib, re, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor

ROOT = doctor.ROOT


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=pathlib.Path)
    p.add_argument("--name")
    p.add_argument("--id")
    p.add_argument("--no-run", action="store_true")
    said = p.parse_args()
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
    for name in ("app.blood", "app_tests.blood", "package.blood", "Info.plist"):
        shutil.copyfile(ROOT / "examples/hello" / name, app / name)
    package = app / "package.blood"
    package.write_bytes(package.read_bytes().replace(b"../../bone", bone.encode("utf-8")))
    info = plistlib.loads((app / "Info.plist").read_bytes())
    info["CFBundleName"] = said.name or " ".join(w[0].upper() + w[1:] for w in words)
    info["CFBundleExecutable"] = "".join(w[0].upper() + w[1:] for w in words)
    info["CFBundleIdentifier"] = id_
    (app / "Info.plist").write_bytes(plistlib.dumps(info, sort_keys=False))
    # What a coding agent has to know, with the way to Bone Native from this app.
    guide = (ROOT / "tools/agents.md").read_text("utf-8").replace("{bone}", pathlib.PurePath(os.path.relpath(ROOT, app)).as_posix()).replace("{name}", info["CFBundleName"])
    (app / "AGENTS.md").write_bytes(guide.encode("utf-8"))
    print(f"{info['CFBundleName']} is in {app}. Your code is app.blood, and AGENTS.md tells a coding agent how to work on it.")

    lacks = doctor.missing()
    if not doctor.blood():
        sys.exit(f"To run it you need Blood {doctor.BLOOD}: bash tools/get-blood.sh, or https://github.com/anomalyco/blood/releases/tag/v{doctor.BLOOD}")
    if all(lacks.values()):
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
