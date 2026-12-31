"""What this computer can do with Bone Native, and what it lacks, in plain words. tools/bone.py and tools/new.py ask here."""
import os, pathlib, re, shlex, shutil, subprocess, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import setup

# What `bone setup` has fetched is found as if it were installed.
setup.use()
ROOT = pathlib.Path(__file__).resolve().parent.parent
WINDOWS, MAC = os.name == "nt", sys.platform == "darwin"
BLOOD = "0.0.28"
# Of Bone Native itself. tools/names.py writes it into the packages, and a release has the same as its tag.
VERSION = "0.2.0"


def hear(*words, cwd=None):
    """What a program says, or None when it is not there or fails."""
    try:
        done = subprocess.run([str(w) for w in words], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None if done.returncode else (done.stdout + done.stderr).strip()


def blood():
    """How Blood is called: BLOOD, or the one on the PATH."""
    call = shlex.split(os.environ.get("BLOOD", "blood"), posix=not WINDOWS)
    call = [word.strip('"') for word in call]
    found = shutil.which(call[0]) if call else None
    if not found and WINDOWS and "BLOOD" not in os.environ:
        # Where Blood's own installer puts it. The PATH is only new in windows that were opened afterwards.
        usual = local() / "Programs/Blood/bin/blood.exe"
        found = str(usual) if usual.is_file() else None
    return [found, *call[1:]] if found else None


def local():
    """The folder on Windows for the programs and data of one person."""
    return pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData/Local")


def programs():
    """The folders on Windows for the programs of everybody."""
    return [pathlib.Path(os.environ[n]) for n in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(n)] if WINDOWS else []


def clang():
    """The clang for programs on this computer, or None."""
    usual = [str(p / "LLVM/bin/clang.exe") for p in programs()]
    return next((c for c in [os.environ.get("BLOOD_CC") or "clang", *usual] if hear(c, "--version") is not None), None)


def mac_wasm():
    """The settings with which a Mac makes WebAssembly: Apple's clang cannot, that of `bone setup` and Homebrew's can. None when neither is there."""
    ours = setup.there(setup.home()).get("clang") if setup.home() else None
    if ours:
        return {"BLOOD_CC": str(ours / "bin/clang"), "BLOOD_WASM_LD": str(ours / "bin/wasm-ld")}
    for brew in ("/opt/homebrew/opt", "/usr/local/opt"):
        clang_, linker = pathlib.Path(brew, "llvm/bin/clang"), pathlib.Path(brew, "lld/bin/wasm-ld")
        if clang_.exists() and linker.exists():
            return {"BLOOD_CC": str(clang_), "BLOOD_WASM_LD": str(linker)}
    return None


def wasm():
    """Whether this computer can make the preview in the browser."""
    if MAC and "BLOOD_CC" not in os.environ:
        return bool(mac_wasm())
    here = clang()
    linker = os.environ.get("BLOOD_WASM_LD") or "wasm-ld"
    beside = here and shutil.which("wasm-ld", path=str(pathlib.Path(shutil.which(here) or here).resolve().parent))
    return bool(here and "wasm32" in (hear(here, "--print-targets") or "") and (shutil.which(linker) or beside or WINDOWS and any((p / "LLVM/bin/wasm-ld.exe").is_file() for p in programs())))


def links():
    """Whether Clang can make a program that runs here. For that it needs the system's own libraries, which it does not bring. A test is such a program."""
    with tempfile.TemporaryDirectory() as folder:
        code_, out = pathlib.Path(folder) / "a.c", pathlib.Path(folder) / "a.exe"
        code_.write_text("int main(void) { return 0; }\n")
        more = ["-fuse-ld=lld", "-Xclang", "--dependent-lib=msvcrt", "-Wl,/NODEFAULTLIB:libcmt"] if WINDOWS else []
        return hear(clang(), *more, code_, "-o", out) is not None and hear(out) is not None


def bash():
    """Git's own on Windows. The one on the PATH there may be that of WSL."""
    if not WINDOWS:
        return shutil.which("bash")
    git = shutil.which("git")
    for up in pathlib.Path(git).resolve().parents if git else []:
        if (up / "bin/bash.exe").is_file():
            return str(up / "bin/bash.exe")
    usual = [p / "Git/bin/bash.exe" for p in [*programs(), local() / "Programs"]]
    return next((str(p) for p in usual if p.is_file()), None)


def newest(folder):
    """The folder in it with the highest number, or None. tools/here.sh asks here too, so that a build takes the one that `bone doctor` names."""
    def number(path):
        # 36.1 comes after 36-ext19, which is 36 with more in it.
        found = re.search(r"(\d+(?:\.\d+)*)(.*)", path.name)
        return found and [[int(n) for n in re.findall(r"\d+", part)] for part in found.groups()]
    found = [p for p in folder.iterdir() if p.is_dir() and number(p)] if folder and folder.is_dir() else []
    return max(found, key=number, default=None)


def sdk():
    """The Android SDK: where the settings say, or where Android Studio puts it."""
    home = pathlib.Path.home()
    # The second is where Visual Studio puts it.
    usual = [local() / "Android/Sdk", *(p / "Android/android-sdk" for p in programs())] if WINDOWS else [home / "Library/Android/sdk"] if MAC else [home / "Android/Sdk"]
    said = [pathlib.Path(os.environ[n]) for n in ("ANDROID_HOME", "ANDROID_SDK_ROOT") if os.environ.get(n)]
    return next((p for p in [*said, *usual] if p.is_dir()), None)


def ndk():
    for name in ("ANDROID_NDK_HOME", "ANDROID_NDK_ROOT"):
        if os.environ.get(name) and pathlib.Path(os.environ[name]).is_dir():
            return pathlib.Path(os.environ[name])
    return newest(sdk() / "ndk") if sdk() else None


def ndk_clang():
    """The NDK's own clang for this computer, or None. One that was made for another system does not run here."""
    system = "windows-x86_64" if WINDOWS else "darwin-x86_64" if MAC else "linux-x86_64"
    file = ndk() / "toolchains/llvm/prebuilt" / system / ("bin/clang.exe" if WINDOWS else "bin/clang") if ndk() else None
    return file if file and file.is_file() else None


def javas():
    """The folders where a Java may be. Those with a whole JDK come first in each place."""
    yield os.environ.get("JAVA_HOME")
    on_path = shutil.which("java")
    yield on_path and pathlib.Path(on_path).resolve().parent.parent
    if not WINDOWS:
        yield "/Applications/Android Studio.app/Contents/jbr/Contents/Home" if MAC else "/opt/android-studio/jbr"
        return
    for at in [*(p / "Android/Android Studio" for p in programs()), local() / "Programs/Android Studio"]:
        yield at / "jbr"
    # Those that put themselves below Program Files, one folder for each version, and those of IntelliJ.
    makers = ("Eclipse Adoptium", "Java", "Microsoft", "Amazon Corretto", "Zulu", "BellSoft")
    for at in [*(p / maker for p in programs() for maker in makers), pathlib.Path.home() / ".jdks"]:
        if at.is_dir():
            yield from sorted((p for p in at.iterdir() if (p / "bin/javac.exe").is_file()), reverse=True)


def java():
    """The folder of a Java 11 or later, and its number. An older one is only named when there is no other."""
    old = (None, 0)
    for home in javas():
        # Java 8 calls itself 1.8.
        found = re.search(r'version "(?:1\.)?(\d+)', hear(pathlib.Path(home) / "bin/java", "-version") or "") if home else None
        if found and int(found[1]) >= 11:
            return pathlib.Path(home), int(found[1])
        if found and not old[1]:
            old = pathlib.Path(home), int(found[1])
    return old


def code():
    """For everything: a list of what is there, and one of what is missing."""
    have, lack = [f"Python {sys.version.split()[0]}"], []
    call = blood()
    said = hear(*call, "--version", cwd=ROOT) if call else None
    number = re.search(r"\d+\.\d+\.\d+", said or "")
    if number and number[0] == BLOOD:
        have.append(f"Blood {BLOOD}")
    elif number:
        have.append(f"Blood {number[0]}. Bone Native is made with {BLOOD}, so another version may refuse it")
    else:
        lack.append(f"Blood {BLOOD}: bone setup fetches it. Or have it on the PATH or named by BLOOD: https://github.com/anomalyco/blood/releases/tag/v{BLOOD}")
    # Blood makes its programs with Clang, also for a test.
    if clang():
        have.append("Clang")
    else:
        lack.append("Clang: bone setup fetches it. Or have it on the PATH or named by BLOOD_CC. " + ("On Windows: winget install LLVM.LLVM, and Visual Studio Build Tools with C++" if WINDOWS else "On a Mac: xcode-select --install" if MAC else "On Ubuntu: sudo apt install clang"))
    return have, lack


def iphone():
    if not MAC:
        return [], ["a Mac with Xcode. Apple's tools run on nothing else"]
    if hear("xcrun", "--find", "simctl") is None:
        return [], ["Xcode, opened once"]
    return [(hear("xcodebuild", "-version") or "Xcode").splitlines()[0]], []


def android():
    have, lack = [], []

    def one(there, name, missing):
        have.append(name) if there else lack.append(missing)

    home = sdk()
    one(home, f"Android SDK in {home}", "the Android SDK: bone setup --android fetches it and what else is missing here. Android Studio brings it too, or set ANDROID_HOME to its folder")
    if home:
        tools, platform = newest(home / "build-tools"), newest(home / "platforms")
        one(tools, f"build tools {tools and tools.name}", "the SDK's build tools: sdkmanager \"build-tools;36.0.0\"")
        one(platform, f"platform {platform and platform.name}", "one platform of the SDK: sdkmanager \"platforms;android-36\"")
    if home and tools and WINDOWS:
        # Folders are easily copied from WSL or a Mac, and nothing in them would start.
        one((tools / "aapt2.exe").is_file(), "aapt2.exe", f"the SDK's programs for Windows: {home} is one for another system")
    one(ndk(), f"Android NDK in {ndk()}", "the Android NDK (we use 28.2): sdkmanager \"ndk;28.2.13676358\", or set ANDROID_NDK_HOME to its folder")
    if ndk():
        one(ndk_clang(), "the NDK's clang", f"the NDK's clang for this computer: the one in {ndk()} is not whole, or for another system")
        if " " in str(ndk()):
            have.append("a space in the NDK's path. Google advises against that; if the build stops there, put the NDK elsewhere and set ANDROID_NDK_HOME")
    where, number = java()
    one(number >= 11, f"Java {number} in {where}", "Java 11 or later, for Google's signing tool" + (f". The one in {where} is Java {number}" if number else ""))
    one(bash(), "bash", "Git for Windows: its bash runs the build" if WINDOWS else "bash")
    return have, lack


def missing():
    """What this computer lacks to show an app, by phone."""
    return {"iPhone": iphone()[1], "Android": android()[1]}


def settings():
    """The environment for the scripts, with what was found in the usual places."""
    env = dict(os.environ)
    for name, at in (("ANDROID_HOME", sdk()), ("ANDROID_NDK_HOME", ndk())):
        if at:
            env[name] = at.as_posix()
    home, number = java()
    if number >= 11:
        env["JAVA_HOME"] = home.as_posix()
        env["PATH"] = str(home / "bin") + os.pathsep + env.get("PATH", "")
    # The scripts run with the Python that runs this.
    env["BONE_PYTHON"] = pathlib.Path(sys.executable).as_posix()
    here = clang()
    if here and pathlib.Path(here).is_absolute() and "BLOOD_CC" not in os.environ:
        env["PATH"] = str(pathlib.Path(here).parent) + os.pathsep + env.get("PATH", "")
    call = blood()
    if call and len(call) == 1:
        env["PATH"] = str(pathlib.Path(call[0]).parent) + os.pathsep + env.get("PATH", "")
    return env


def writing():
    """`code`, and whether Clang finds what a test is linked with. That takes a moment, so only `bone doctor` asks."""
    have, lack = code()
    if clang() and not links():
        lack.append("the system's libraries for programs, which a test needs: " + ("bone setup fetches them. Or Visual Studio Build Tools with C++" if WINDOWS else "xcode-select --install" if MAC else "on Ubuntu: sudo apt install gcc"))
    return have, lack


def browser():
    return (["Clang and a linker for WebAssembly"], []) if wasm() else ([], ["Clang and wasm-ld that make WebAssembly: bone setup fetches them" + (". Or: brew install llvm lld" if MAC else "")])


def tell():
    """Prints everything. True when apps can be written and tested here."""
    ready = True
    for title, (have, lack) in (("Writing and testing apps", writing()), ("Seeing them in the browser", browser()), ("Building for the iPhone", iphone()), ("Building for Android", android())):
        print(f"{title}: {'ready' if not lack else 'not possible here yet'}")
        for line in have:
            print(f"  there    {line}")
        for line in lack:
            print(f"  missing  {line}")
        ready = ready and not (lack and title.startswith("Writing"))
    return ready


if __name__ == "__main__":
    # python tools/doctor.py newest FOLDER
    if at := newest(pathlib.Path(sys.argv[2])):
        print(at.as_posix())
