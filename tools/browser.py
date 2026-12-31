"""The app in a browser on this computer, for `bone dev --browser`: a phone frame in which one looks at the layout and tries taps, typing, pages and tabs,
without a simulator.

The app's code with the framework's own `Runtime` and `Layout` becomes a WebAssembly module, from tools/live/browser.blood. The page
(browser.html, .css and .js in tools/live) takes the place of the phone. Both are only for developing: the module is made in build/browser, no app has any
of it, and the page is served on 127.0.0.1 alone, below a key that is new each time."""
import argparse, http.client, json, mimetypes, os, pathlib, queue, re, sys, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser

import doctor
import live
import look_in

ROOT = live.ROOT
HERE = ROOT / "tools/live"
TREE = ROOT / "build/browser"
PARTS = {"form.blood": "bone/live_form.blood", "state.blood": "bone/live_state.blood", "browser.blood": "bone/live_browser.blood", "browser_door.blood": "browser/browser.blood"}
PACKAGE = """Package {
    name: "browser"
    version: "0.1.0"
    deps: [
        Dep { name: "bone", source: .Path { path: "../bone" }, allow_ffi: true }
        Dep { name: "app", source: .Path { path: "../PLACE" }, allow_ffi: true, caps: [.Fs] }
    ]
    ffi: Ffi { symbols: ["bone_browser_open", "bone_browser_call", "bone_browser_take"] }
}
"""


class Build(live.Build):
    """The development build of tools/live.py, in a folder of its own and for the browser in the place of a phone."""

    def __init__(self, app):
        super().__init__(app, 0, "")
        # `inside`: tools/names.py leaves the interpreter and the add-ons out.
        self.env = {**{k: v for k, v in os.environ.items() if k != "BONE_LIVE_MODULE"}, "BONE_OTA_INSIDE": "1"}
        self.tool = dict(os.environ)
        if sys.platform == "darwin" and "BLOOD_CC" not in self.tool:
            brew = doctor.mac_wasm()
            if not brew:
                sys.exit("Apple's compiler cannot make the preview. This one can, and is free: brew install llvm lld")
            self.tool.update(brew)

    def framework(self):
        here = {path.relative_to(ROOT) for folder in ("bone", "tools") for path in live.files(ROOT / folder) if path.name != "package.blood" and path.parent != HERE}
        for path in here:
            live.put(TREE / path, (ROOT / path).read_bytes())
        for path in list(live.files(TREE / "bone")) if (TREE / "bone").is_dir() else []:
            name = path.relative_to(TREE)
            if name not in here and name.as_posix() not in (*PARTS.values(), "bone/package.blood", "bone/live_types.blood"):
                path.unlink()
        for name, to in PARTS.items():
            live.put(TREE / to, (HERE / name).read_bytes())
        for door in ("entry", "droid"):
            (TREE / door).mkdir(exist_ok=True)

    def lock(self):
        done = live.run_all([sys.executable, "tools/names.py", "app"], cwd=TREE, env=self.env)
        if done.returncode:
            raise live.Broken((done.stderr or done.stdout).strip())
        # This is the whole app and no update of one.
        parts = TREE / "bone/parts.blood"
        parts.write_bytes(parts.read_bytes().replace(b"OTA_INSIDE: bool = true", b"OTA_INSIDE: bool = false"))
        space = TREE / "workspace.blood"
        place = re.search(r'"([^"]+)"\] \}', space.read_text("utf-8"))[1]
        space.write_bytes(f'Workspace {{ members: ["bone", "{place}", "browser"] }}\n'.encode())
        live.put(TREE / "browser/package.blood", PACKAGE.replace("PLACE", place))
        now = {path: path.read_bytes() for path in [space, *TREE.glob("*/package.blood"), *TREE.glob("build/app/package.blood")]}
        if now == self.locked and (TREE / "package.lock").is_file():
            return
        done = self.blood("pkg", "lock")
        if done.returncode:
            raise live.Broken(self.readable(done))
        self.locked = now

    def module(self):
        """The module of the app as it is now."""
        self.make(lambda: self.blood("build", "browser", "--dev", "--target", "wasm32-unknown-unknown", "--emit", "cdylib", "-o", "build/new.wasm", env=self.tool))
        return (TREE / "build/new.wasm").read_bytes()


def numbers():
    """The numbers of the framework for the page, read from its own code, so that they are never others there."""
    out = {}
    for path in sorted((ROOT / "bone").glob("*.blood")) + [HERE / "browser.blood"]:
        for name, value in re.findall(r"^(?:pub )?const ((?:OP|EV|T|K|S|C|E|V|A|TELL|BROWSER)_\w+|REORDER|NAME_COUNT): u32 = (\d+)$", path.read_text("utf-8"), re.M):
            out[name] = int(value)
    return "const N = " + json.dumps(out) + ";\n"


def faces(app):
    """The app's own fonts, by the names of their files."""
    fonts = [f for f in sorted((app / "assets/fonts").glob("*")) if f.suffix.lower() in (".ttf", ".otf")]
    return "".join(f'@font-face {{ font-family: {json.dumps(f.stem)}; src: url("asset/fonts/{urllib.parse.quote(f.name)}") }}\n' for f in fonts)


MOST = 16_000_000


def fetched(ask):
    """A request of the app. The page itself may not ask other servers for more than pictures, and a phone knows no such limit."""
    url = ask["url"]
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        return {"ok": False, "status": 0, "body": ""}
    body = ask["body"].encode() if ask["body"] else None
    request = urllib.request.Request(url, data=body, method=ask["method"], headers={str(k): str(v) for k, v in ask["headers"].items()})
    try:
        with urllib.request.urlopen(request, timeout=min(ask["timeout"] or 60, 300)) as answer:
            return {"ok": True, "status": answer.status, "body": answer.read(MOST).decode("utf-8", "replace")}
    except urllib.error.HTTPError as answer:
        return {"ok": False, "status": answer.code, "body": answer.read(MOST).decode("utf-8", "replace")}


class Now:
    """What the page shows: the module, or what is wrong. `turn` counts the news."""

    def __init__(self):
        self.turn, self.wasm, self.wrong, self.news = 0, b"", "", threading.Condition()

    def put(self, wasm=None, wrong=""):
        with self.news:
            self.wasm, self.wrong = wasm or self.wasm, wrong
            self.turn += 1
            self.news.notify_all()

    def after(self, turn):
        with self.news:
            self.news.wait_for(lambda: self.turn != turn, 20)
            return self.turn, bool(self.wasm), self.wrong


FILES = {"": ("browser.html", "text/html; charset=utf-8"), "browser.css": ("browser.css", "text/css; charset=utf-8"), "browser.js": ("browser.js", "text/javascript; charset=utf-8")}
# Pictures may come from anywhere, as in the app. Everything else comes from here, and nobody may put the page into another one.
RULES = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self' http: https: data:; "
         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def serve(app, name, now, port=0):
    """Starts the page, for this computer only. Returns its address."""
    assets = (app / "assets").resolve()

    class Door(look_in.Page):
        protocol_version = "HTTP/1.1"
        rules = (("Content-Security-Policy", RULES), ("Cross-Origin-Resource-Policy", "same-origin"))

        def do_GET(self):
            path = self.path_in()
            if path is None:
                return
            path, _, more = path.partition("?")
            if path in FILES:
                file, kind = FILES[path]
                self.answer(200, kind, (HERE / file).read_bytes())
            elif path == "names.js":
                self.answer(200, "text/javascript; charset=utf-8", numbers().encode())
            elif path == "fonts.css":
                self.answer(200, "text/css; charset=utf-8", faces(app).encode())
            elif path == "app.wasm" and now.wasm:
                self.answer(200, "application/wasm", now.wasm)
            elif path == "turn":
                turn, ready, wrong = now.after(int(more) if more.isdigit() else -1)
                self.answer(200, "application/json", json.dumps({"app": name, "turn": turn, "ready": ready, "wrong": wrong}).encode())
            elif path.startswith("asset/"):
                file = (assets / urllib.parse.unquote(path[6:])).resolve()
                if file.is_relative_to(assets) and file.is_file():
                    self.answer(200, mimetypes.guess_type(file.name)[0] or "application/octet-stream", file.read_bytes())
                else:
                    self.answer(404)
            else:
                self.answer(404)

        def do_POST(self):
            path = self.path_in()
            if path is None:
                return
            size = self.headers.get("Content-Length") or ""
            # A form on another page cannot send this name along.
            if path != "http" or self.headers.get("X-Bone") != "1" or not size.isdigit() or int(size) > MOST:
                self.close_connection = True
                return self.answer(404)
            try:
                said = fetched(json.loads(self.rfile.read(int(size))))
            except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
                said = {"ok": False, "status": 0, "body": ""}
            self.answer(200, "application/json", json.dumps(said).encode())

        def handle(self):
            try:
                super().handle()
            except ConnectionError:
                pass                            # the page was closed

    return Door.begin(port)


def main(app, words):
    asked = argparse.ArgumentParser(prog="bone dev --browser", description="The app in a phone frame in the browser, for layout, taps and typing. Only for developing.")
    asked.add_argument("--no-open", action="store_true", help="only says the address")
    said = asked.parse_args(words)
    live.TREE = TREE
    build, now = Build(app), Now()

    def make():
        begun = time.time()
        try:
            now.put(build.module())
            live.say(f"{build.name}: built in {time.time() - begun:.1f} seconds")
            return False
        except live.Broken as error:
            live.say(str(error))
            now.put(wrong=str(error))
            return True

    build.framework()
    was = live.look(app)
    meant = {name: live.sense(app / name) for name in was}
    page = serve(app, build.name, now)
    live.say(f"the app in a browser on this computer: {page}\n          Save a file to see the change. b builds again, q ends")
    if not said.no_open:
        webbrowser.open(page)
    wrong, keys = make(), queue.Queue()
    threading.Thread(target=lambda: [keys.put(line.strip()) for line in sys.stdin], daemon=True).start()
    while True:
        time.sleep(0.05)
        key = None if keys.empty() else keys.get()
        if key == "q":
            return 0
        there = live.look(app)
        if key != "b" and there == was:
            continue
        # Until the editor has written everything.
        while (later := live.look(app)) != there or time.sleep(0.05):
            there = later
        was, before = there, meant
        meant = {name: live.sense(app / name) for name in there if (app / name).is_file()}
        # A comment or a test changes nothing. After a mistake it is built all the same.
        if key == "b" or wrong or before != meant:
            wrong = make()
