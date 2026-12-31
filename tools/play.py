"""Runs an app on a phone without installing it: `bone play` in the folder of the app, and Bone Player on the phone.

    bone play [APP]               shows a code for Bone Player, and brings the app again after each change. q ends
        --address 192.168.1.5     when this computer has several networks and the wrong one is chosen
        --port 8378               the port, 8378 without this
        --here                    only for a simulator or an emulator on this computer
        --once                    builds the app, says what the player lacks for it, and ends

Bone Player is examples/player: build it once, with `bone build`, and install it as an app of your own. Player and app must come from the same Bone Native.

The code has a secret that is new each time. The phone never sends it: the address of the files is made from it, and the note about the app is signed with
it, so nobody else in the network can put another app in its place. What is sent is not encrypted: who listens in the same network can read the app's code
(as WebAssembly), but no key and nothing else of this computer. See bone/ota_play.blood for the other side."""
import argparse, base64, hashlib, hmac, http.server, os, pathlib, plistlib, re, secrets, shutil, socket, subprocess, sys, tempfile, threading, time

import live, qr

ROOT = live.ROOT
PLAYER = ROOT / "examples/player"
TREE = ROOT / "build/play/tree"
OWN = ROOT / "build/ota/tree/own_parts.blood"

# How to call what an app may want and the player has not. All others are said by their name in tools/names.py.
WORDS = {"SHOP": "The shop", "SIGN": "Signing in", "ADDON": "Add-ons", "OWN_JAVA": "The app's own Java or Kotlin", "LATER": "Work in the background", "REFRESH": "Refreshing in the background",
         "AUDIO": "Sound files that go on in the background", "DEVICE_TRACK": "Apple's question about tracking", "CRASH": "Reports of crashes"}
# Keys that only say how an app is built or looks when it starts, and those that a part above speaks for.
QUIET = {"BoneAudio", "BoneRefresh", "BoneBackground", "BoneShop", "BoneApple", "BoneTrack", "BoneScreenshots"}


def parts_of(file):
    return set(re.findall(r"HAS_(\w+): bool = true", file.read_text("utf-8")))


def player_parts():
    """The parts of the player as `bone build` makes it from here, and its mark, worked out in a copy."""
    shutil.rmtree(TREE, ignore_errors=True)
    skip = shutil.ignore_patterns(".*", "build", "__pycache__")
    for folder in ("bone", "tools", "examples/player"):
        shutil.copytree(ROOT / folder, TREE / folder, ignore=skip)
    for door in ("entry", "droid"):
        (TREE / door).mkdir()
    done = live.run_all([sys.executable, TREE / "tools/names.py", TREE / "examples/player"], env={**os.environ, "BONE_OTA_INSIDE": "1"})
    if done.returncode:
        sys.exit((done.stderr or done.stdout).strip())
    return TREE / "bone/parts.blood"


def silent(app):
    """Whether the app's own `Sound` only gives back nothing."""
    code = "\n".join(re.sub(r"//.*", "", f.read_text("utf-8")) for f in live.files(app) if f.suffix == ".blood" and not f.name.endswith("_tests.blood"))
    body = re.search(r"fn Sound\.step\([^{]*\{(.*)", code, re.S)
    return not body or bool(re.match(r"\s*\(\s*0(?:\.0)?\s*,\s*0(?:\.0)?\s*\)\s*\}", body[1]))


def lacks(app, parts):
    """What the app asks for and the player does not have, in words for a person."""
    has, wants = parts_of(parts), parts_of(OWN)
    out = [WORDS.get(name, name.lower().replace("_", " ")) for name in sorted(wants - has - {"PLAY"})]
    info, mine = (plistlib.loads((folder / "Info.plist").read_bytes()) for folder in (app, PLAYER))
    keys = [k for k, v in info.items() if v and k not in mine and k not in QUIET and (k.endswith("UsageDescription") or k.startswith("Bone") and not k.startswith(("BoneUpdate", "BoneStart", "BoneIcon", "BoneCollects", "BoneTracks", "BoneReasons")))]
    if keys:
        out.append("Keys in Info.plist: " + ", ".join(sorted(keys)))
    if info.get("CFBundleURLTypes"):
        out.append("Links that open the app")
    if not silent(app):
        out.append("Live sound: the app is silent here")
    files = [f for f in live.files(app / "assets")] if (app / "assets").is_dir() else []
    if files:
        out.append("Its own pictures, fonts and files (the folder assets)")
    if any((app / folder).is_dir() for folder in ("ios", "android")):
        out.append("Its own code in the folders ios and android")
    return out


def my_address():
    """The address of this computer in the network that leads out. Nothing is sent for that."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def near(address):
    n = [int(x) for x in address.split(".")] if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", address) else []
    return len(n) == 4 and max(n) < 256 and (n[0] in (10, 127) or n[:2] == [192, 168] or n[0] == 172 and 16 <= n[1] <= 31 or n[:2] == [169, 254])


class Offer:
    """What the phone may fetch, and the secret of this session."""

    def __init__(self):
        self.secret = base64.b32encode(secrets.token_bytes(10)).decode()
        self.path = self.keyed(b"where").hex()[:32]
        self.note = self.app = b""

    def keyed(self, text):
        return hmac.new(self.secret.encode(), text, hashlib.sha256).digest()

    def put(self, name, fits, module, missing):
        plain = lambda text: re.sub(r"[\x00-\x1f]", " ", text).strip()
        note = (f"bone play 1\nname {plain(name)}\ncomputer {plain(socket.gethostname())}\nfits {fits}\nsize {len(module)}\nsha256 {hashlib.sha256(module).hexdigest()}\n"
                f"lacks {'|'.join(plain(m).replace('|', '/') for m in missing)}\n").encode()
        sign = hmac.new(self.keyed(b"sign"), note, hashlib.sha256).hexdigest()
        # Both at once, so that nobody gets the note of one and the app of the other.
        self.note, self.app = note + f"sign {sign}\n".encode(), base64.b64encode(module)


def serve(offer, address, port):
    class Door(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            _, _, rest = self.path.partition("/")
            path, _, what = rest.partition("/")
            data = {"note": offer.note, "app": offer.app}.get(what, b"") if hmac.compare_digest(path.encode(), offer.path.encode()) else b""
            self.send_response(200 if data else 404)
            for name, value in (("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")):
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)
            if data and what == "app":
                live.say(f"sent to {self.client_address[0]}")

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer((address, port), Door)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def make(app, parts):
    """The app's code as a module, with the parts of the player. Returns its mark and its bytes."""
    with tempfile.TemporaryDirectory() as folder:
        out = pathlib.Path(folder) / "app.wasm"
        done = live.run_all([sys.executable, ROOT / "tools/ota_module.py", app, "--any", "--parts", parts, "-o", out], cwd=ROOT)
        if done.returncode:
            raise live.Broken(re.sub(r"\x1b\[[0-9;]*m", "", done.stderr or done.stdout).strip())
        return done.stdout.strip().splitlines()[-1], out.read_bytes()


def main(app, words):
    asked = argparse.ArgumentParser(prog="bone play", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asked.add_argument("--address")
    asked.add_argument("--port", type=int, default=8378)
    asked.add_argument("--here", action="store_true")
    asked.add_argument("--once", action="store_true")
    said = asked.parse_args(words)
    address = "127.0.0.1" if said.here else said.address or my_address()
    if not near(address):
        sys.exit(f"{address} is no address of a network at home or at work, and Bone Player takes no other. Name one with --address")
    name = plistlib.loads((app / "Info.plist").read_bytes()).get("CFBundleName", app.name)
    parts, offer = player_parts(), Offer()

    def build():
        begun = time.time()
        try:
            fits, module = make(app, parts)
        except live.Broken as error:
            live.say(f"{error}\n          The phone still gets the app as it was before")
            return True
        missing = lacks(app, parts)
        offer.put(name, fits, module, missing)
        live.say(f"{name}: built in {time.time() - begun:.1f} seconds, {len(module) // 1024} KB")
        if missing:
            live.say("the player does not have:\n" + "\n".join(f"            {m}" for m in missing))
        return False

    was = live.look(app)
    meant = {n: live.sense(app / n) for n in was}
    wrong = build()
    if said.once:
        return 1 if wrong else 0
    try:
        port = serve(offer, address, said.port)
    except OSError as error:
        sys.exit(f"Nobody can listen at {address}:{said.port}: {error.strerror}. Another bone play may run. Take another --port")
    typed = f"{address}:{port} " + "-".join(offer.secret[i:i + 4] for i in range(0, 16, 4))
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n" + qr.draw(f"bone-play:{address}:{port}/{offer.secret}") + f"\n\n  In Bone Player, scan this or type:  {typed}\n", flush=True)
    if said.here:
        live.say(f"an emulator reaches this computer after: adb reverse tcp:{port} tcp:{port}")
    else:
        live.say("the phone must be in the same network. If the firewall of this computer asks, allow it for private networks only")
    live.say("save a file and press Run it again on the phone. q ends, and the code with it")
    keys = live.queue.Queue()
    threading.Thread(target=lambda: [keys.put(line.strip()) for line in sys.stdin], daemon=True).start()
    while True:
        time.sleep(0.1)
        if not keys.empty() and keys.get() == "q":
            return 0
        there = live.look(app)
        if there == was:
            continue
        while (later := live.look(app)) != there or time.sleep(0.1):
            there = later
        was, before = there, meant
        meant = {n: live.sense(app / n) for n in there if (app / n).is_file()}
        if wrong or any(before.get(n, "") != meant.get(n, "") for n in {*before, *meant}):
            wrong = build()
