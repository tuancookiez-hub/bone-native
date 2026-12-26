#!/usr/bin/env python3
"""Makes an app of your own and shows it: python tools/new.py ../my-app

It copies examples/hello, gives it your name, and starts tools/live.py: from then on every save shows on the phone at once.

    --name "My App"      the name below the icon. Without it, the name of the folder
    --id com.me.myapp    the id in the stores. It cannot change after the first release
    --no-run             only make it
"""
import argparse, os, pathlib, plistlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def missing():
    """What this computer lacks to show an app, by phone, in plain words."""
    say = {"iPhone": [], "Android": []}
    if sys.platform != "darwin":
        say["iPhone"].append("a Mac with Xcode")
    elif subprocess.run(["xcrun", "--find", "simctl"], capture_output=True).returncode:
        say["iPhone"].append("Xcode, opened once")
    for name, what in (("ANDROID_HOME", "the Android SDK"), ("ANDROID_NDK_HOME", "the Android NDK")):
        if not os.path.isdir(os.environ.get(name, "")):
            say["Android"].append(f"{what}, with {name} set to its folder")
    if not shutil.which("keytool"):
        say["Android"].append("a Java runtime with keytool")
    return say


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
    package.write_text(package.read_text("utf-8").replace("../../bone", bone), "utf-8", newline="\n")
    info = plistlib.loads((app / "Info.plist").read_bytes())
    info["CFBundleName"] = said.name or " ".join(w[0].upper() + w[1:] for w in words)
    info["CFBundleExecutable"] = "".join(w[0].upper() + w[1:] for w in words)
    info["CFBundleIdentifier"] = id_
    (app / "Info.plist").write_bytes(plistlib.dumps(info, sort_keys=False))
    print(f"{info['CFBundleName']} is in {app}. Your code is app.blood.")

    lacks = missing()
    if not shutil.which(os.environ.get("BLOOD", "blood").split()[0]):
        sys.exit("To run it you need Blood 0.0.23: bash tools/get-blood.sh, or https://github.com/anomalyco/blood/releases/tag/v0.0.23")
    if all(lacks.values()):
        print("To see it on a phone you need one of these:")
        for phone, what in lacks.items():
            print(f"  {phone}: " + "; ".join(what))
        return
    live = [sys.executable, str(ROOT / "tools/live.py"), str(app)]
    if said.no_run:
        print(f"To see it: python {os.path.relpath(live[1])} {said.folder}")
        return
    sys.exit(subprocess.run(live).returncode)


if __name__ == "__main__":
    main()
