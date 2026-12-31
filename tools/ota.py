#!/usr/bin/env python3
"""Updates of an app without a store.

    bone update keys [APP]                 makes your pair of keys, once, and says what belongs into the app's Info.plist
    bone update build [APP] -o FILE.wasm   only makes the module of an update
    bone update publish FOLDER [APP]       makes an update and puts it into FOLDER. Any web server can show that folder
        --note "Larger buttons"            a line about it, which the app can show
        --with look.blood=look-1.txt       another file in the place of one of the app's, for this update only. Both are named from the app's folder
        --again 2                          brings update 2 back, under a new number
        --store                            brings the version from the store back, under a new number
        --number 7                         this number instead of the next one
    bone update serve FOLDER [--port 8377] shows the folder to a simulator or an emulator on this computer, for trying it

APP is the folder of an app. Without it, the app you are in.
The keys are in ~/.bone/keys, one folder for each app. --keys FOLDER or BONE_UPDATE_KEYS names another place. Whoever has the private key can put
code into your app on every phone, and without it you can publish no more updates: keep a copy in a safe place, and never put it into the project."""
import argparse, base64, functools, hashlib, http.server, os, pathlib, plistlib, re, shutil, subprocess, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor

ROOT = doctor.ROOT
# As in bone/ota_ship.blood.
MOST, NOTE_MOST, NUMBER_MOST = 16_000_000, 4096, 4_000_000_000
KEY_HEAD = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d03010703420004")


def openssl(*words, data=None, ask=False):
    """Runs OpenSSL, or the LibreSSL that a Mac has. Git for Windows brings one along. With `ask` only whether it said yes."""
    program = shutil.which("openssl")
    if not program and (git := shutil.which("git")):
        places = [up / part for up in pathlib.Path(git).resolve().parents for part in ("mingw64/bin/openssl.exe", "usr/bin/openssl.exe")]
        program = next((str(p) for p in places if p.is_file()), None)
    if not program:
        sys.exit("This needs the program openssl. On Windows it comes with Git, on Linux with the package openssl, and a Mac has it.")
    done = subprocess.run([program, *map(str, words)], input=data, capture_output=True)
    if ask:
        return done.returncode == 0
    if done.returncode:
        sys.exit(f"openssl {words[0]}: {done.stderr.decode('utf-8', 'replace').strip()[-500:]}")
    return done.stdout


# The keys.

def app_info(app):
    return plistlib.loads((app / "Info.plist").read_bytes())


def key_folder(app, said):
    """Where the keys of this app are. Never inside a project."""
    home = said or os.environ.get("BONE_UPDATE_KEYS")
    folder = pathlib.Path(home).expanduser().resolve() if home else pathlib.Path.home() / ".bone/keys" / app_info(app)["CFBundleIdentifier"]
    for up in (folder, *folder.parents):
        # Some people keep their whole home folder in git. There `keys` hides its own folder from it.
        if up in (ROOT, app) or up != pathlib.Path.home() and (up / ".git").exists():
            sys.exit(f"{folder} is inside the project {up}, and from there the private key would soon be on the internet. Take another place.")
    return folder


def public_of(private):
    """The public half as one line."""
    der = openssl("pkey", "-in", private, "-pubout", "-outform", "DER")
    if len(der) != 91 or not der.startswith(KEY_HEAD):
        sys.exit(f"{private} is no key of the kind P-256. `bone update keys` makes the right one.")
    return base64.b64encode(der).decode()


def keys(app, said):
    folder = key_folder(app, said)
    private = folder / "private.pem"
    if private.exists():
        print(f"You have keys already, in {folder}. They stay as they are.")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            folder.chmod(0o700)
        (folder / ".gitignore").write_text("*\n")
        # First under another name: a broken key must not look like one.
        part = folder / "private.part"
        os.close(os.open(part, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600))
        openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", part)
        public_of(part)
        os.replace(part, private)
        print(f"Your keys are in {folder}. Keep a copy of private.pem in a safe place: without it there are no more updates for this app,\n"
              "and whoever has it can put code into the app on every phone.")
    print("\nThis goes into the Info.plist of the app:\n\n"
          f"<key>BoneUpdateKey</key><string>{public_of(private)}</string>\n"
          "<key>BoneUpdateURL</key><string>https://YOUR-SERVER/updates</string>")
    print("On Android, <key>BoneUpdateAuto</key><true/> lets the framework ask by itself. Leave it out if the app asks with v.updates.")
    return 0


# The note. bone/ota_ship.blood reads it, and it must be exactly this.

def note_text(number, app, fits, file, data, note):
    size, sha = (len(data), hashlib.sha256(data).hexdigest()) if file else (0, "none")
    text = f"bone update 1\nnumber {number}\napp {app}\nfits {fits}\nfile {file or 'none'}\nsize {size}\nsha256 {sha}\nnote {note}\n"
    return text.encode()


def signed(text, private):
    sign = openssl("dgst", "-sha256", "-sign", private, data=text)
    whole = text + b"sign " + base64.b64encode(sign) + b"\n"
    if len(whole) > NOTE_MOST:
        sys.exit("The line for people is too long.")
    return whole


def is_from(whole, public):
    """Whether a note was signed with the other half of this key."""
    text, _, sign = whole.rpartition(b"sign ")
    try:
        sign = base64.b64decode(sign.strip(), validate=True)
    except ValueError:
        return False
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        (t / "key.pem").write_text("-----BEGIN PUBLIC KEY-----\n" + "\n".join(re.findall(".{1,64}", public)) + "\n-----END PUBLIC KEY-----\n")
        (t / "sign").write_bytes(sign)
        (t / "text").write_bytes(text)
        return openssl("dgst", "-sha256", "-verify", t / "key.pem", "-signature", t / "sign", t / "text", ask=True)


def facts(whole):
    """The lines of a note by their first word."""
    return dict(line.split(" ", 1) if " " in line else (line, "") for line in whole.decode().split("\n")[1:] if line)


# Building.

def laid_over(app, more, to):
    """A copy of the app with other files in the place of its own. `more` is a list such as look.blood=look-1.txt."""
    copy = pathlib.Path(to) / app.name
    shutil.copytree(app, copy, ignore=shutil.ignore_patterns(".*", "build"))
    for pair in more:
        old, _, new = pair.partition("=")
        if not (app / old).is_file() or not (app / new).is_file():
            sys.exit(f"--with {pair}: the app has no such files. It is written like look.blood=look-1.txt")
        shutil.copyfile(app / new, copy / old)
    return copy


def make_module(app, out, more=None):
    """The module of the app as it is now, and which native part it fits. tools/ota_module.py does the work."""
    script = ROOT / "tools/ota_module.py"
    if not script.is_file():
        sys.exit("tools/ota_module.py is missing, which makes the module.")
    with tempfile.TemporaryDirectory() as t:
        app = laid_over(app, more, t) if more else app
        done = subprocess.run([sys.executable, str(script), str(app), "-o", str(out)], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    said = done.stdout.strip().split("\n")
    if done.returncode or not out.is_file():
        sys.exit("The update could not be built.\n" + "\n".join(said[-40:]))
    if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", said[-1]):
        sys.exit(f"tools/ota_module.py did not say which native part the module fits, but: {said[-1][:200]}")
    return said[-1]


# Publishing.

def put(path, data):
    """Whole or not at all, because somebody may be reading."""
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    os.replace(part, path)


def publish(said, app):
    info, folder = app_info(app), said.folder.resolve()
    name, public = info["CFBundleIdentifier"], "".join(info.get("BoneUpdateKey", "").split())
    private = key_folder(app, said.keys) / "private.pem"
    if not private.is_file():
        sys.exit(f"There is no key in {private.parent}. `bone update keys` makes one.")
    if public_of(private) != public:
        if not said.other_key:
            sys.exit("The BoneUpdateKey in the app's Info.plist belongs to another key, so no phone would take this update. `bone update keys` says what must be there.")
        public = public_of(private)
    if "\n" in said.note or "\r" in said.note:
        sys.exit("The line for people is one line.")
    if sum(map(bool, (said.again, said.store, said.more))) > 1:
        sys.exit("--again, --store and --with do not go together.")

    # What is there now.
    last, before = folder / "update.txt", None
    if last.exists():
        whole = last.read_bytes()
        if not is_from(whole, public):
            sys.exit(f"{last} was signed with another key. Take another folder, or the right key.")
        before = facts(whole)
        if before["app"] != name:
            sys.exit(f"{folder} has the updates of {before['app']}. Each app needs a folder of its own.")
    least = max(int(before["number"]) if before else 0, info.get("BoneUpdateNumber", 0)) + 1
    number = said.number or least
    if not least <= number < NUMBER_MOST:
        sys.exit(f"The next number is {least}. Phones take only higher ones than they had.")

    folder.mkdir(parents=True, exist_ok=True)
    if said.store or said.again:
        if said.again:
            old = folder / f"update-{said.again}.txt"
            if not old.is_file() or not is_from(old.read_bytes(), public):
                sys.exit(f"{folder} has no update {said.again} of yours.")
            past = facts(old.read_bytes())
            file, fits = past["file"], past["fits"]
            if file == "none":
                sys.exit(f"Update {said.again} was the way back to the store's version. Use --store.")
            data = (folder / file).read_bytes() if (folder / file).is_file() else b""
            if hashlib.sha256(data).hexdigest() != past["sha256"]:
                sys.exit(f"{folder / file} is missing or has changed.")
        else:
            if not before:
                sys.exit("Nothing was published there yet, so every phone has the store's version.")
            file, fits, data = "", before["fits"], b""
    else:
        with tempfile.TemporaryDirectory() as t:
            module = pathlib.Path(t) / "module.wasm"
            fits = make_module(app, module, said.more)
            data = module.read_bytes()
        if data[:4] != b"\0asm":
            sys.exit("What tools/ota_module.py made is no WebAssembly.")
        if len(data) > MOST:
            sys.exit(f"The module has {len(data)} bytes, and phones take {MOST} at most.")
        file = f"update-{number}.wasm"

    whole = signed(note_text(number, name, fits, file, data, said.note), private)
    if not is_from(whole, public):
        sys.exit("The signature does not fit the key in Info.plist. Nothing was published.")
    # The note last, because phones ask for it first.
    if file and not said.again:
        put(folder / file, data)
    put(folder / f"update-{number}.txt", whole)
    put(last, whole)
    what = "the store's version" if said.store else f"update {said.again}" if said.again else f"{len(data):,} bytes"
    print(f"Update {number} of {name} is in {folder}: {what}")
    if before and before["fits"] != fits:
        print("Its native part is another one than that of the update before. Only the version of the app with this native part takes it: put that one\n"
              "into the stores first. Older ones keep the update they have.")
    print(f"Copy the folder to {info.get('BoneUpdateURL', 'your web server')}, update.txt last.")
    return 0


# Trying it on this computer.

class Quiet(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, form, *words):
        print("  " + form % words, flush=True)


def server(folder, port):
    # Only this computer: the emulator's 10.0.2.2 and the simulator's localhost both end here.
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(folder)))


def serve(said):
    folder = said.folder.resolve()
    if not folder.is_dir():
        sys.exit(f"{folder} is no folder")
    with server(folder, said.port) as s:
        port = s.server_address[1]
        print(f"{folder} is on port {port}, until you press Ctrl+C. Build the app for it with one of these before the command:\n"
              f"  BONE_UPDATE_LOCAL=http://localhost:{port}      the simulator\n"
              f"  BONE_UPDATE_LOCAL=http://10.0.2.2:{port}       the emulator\n"
              "Such an app is only for trying: it does not ask your server, and asks this computer without https.", flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def main(words, take_app):
    p = argparse.ArgumentParser(prog="bone update", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    kinds = p.add_subparsers(dest="what", required=True, metavar="keys | build | publish | serve")
    k = kinds.add_parser("keys")
    b = kinds.add_parser("build")
    b.add_argument("-o", dest="out", type=pathlib.Path, required=True)
    u = kinds.add_parser("publish")
    u.add_argument("folder", type=pathlib.Path)
    u.add_argument("--note", default="")
    u.add_argument("--number", type=int)
    u.add_argument("--again", type=int)
    u.add_argument("--store", action="store_true")
    # For apps that were built with BONE_UPDATE_KEY, to try things out without the real key.
    u.add_argument("--other-key", action="store_true", help=argparse.SUPPRESS)
    for one in (b, u):
        one.add_argument("--with", dest="more", action="append")
    for one in (k, u):
        one.add_argument("--keys")
    for one in (k, b, u):
        one.add_argument("app", nargs="?")
    s = kinds.add_parser("serve")
    s.add_argument("folder", type=pathlib.Path)
    s.add_argument("--port", type=int, default=8377)
    said, rest = p.parse_known_args(words)
    # Before Python 3.12, an app named after the options is left over.
    if len(rest) == 1 and not rest[0].startswith("-") and getattr(said, "app", "") is None:
        said.app = rest.pop()
    if rest:
        p.error("unrecognized arguments: " + " ".join(rest))
    if said.what == "serve":
        return serve(said)
    app = take_app([said.app] if said.app else [])
    if said.what == "keys":
        return keys(app, said.keys)
    if said.what == "publish":
        return publish(said, app)
    out = said.out.resolve()
    print(make_module(app, out, said.more))
    return 0


if __name__ == "__main__":
    import bone
    sys.exit(main(sys.argv[1:], bone.take_app))
