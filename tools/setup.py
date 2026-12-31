"""`bone setup`: fetches what this computer lacks for writing, testing and seeing apps, into one folder that can be deleted.

    bone setup                    what `bone doctor` misses for tests and the preview in the browser. Says what and how much, and asks
    bone setup --android          also what builds Android apps: Java, the Android SDK and NDK, and on Windows Git. About 1.2 GB more to load
    bone setup --c                on Windows also the headers for C, for apps with updates or with an add-on in C. 160 MB more
    bone setup --show             only says what it would do
    bone setup --yes              asks nothing, and so takes the licences that it names
    bone setup --to FOLDER        another folder. Without it %LOCALAPPDATA%\\BoneNative on Windows, else ~/.bone-native
    bone setup --no-path          leaves the PATH alone
    bone setup --off-path         takes the folder out of the PATH again. Then delete the folder, and all is gone

It never needs an administrator and starts no installer: everything is unpacked. tools/setup.json names each file with its checksum. tools/setup.ps1 and
tools/setup.sh are the first step on a new computer: they fetch a Python and Bone Native itself, and then call this."""
import argparse, hashlib, json, os, pathlib, platform, re, shutil, stat, subprocess, sys, tarfile, tempfile, time, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
WINDOWS, MAC = os.name == "nt", sys.platform == "darwin"
LIST = ROOT / "tools/setup.json"
# In the folder: which parts are there. It also tells the folder from any other.
MARK = "bone-setup.json"
SAID = {"python": "Python, for the tools of Bone Native", "blood": "Blood, the language", "clang": "Clang, which makes the programs", "windows": "Microsoft's libraries for programs on Windows",
        "c": "Microsoft's headers for C", "java": "Java, for Google's signing tool", "sdk": "the Android SDK", "ndk": "the Android NDK", "git": "Git with its bash, which runs the Android build"}
LICENCES = {"windows": "Microsoft's libraries: https://go.microsoft.com/fwlink/?LinkId=2179911 and https://aka.ms/WinSDKLicenseURL", "sdk": "the Android SDK: https://developer.android.com/studio/terms"}


def usual():
    """Not ~/.bone: the keys for updates are there, and this folder is one to delete."""
    if WINDOWS:
        return pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData/Local") / "BoneNative"
    return pathlib.Path.home() / ".bone-native"


def home():
    """The folder of an earlier setup, or None. BONE_HOME names it, or it is around Bone Native, or in the usual place. An empty BONE_HOME means none."""
    said = os.environ.get("BONE_HOME")
    places = [ROOT.parent, usual()] if said is None else [pathlib.Path(said)] if said else []
    return next((p for p in places if (p / MARK).is_file()), None)


def there(at):
    """The parts in that folder: their names, and where each is."""
    try:
        parts = json.loads((at / MARK).read_text("utf-8"))["parts"]
    except (OSError, ValueError, KeyError):
        return {}
    return {name: at / folder for name, folder in parts.items() if (at / folder).is_dir()}


def use():
    """tools/doctor.py calls this first, so that every tool finds what lies in the folder. Only this program and those that it starts see it.
    What the person has named by BLOOD, BLOOD_CC, LIB or ANDROID_HOME stays."""
    at = home()
    parts, front, back = there(at) if at else {}, [], []
    env = os.environ
    if "blood" in parts and "BLOOD" not in env:
        front.append(parts["blood"] / "bin")
    # On a Mac Apple's own makes the programs, and this one only the preview: see mac_wasm in tools/doctor.py.
    if "clang" in parts and not MAC and "BLOOD_CC" not in env:
        front.append(parts["clang"] / "bin")
    if "windows" in parts:
        env.setdefault("LIB", os.pathsep.join(str(parts["windows"] / "lib" / p) for p in ("vc", "um", "ucrt")))
    if "c" in parts:
        env.setdefault("INCLUDE", os.pathsep.join(str(parts["c"] / "include" / p) for p in ("vc", "ucrt", "shared", "um")))
    if "java" in parts:
        env["JAVA_HOME"] = str(parts["java"] / "Contents/Home" if MAC else parts["java"])
    if "sdk" in parts:
        env.setdefault("ANDROID_HOME", str(parts["sdk"]))
    if "git" in parts:
        back.append(parts["git"] / "cmd")
    now = env.get("PATH", "").split(os.pathsep)
    env["PATH"] = os.pathsep.join([str(p) for p in front if str(p) not in now] + now + [str(p) for p in back if str(p) not in now])


def system():
    """This computer as tools/setup.json calls it."""
    kind = {"AMD64": "x86_64", "x86_64": "x86_64", "arm64": "arm64", "ARM64": "arm64", "aarch64": "arm64"}.get(platform.machine(), platform.machine())
    return ("windows" if WINDOWS else "macos" if MAC else "linux") + "-" + kind


def wanted(android, c):
    """The parts that are missing here."""
    import doctor
    call = doctor.blood()
    said = doctor.hear(*call, "--version", cwd=ROOT) if call else None
    out = [] if re.search(rf"\b{re.escape(doctor.BLOOD)}\b", said or "") else ["blood"]
    if not doctor.wasm() or not MAC and not doctor.clang():
        out.append("clang")
        # Only a new Python can open the files of Clang.
        if sys.version_info < (3, 14):
            out.insert(0, "python")
    if WINDOWS and not (doctor.clang() and doctor.links()) and not os.environ.get("LIB"):
        out.append("windows")
    if c and WINDOWS and not os.environ.get("INCLUDE"):
        out.append("c")
    if android:
        sdk = doctor.sdk()
        out += [] if doctor.java()[1] >= 11 else ["java"]
        out += [] if sdk and doctor.newest(sdk / "build-tools") and doctor.newest(sdk / "platforms") else ["sdk"]
        # An SDK of the person's own, without an NDK, stays as it is: ours then comes whole.
        out += [] if doctor.ndk_clang() else ["ndk"] if "sdk" in out or sdk and home() and sdk.parent == home() else ["sdk", "ndk"] if "sdk" not in out else ["ndk"]
        out += ["git"] if WINDOWS and not doctor.bash() else []
    return out


def fetch(file, to, say=print):
    """Loads a file and compares its checksum. A file that is not the right one is thrown away."""
    kind = "sha256" if "sha256" in file else "sha1"
    for turn in range(3):
        try:
            sums, got, last = hashlib.new(kind), 0, 0.0
            request = urllib.request.Request(file["url"], headers={"User-Agent": "bone-setup"})
            with urllib.request.urlopen(request, timeout=60) as answer, open(to, "wb") as out:
                while piece := answer.read(1 << 20):
                    out.write(piece)
                    sums.update(piece)
                    got += len(piece)
                    if sys.stdout.isatty() and time.time() - last > 0.3:
                        last = time.time()
                        print(f"\r    {got / 1e6:.0f} of {file['size'] / 1e6:.0f} MB ", end="", flush=True)
            if sys.stdout.isatty():
                print("\r" + " " * 40 + "\r", end="")
        except OSError as error:
            if turn == 2:
                sys.exit(f"{file['url']} did not come: {error}. What is there already stays, so just run it again.")
            say(f"    broke off ({error}), again")
            time.sleep(2 * turn + 1)
            continue
        if sums.hexdigest() == file[kind]:
            return
        to.unlink()
        sys.exit(f"{file['url']} is not the file it should be: its {kind} is {sums.hexdigest()}, not {file[kind]}. Nothing of it was used.")


def inside(name, to):
    """Where a file of an archive belongs. None for one that would land outside."""
    path = (to / name).resolve()
    return path if path.is_relative_to(to.resolve()) else None


def unzip(file, to, place=lambda name: name):
    """`place` says where a file goes, or None for one that is not needed."""
    with zipfile.ZipFile(file) as pack:
        for one in pack.infolist():
            name = place(one.filename)
            path = inside(name, to) if name and not one.is_dir() else None
            if not path:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            mode = one.external_attr >> 16
            if stat.S_ISLNK(mode):
                target = pack.read(one).decode()
                if inside(pathlib.PurePosixPath(name).parent / target, to):
                    path.symlink_to(target)
                continue
            with pack.open(one) as src, open(path, "wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
            if mode & 0o111 and not WINDOWS:
                path.chmod(0o755)


def untar(pack, to, place=lambda name: name):
    for one in pack:
        name = place(one.name)
        path = inside(name, to) if name else None
        if not path or not (one.isfile() or one.issym() or one.islnk()):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if one.issym():
            if inside(pathlib.PurePosixPath(name).parent / one.linkname, to) and not path.is_symlink():
                path.symlink_to(one.linkname)
        elif one.islnk():
            other = place(one.linkname)
            if other and inside(other, to) and inside(other, to) != path:
                shutil.copy2(inside(other, to), path)
        else:
            with pack.extractfile(one) as src, open(path, "wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
            if one.mode & 0o111:
                path.chmod(0o755)


def below(name):
    """Without the first folder, which most archives have around everything."""
    return name.split("/", 1)[1] if "/" in name else None


def of_clang(name):
    """What we need of the packages of conda-forge, which are made for a folder with much else in it."""
    name = name[len("Library/"):] if name.startswith("Library/") else name
    # Some of them have the same library a second time at the top, and one of the two is only a link to the other.
    name = "bin/" + name if re.fullmatch(r"[\w.-]+\.dll", name) else name
    if re.fullmatch(r"bin/(clang-\d+|lld)(\.exe)?|bin/[\w.-]+\.dll|lib/clang/.+|lib/[\w.+-]+\.(so|dylib)[\w.]*|(info/)?licenses?/.+", name):
        return name
    return None


def of_windows(name):
    """Of Microsoft's packages: the libraries for x64, and with --c the headers."""
    for sign, to in ((r"Contents/VC/Tools/MSVC/[\d.]+/lib/x64/([\w.-]+\.lib)", r"lib/vc/\1"), (r"c/(um|ucrt)/x64/([\w.-]+\.lib)", r"lib/\1/\2"), (r"Contents/VC/Tools/MSVC/[\d.]+/include/(.+)", r"include/vc/\1"),
                     (r"c/Include/[\d.]+/(um|ucrt|shared)/(.+)", r"include/\1/\2")):
        if found := re.fullmatch(sign, name, re.I):
            return re.sub(r"^(lib|include)/(\w+)", lambda m: m[0].lower(), found.expand(to))
    return None


def unpack(part, file, to):
    name = file.name
    if name.endswith(".conda"):
        from compression import zstd
        with zipfile.ZipFile(file) as outer:
            inner = next(n for n in outer.namelist() if n.startswith("pkg-"))
            with outer.open(inner) as raw, zstd.open(raw) as plain, tarfile.open(fileobj=plain, mode="r|") as pack:
                untar(pack, to, of_clang)
    elif part in ("windows", "c"):
        unzip(file, to, of_windows)
    elif part in ("sdk", "ndk"):
        # Where Google's own sdkmanager would put it.
        into = {"build-tools": "build-tools/36.0.0", "platform-": "platforms/android-36", "platform-tools": "platform-tools", "android-ndk": "ndk/28.2.13676358"}
        folder = to / into[max((k for k in into if name.startswith(k)), key=len)]
        unzip(file, folder, below)
    elif name.endswith(".7z.exe"):
        # Git's own archive, which unpacks itself and changes nothing else.
        subprocess.run([str(file), "-y", f"-o{to}"], check=True, stdout=subprocess.DEVNULL)
    elif name.endswith(".zip"):
        whole = [n.split("/", 1)[0] for n in zipfile.ZipFile(file).namelist()]
        unzip(file, to, below if len(set(whole)) == 1 else lambda n: n)
    else:
        with tarfile.open(file, "r|*") as pack:
            # Blood's own for Macs and Linux has its programs at the top, and beside them the library that they look for there.
            untar(pack, to, (lambda n: "bin/" + n.removeprefix("./")) if part == "blood" else below)


def finish(part, to):
    """The names under which the programs are looked for."""
    if part == "clang":
        end = ".exe" if WINDOWS else ""
        clang = next((to / "bin").glob("clang-*"))
        clang.rename(to / f"bin/clang{end}")
        # One program that looks at its name. A second name for it costs no room, where the disk can do that.
        for name in ("wasm-ld", "lld-link", "ld.lld"):
            try:
                os.link(to / f"bin/lld{end}", to / f"bin/{name}{end}")
            except OSError:
                shutil.copy2(to / f"bin/lld{end}", to / f"bin/{name}{end}")
    if part == "blood" and not (to / "bin").is_dir():
        sys.exit("The archive of Blood looks different from before. Please tell us.")


def install(parts, at, files, say=print):
    folders = there(at) if (at / MARK).is_file() else {}
    parts_now = {name: path.name for name, path in folders.items()}
    at.mkdir(parents=True, exist_ok=True)
    for part in parts:
        say(f"  {SAID[part]}")
        to = at / files[part]["folder"]
        # The SDK and the NDK share a folder. Everything else begins empty, also after a try that broke off.
        fresh = part not in ("sdk", "ndk")
        work = at / (to.name + ".new") if fresh else to
        if fresh:
            shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=at) as folder:
            for file in files[part][system()]:
                here = pathlib.Path(folder) / file["url"].rsplit("/", 1)[1]
                fetch(file, here, say)
                unpack(part, here, work)
                here.unlink()
        finish(part, work)
        if fresh:
            shutil.rmtree(to, ignore_errors=True)
            work.rename(to)
        parts_now[part] = to.name
        # After each part, so that the next try goes on from here.
        (at / MARK).write_text(json.dumps({"about": "Made by `bone setup`. This whole folder can be deleted.", "parts": parts_now}, indent=1), "utf-8")


def rc_file():
    """The file that a new terminal reads on a Mac or Linux."""
    shell = pathlib.Path(os.environ.get("SHELL", "")).name
    return pathlib.Path.home() / (".zshrc" if shell == "zsh" else ".bash_profile" if shell == "bash" and MAC else ".bashrc" if shell == "bash" else ".profile")


SIGN = "  # Bone Native"


def on_path(folder, on=True, file=None):
    """Puts the folder on the PATH of this person, or takes it off. True when something changed."""
    if not WINDOWS:
        file = file or rc_file()
        old = file.read_text("utf-8") if file.is_file() else ""
        kept = "".join(line for line in old.splitlines(True) if not line.rstrip("\n").endswith(SIGN))
        quoted = str(folder).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`")
        new = kept + ("" if not kept or kept.endswith("\n") else "\n") + f'export PATH="{quoted}:$PATH"{SIGN}\n' if on else kept
        if new == old:
            return False
        file.write_text(new, "utf-8")
        return True
    import ctypes, winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            old, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            old, kind = "", winreg.REG_EXPAND_SZ
        new = changed(old, str(folder), on)
        if new == old:
            return False
        # The same kind as before, or entries such as %USERPROFILE% would end.
        winreg.SetValueEx(key, "Path", 0, kind, new)
    # So that a terminal opened from now on knows it.
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 3000, None)
    return True


def changed(old, folder, on):
    """A PATH of Windows with the folder in front, or without it. Everything else stays letter for letter."""
    same = lambda a: a.strip().strip('"').rstrip("\\/").lower() == folder.rstrip("\\/").lower()
    words = old.split(";") if old else []
    if on:
        return old if any(same(w) for w in words) else ";".join([folder, *words])
    return ";".join(w for w in words if not same(w))


def yes(question):
    """Also when the script itself came through a pipe, as with `curl .. | sh`."""
    try:
        if sys.stdin and sys.stdin.isatty():
            return input(question + " [Y/n] ").strip().lower() in ("", "y", "yes")
        with open("CONIN$" if WINDOWS else "/dev/tty") as keys:
            print(question + " [Y/n] ", end="", flush=True)
            return keys.readline().strip().lower() in ("", "y", "yes")
    except (OSError, EOFError):
        sys.exit("Nobody is here to ask. With --yes it goes on without asking.")


def main(words):
    p = argparse.ArgumentParser(prog="bone setup", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("android", "c", "show", "yes", "no-path", "off-path"):
        p.add_argument("--" + name, action="store_true")
    p.add_argument("--to", type=pathlib.Path)
    said = p.parse_args(words)
    if os.environ.get("SUDO_USER"):
        sys.exit("Without sudo, please: it would belong to another person then, and nothing here needs it.")
    at = (said.to or home() or usual()).resolve()
    if said.off_path:
        print("Taken out of the PATH." if on_path(ROOT / "bin", False) else "It was not in the PATH.")
        return 0
    if said.to:
        os.environ["BONE_HOME"] = str(at)
    use()
    import doctor
    files, here = json.loads(LIST.read_text("utf-8")), system()
    if at.is_dir() and any(at.iterdir()) and not (at / MARK).is_file() and not (at / "bone-native").is_dir():
        sys.exit(f"{at} has other things in it. Take an empty or a new folder.")
    parts = wanted(said.android, said.c)
    lost = [part for part in parts if here not in files[part]]
    if lost:
        sys.exit(f"There is no {' and no '.join(SAID[part] for part in lost)} for this computer ({here}). See: bone doctor")
    if parts:
        size = lambda part: sum(f["size"] for f in files[part][here]) / 1e6
        print(f"Into {at}, about {sum(map(size, parts)):.0f} MB to load:")
        for part in parts:
            print(f"  {size(part):5.0f} MB  {SAID[part]}")
        for part in parts:
            if part in LICENCES:
                print(f"With yes you take the licence of {LICENCES[part]}")
        if said.show:
            return 0
        if not said.yes and not os.environ.pop("BONE_SETUP_YES", "") and not yes("Go on?"):
            print("Nothing was changed.")
            return 1
        if parts[0] == "python":
            install(parts[:1], at, files)
            python = at / files["python"]["folder"] / ("python.exe" if WINDOWS else "bin/python3")
            return subprocess.run([str(python), str(ROOT / "tools/bone.py"), "setup", *words], env={**os.environ, "BONE_SETUP_YES": "1", "BONE_HOME": str(at)}).returncode
        install(parts, at, files)
        os.environ["BONE_HOME"] = str(at)
        use()
    else:
        print("Nothing is missing for tests and the preview" + (" and for Android apps" if said.android else ". Android apps need more: bone setup --android"))
        if said.show:
            return 0
    bin_ = ROOT / "bin"
    if not said.no_path and str(bin_).lower() not in os.environ.get("PATH", "").lower().split(os.pathsep):
        if said.yes or yes(f"Put {bin_} on your PATH, so that `bone` works everywhere?"):
            if on_path(bin_):
                print("`bone` works in every terminal that you open from now on.")
    elif said.no_path:
        print(f"The PATH stays as it is. The command is {bin_ / ('bone.cmd' if WINDOWS else 'bone')}")
    print()
    return 0 if doctor.tell() else 1
