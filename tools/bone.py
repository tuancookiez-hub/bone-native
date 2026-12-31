#!/usr/bin/env python3
"""One command for everything.

    bone new NAME                 makes an app in the folder NAME and shows it. Also: --name "My App", --id com.me.myapp, --no-run, --browser
    bone new NAME --starter list  begins with more than a counter: list, signin, tabs or shop. bone new --starters says what each one is
    bone dev [APP]                shows every change at once, in what is running. Also: android, sim or phone, and --device SERIAL
    bone dev --browser [APP]      the app in a phone frame in the browser, for its layout, taps and typing. Also: --no-open
    bone play [APP]               a code for Bone Player on your phone, which runs the app without installing it. See: bone play --help
    bone test [APP]               its tests, without a phone. What follows goes to `blood test`, for example -k "a tap"
    bone check [APP]              can it work on the phones people have? Compiles it for both, and compares what it uses with what each phone has. Also: --phone iphone-13
    bone replay FILE              makes a test of what `bone dev` has recorded. Also: --show, and bone replay --help
    bone build ios [APP]          for the simulator, or with --phone for a real iPhone
    bone build android [APP]      an .apk. --abis arm64-v8a,x86_64 says for which processors
    bone build android --bundle   an .aab for Google Play, signed with your key: BONE_KEY names its file, BONE_KEY_PASS is its password
    bone library ios [APP]        the app as one screen of an app in Swift: an .xcframework
    bone library android [APP]    the same for an app in Kotlin or Java: an .aar. Also: --abis
    bone update ...               updates of an app without a store. See: bone update --help
    bone add FOLDER [APP]         an add-on for the app: shows what it brings, and asks. Also: github:owner/repo@tag, and --yes for scripts
    bone remove NAME [APP]        takes it away
    bone addons [APP]             which add-ons the app has, and what each of them brings
    bone new-addon NAME           makes one of your own, in Blood. Also: --native for one with Swift and Java
    bone addon-libs FOLDER        writes the checksums of the libraries that your add-on for Android names
    bone upgrade [APP]            what a new version of Blood wants of the app: shows it, and corrects names after a yes. Also: --show and --yes
    bone slow [APP]               what makes the app slow, page by page, without a phone. See: bone slow --help
    bone crashes [APP]            the reports of crashes from all phones, the same fault in one line. Also: show N, serve. See: bone crashes --help
    bone publish [APP]            is it ready for the stores? Checks everything and sends nothing. Then: bone publish ios, bone publish android, for a test there
    bone publish pictures [APP]   pictures for the stores, from the browser preview. See: bone publish --help
    bone move [APP]               which versions of Bone Native there are, and what they change for this app. bone move VERSION takes it there, bone move back returns
    bone doctor                   what this computer lacks
    bone setup                    fetches what is missing for tests and the preview in the browser, into one folder. Also: --android, --show, --yes, and bone setup --help
    bone github [APP]             lets GitHub build the app for both phones after each push, without a Mac. A new app has it already
    bone version                  the version of Bone Native

APP is the folder of an app. Without it, the app you are in."""
import os, pathlib, plistlib, subprocess, sys, tempfile, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor
import move

ROOT = doctor.ROOT
# What tools/names.py and `blood pkg lock` write for the app at hand. Afterwards these are as before.
WRITTEN = ("package.lock", "workspace.blood", "bone/package.blood", "bone/parts.blood", "bone/wordbook.blood", "droid/package.blood", "entry/package.blood", "droid/addons.blood", "entry/addons.blood", "droid/own.blood", "entry/own.blood")


def is_app(folder):
    return (folder / "package.blood").is_file() and (folder / "Info.plist").is_file()


def take_app(words):
    app = which_app(words)
    move.tell(app)
    return app


def which_app(words):
    """The app that is named first in `words`, or else the one around the present folder. Takes it out of `words`."""
    if words and not words[0].startswith("-"):
        app = pathlib.Path(words.pop(0)).resolve()
        if not is_app(app):
            sys.exit(f"{app} is no app: it has no package.blood and Info.plist.")
        return app
    # Behind the options, as in `bone dev --browser my-app`. What follows one of these is its value, whatever folders there are.
    for at, word in enumerate(words):
        if not word.startswith("-") and words[at - 1] not in ("-k", "--device", "--name", "--port", "--address", "--phone", "--into", "--only") and is_app(pathlib.Path(word)):
            return pathlib.Path(words.pop(at)).resolve()
    here = pathlib.Path.cwd()
    for folder in (here, *here.parents):
        if is_app(folder):
            return folder
    sys.exit("There is no app here. Go into its folder, or name it: bone test ../my-app")


def run(words, **more):
    return subprocess.run([str(w) for w in words], cwd=ROOT, **more).returncode


def need(lack, what):
    if lack:
        sys.exit(f"{what} needs what this computer lacks:\n  " + "\n  ".join(lack))


def kept(work):
    """Does the work and puts the framework's own files back, so that its folder stays as it was."""
    before = {name: (ROOT / name).read_bytes() for name in WRITTEN if (ROOT / name).is_file()}
    try:
        return work()
    finally:
        for name, data in before.items():
            if not (ROOT / name).is_file() or (ROOT / name).read_bytes() != data:
                (ROOT / name).write_bytes(data)


def test(words):
    app = take_app(words)
    need(doctor.code()[1], "A test")
    import explain
    blood = doctor.blood()
    return kept(lambda: run([sys.executable, "tools/names.py", app], stdout=subprocess.DEVNULL) or run([*blood, "pkg", "lock"], stdout=subprocess.DEVNULL)
                or explain.run([*blood, "test", *words], ROOT))


def built(app, phone, kind, bundle):
    """Where the scripts put the app."""
    if phone == "ios":
        return ROOT / f"build/{kind}/{plistlib.loads((app / 'Info.plist').read_bytes())['CFBundleExecutable']}.app"
    return ROOT / f"build/android/{app.name[:1].upper()}{app.name[1:]}.{'aab' if bundle else 'apk'}"


def build(words):
    phone = words.pop(0) if words else ""
    if phone not in ("ios", "android"):
        sys.exit("bone build ios, or bone build android")
    env, real = doctor.settings(), False
    # Before the app or behind it, as people write it.
    if "--bundle" in words and phone == "android":
        words.remove("--bundle")
        env["BONE_BUNDLE"] = "1"
    if "--abis" in words[:-1] and phone == "android":
        at = words.index("--abis")
        env["BONE_ABIS"] = words[at + 1]
        del words[at:at + 2]
    if "--phone" in words and phone == "ios":
        words.remove("--phone")
        real = True
    app = take_app(words)
    if phone == "ios":
        script = ["tools/iphone.sh", "phone" if real else "sim", app.as_posix()]
        need(doctor.iphone()[1] + doctor.code()[1], "An iPhone app")
    else:
        if env.get("BONE_KEY"):
            # From where you are, because the build runs in another folder.
            env["BONE_KEY"] = pathlib.Path(env["BONE_KEY"]).resolve().as_posix()
        script = ["tools/android.sh", app.as_posix()]
        need(doctor.android()[1] + doctor.code()[1], "An Android app")
    if words:
        sys.exit(f"bone build {phone} does not know {' '.join(words)}. See: bone help")
    # The scripts write down when each of their large steps begins.
    with tempfile.TemporaryDirectory() as folder:
        steps = pathlib.Path(folder) / "steps.txt"
        env["BONE_STEPS"] = steps.as_posix()
        failed = kept(lambda: run([doctor.bash() or "bash", *script], env=env))
        if not failed:
            import weight
            made = built(app, phone, script[1] if phone == "ios" else "", "BONE_BUNDLE" in env)
            if made.exists():
                print("\n" + weight.show(made, steps.read_text("utf-8").splitlines() if steps.is_file() else [], time.time()))
    return failed


def library(words):
    phone = words.pop(0) if words else ""
    if phone not in ("ios", "android"):
        sys.exit("bone library ios, or bone library android")
    app, abis = take_app(words), []
    if phone == "ios":
        need(doctor.iphone()[1] + doctor.code()[1], "A library for the iPhone")
    else:
        if len(words) == 2 and words[0] == "--abis":
            abis, words = [words[1]], []
        need(doctor.android()[1] + doctor.code()[1], "A library for Android")
    if words:
        sys.exit(f"bone library {phone} does not know {' '.join(words)}. See: bone help")
    return kept(lambda: run([sys.executable, "tools/inside.py", phone, app, *abis], env=doctor.settings()))


def dev(words):
    if "--browser" in words:
        import browser
        words.remove("--browser")
        app = take_app(words)
        need(doctor.code()[1], "bone dev --browser")
        os.environ.update(doctor.settings())
        return browser.main(app, words)
    # `bone dev android` is a phone, unless there is an app of that name.
    phone = bool(words) and words[0] in ("android", "sim", "phone") and not is_app(pathlib.Path(words[0]))
    app = take_app([] if phone else words)
    need(doctor.code()[1], "bone dev")
    lack = doctor.missing()
    if all(lack.values()):
        sys.exit("To see an app you need one of these:\n" + "\n".join(f"  {phone}: " + "; ".join(what) for phone, what in lack.items()))
    return run([sys.executable, "tools/live.py", app, *words], env=doctor.settings())


def play(words):
    import play as player
    if words and words[0] in ("-h", "--help"):
        print(player.__doc__)
        return 0
    app = take_app(words)
    need(doctor.code()[1], "bone play")
    os.environ.update(doctor.settings())
    return player.main(app, words)


def update(words):
    import ota
    if words and words[0] in ("build", "publish"):
        need(doctor.code()[1], "An update")
    return kept(lambda: ota.main(words, take_app))


def addon(what, words):
    import addons
    try:
        if what in ("new-addon", "addon-libs"):
            return {"new-addon": addons.new, "addon-libs": addons.libs}[what](words)
        return {"add": addons.add, "remove": addons.remove, "addons": addons.list_all}[what](words, take_app)
    except addons.Wrong as error:
        sys.exit(str(error))


def main():
    what, words = (sys.argv[1] if len(sys.argv) > 1 else "help"), sys.argv[2:]
    if what in ("help", "-h", "--help"):
        print(__doc__)
        return 0
    if what == "new":
        # From where you are, because the new folder belongs there.
        return subprocess.run([sys.executable, str(ROOT / "tools/new.py"), *words], env=doctor.settings()).returncode
    if what in ("version", "--version"):
        print("Bone Native " + doctor.VERSION)
        return 0
    if what == "doctor":
        return 0 if doctor.tell() else 1
    if what == "setup":
        import setup
        return setup.main(words)
    if what == "github":
        import github
        return github.main(words, take_app)
    if what in ("add", "remove", "addons", "new-addon", "addon-libs"):
        return addon(what, words)
    if what == "upgrade":
        import addons, upgrade
        try:
            return upgrade.main(words, take_app)
        except addons.Wrong as error:
            sys.exit(str(error))
    if what == "check":
        import addons, fits
        need(doctor.code()[1], "A check")
        try:
            return fits.main(words, take_app, kept)
        except addons.Wrong as error:
            sys.exit(str(error))
    if what == "crashes":
        import crashes
        return crashes.main(words, take_app, is_app)
    if what == "slow":
        import slow
        return slow.main(words, take_app, need)
    if what in ("move", "publish"):
        import addons, publish
        try:
            return move.main(words, which_app) if what == "move" else publish.main(words, take_app, kept)
        except addons.Wrong as error:
            sys.exit(str(error))
    if what == "replay":
        import replay
        return replay.main(words, take_app)
    work = {"dev": dev, "test": test, "build": build, "library": library, "update": update, "play": play}.get(what)
    if not work:
        sys.exit(f"bone does not know {what}. See: bone help")
    return work(words)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
