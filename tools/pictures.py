"""bone publish pictures: pictures for the stores, from the browser preview, in every language of the app.

    bone publish pictures [APP]     makes them in build/store-pictures in the app's folder

    --only apple|google     only for that store
    --look light|dark|both  instead of what the file says. Without either: light
    --tablets               also for Android tablets. For the iPad they are made when UIDeviceFamily in Info.plist has a 2
    --out FOLDER            another folder
    --browser FILE          Chrome, Edge or Chromium, when it is not found

Without a file there is one picture, of the first page. A file store-pictures.txt in the app's folder says which there are:

    look both                                    light, dark or both
    paper #F4EFE6                                what is around the phone when there is a headline, and `paper-dark`. `ink` and `ink-dark` are its letters

    picture list
    say en Never forget the milk                 a headline above the phone. Leave it out, and the app fills the picture
    say de Nie wieder ohne Milch
    tap "page/new/add"                           what to do first, in the words of a recording of `bone dev`: tap, type, scroll, wait, and back

    picture dark-side
    anew                                         begins with a fresh app. Else each picture goes on where the one before it ended
    type "page/new/draft" "Bread"
    scroll "page/list" 300

They come from the preview and not from a phone. The places of all things are those of the framework, but letters, switches and other controls look a little
different there. Apple wants pictures that show the app in use as it is (review guideline 2.3.3), so compare them with a phone or a simulator first."""
import base64, json, os, pathlib, plistlib, re, secrets, shutil, socket, struct, subprocess, tempfile, time, urllib.parse

import doctor
from addons import Wrong

# Looked up on 1 January 2027.
# Apple: one for the iPhone with Dynamic Island (medium) is required, and one for the 13-inch iPad when the app runs on it. The large iPhone is what most people
# look at. Without alpha channel, at most 10 of each. https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/
# Google: 2 to 8 for phones, each side from 320 to 3840, upright 9:16. Tablets from 1080 to 7680, without a text that is not in the app.
# https://support.google.com/googleplay/android-developer/answer/9866151
# The name, the store, the phone of tools/live/phones.js, and for one that is not there its width, height, density, top, bottom. Dots are points times density.
SHOTS = [
    ("iphone-6.9", "apple", "iphone-17-pro-max", None, (1320, 2868)),
    ("iphone-6.3", "apple", "iphone-17", None, (1206, 2622)),
    ("ipad-13", "apple", "store-ipad", (1032, 1376, 2, 32, 20), (2064, 2752)),
    ("phone", "google", "store-phone", (432, 768, 2.5, 50, 24), (1080, 1920)),
    ("tablet", "google", "store-tablet", (810, 1440, 2, 24, 32), (1620, 2880)),
]
MOST = {"apple": 10, "google": 8}
FILE = "store-pictures.txt"
STEPS = {"tap": 1, "type": 2, "scroll": 2, "wait": 1, "back": 0, "anew": 0}
COLORS = {"paper": "#F2F2F5", "ink": "#16161A", "paper-dark": "#1A1A1F", "ink-dark": "#F5F5F7"}


# ---------------------------------------------------------------- the file


class Plan:
    def __init__(self, text=""):
        self.look, self.colors, self.pictures = "light", dict(COLORS), []
        for count, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            word, _, rest = line.partition(" ")
            rest, where = rest.strip(), f"{FILE}, line {count}"
            if word == "look" and rest in ("light", "dark", "both"):
                self.look = rest
            elif word in COLORS and re.fullmatch(r"#[0-9A-Fa-f]{6}", rest):
                self.colors[word] = rest
            elif word == "picture" and re.fullmatch(r"[A-Za-z0-9_-]+", rest):
                if any(p["name"] == rest for p in self.pictures):
                    raise Wrong(f"{where}: there is a picture {rest} already")
                self.pictures.append({"name": rest, "say": {}, "steps": []})
            elif word in ("say", *STEPS) and not self.pictures:
                raise Wrong(f"{where}: first comes a line `picture NAME`")
            elif word == "say" and (found := re.fullmatch(r"([a-z]{2,3}(?:-[A-Za-z0-9]+)*) (.+)", rest)):
                self.pictures[-1]["say"][found[1].lower()] = found[2].replace("\\n", "\n")
            elif word in STEPS:
                self.pictures[-1]["steps"].append(step(word, rest, where))
            else:
                raise Wrong(f"{where}: `{line}` says nothing here. See: bone publish pictures --help")
        self.pictures = self.pictures or [{"name": "first", "say": {}, "steps": []}]


def step(word, rest, where):
    parts = []
    try:
        while rest:
            if rest.startswith('"'):
                one, end = json.JSONDecoder().raw_decode(rest)
                rest = rest[end:].strip()
            else:
                one, _, rest = rest.partition(" ")
            parts.append(one)
        if len(parts) != STEPS[word]:
            raise ValueError
        if word in ("wait", "scroll"):
            parts[-1] = float(parts[-1])
    except ValueError:
        raise Wrong(f"{where}: it is " + {"tap": 'tap "page/button"', "type": 'type "page/field" "text"', "scroll": 'scroll "page" 300', "wait": "wait 500, in thousandths of a second"}.get(word, word))
    return [word, *parts]


def name_of(path):
    """The number of a view, from its path: `Id.of` in bone/id.blood. As the two words that the page wants."""
    at, whole = 0x9E3779B97F4A7C15, (1 << 64) - 1
    for key in path.split("/") if path else []:
        at = (at << 13 | at >> 51) & whole
        for b in key.encode():
            at = (at ^ b) * 0x100000001B3 & whole
        at = at or 1
    return [at & 0xFFFFFFFF, at >> 32]


# ---------------------------------------------------------------- the browser, spoken with over a WebSocket (RFC 6455)


def find_browser(said=None):
    if said:
        if not pathlib.Path(said).is_file():
            raise Wrong(f"There is no {said}.")
        return said
    if doctor.WINDOWS:
        usual = [p / end for p in (*doctor.programs(), doctor.local()) for end in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe", "Chromium/Application/chrome.exe")]
    elif doctor.MAC:
        usual = [pathlib.Path(f"/Applications/{n}.app/Contents/MacOS/{n}") for n in ("Google Chrome", "Microsoft Edge", "Chromium")]
    else:
        usual = [pathlib.Path(p) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge") if (p := shutil.which(n))]
    found = next((p for p in usual if p.is_file()), None)
    if not found:
        raise Wrong("The pictures are taken with Chrome, Edge or Chromium, and none was found. Name it: --browser FILE")
    return str(found)


class Socket:
    def __init__(self, port, path):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=60)
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        self.s.sendall(f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        self.file = self.s.makefile("rb")
        if b" 101 " not in self.file.readline():
            raise Wrong("The browser does not let itself be steered.")
        while self.file.readline().strip():
            pass

    def exactly(self, n):
        data = self.file.read(n)
        if len(data) != n:
            raise Wrong("The browser has ended.")
        return data

    def put(self, text, kind=1):
        data, mask = text if isinstance(text, bytes) else text.encode(), secrets.token_bytes(4)
        n = len(data)
        head = bytes([0x80 | kind]) + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 65536 else b"\xff" + struct.pack(">Q", n))
        self.s.sendall(head + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(data)))

    def get(self):
        whole = b""
        while True:
            a, b = self.exactly(2)
            n = b & 127
            n = struct.unpack(">H", self.exactly(2))[0] if n == 126 else struct.unpack(">Q", self.exactly(8))[0] if n == 127 else n
            data = self.exactly(n)
            if a & 15 == 9:
                self.put(data, 10)
            elif a & 15 == 8:
                raise Wrong("The browser has ended.")
            elif a & 15 < 3:
                whole += data
                if a & 0x80:
                    return whole.decode("utf-8", "replace")


class Browser:
    """One without a window, with a folder of its own, so that nothing of the person's own browser is touched."""

    def __init__(self, file):
        self.folder = tempfile.mkdtemp(prefix="bone-pictures-")
        self.run, self.count, self.session = None, 0, None
        try:
            self.run = subprocess.Popen([file, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.folder}", "--no-first-run", "--no-default-browser-check", "--mute-audio",
                                         "--hide-scrollbars", "--force-color-profile=srgb", "--disable-extensions", "--disable-background-networking", "about:blank"],
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            door, end = pathlib.Path(self.folder) / "DevToolsActivePort", time.time() + 30
            while not (door.is_file() and len(door.read_text().splitlines()) == 2):
                if time.time() > end or self.run.poll() not in (None, 0):
                    raise Wrong(f"{file} did not start without a window.")
                time.sleep(0.1)
            port, path = door.read_text().splitlines()
            self.socket = Socket(int(port), path)
        except BaseException:
            self.close()
            raise

    def ask(self, method, **more):
        self.count += 1
        self.socket.put(json.dumps({"id": self.count, "method": method, "params": more, **({"sessionId": self.session} if self.session else {})}))
        while True:
            it = json.loads(self.socket.get())
            if it.get("id") == self.count:
                if "error" in it:
                    raise Wrong(f"The browser refused {method}: {it['error']['message']}")
                return it["result"]

    def page(self, url):
        """A new page, without what the one before had kept."""
        self.session = None
        room = self.ask("Target.createBrowserContext")["browserContextId"]
        target = self.ask("Target.createTarget", url="about:blank", browserContextId=room)["targetId"]
        self.session = self.ask("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        self.ask("Page.enable")
        self.ask("Page.navigate", url=url)
        return room

    def leave(self, room):
        self.session = None
        self.ask("Target.disposeBrowserContext", browserContextId=room)

    def js(self, code):
        it = self.ask("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in it:
            raise Wrong("The preview stopped: " + str(it["exceptionDetails"].get("exception", {}).get("description") or it["exceptionDetails"]["text"])[:400])
        return it["result"].get("value")

    def close(self):
        try:
            if self.run and self.run.poll() is None:
                self.session = None
                self.ask("Browser.close")
                self.run.wait(10)
        except (Wrong, OSError, AttributeError, subprocess.TimeoutExpired):
            self.run.kill()
        for _ in range(10):
            shutil.rmtree(self.folder, ignore_errors=True)
            if not os.path.exists(self.folder):
                break
            time.sleep(0.3)


# ---------------------------------------------------------------- one picture

# What stands around the phone in the preview goes away. A picture from a phone has no camera hole in it and no round corners.
LOOKS = """header, aside, #cut, #board { display: none !important } body { display: block !important; background: none }
main { position: fixed; inset: 0; padding: 0 !important; overflow: hidden !important; display: block !important; background: var(--paper) !important }
#case { position: absolute; margin: 0 !important } #screen { box-shadow: none !important } * { caret-color: transparent !important }
.whole #case { left: 0; top: 0 } .whole #screen { border-radius: 0 !important }
.told #case { left: 10.5%; top: 18.5% } .told #screen { box-shadow: 0 10px 60px #0003 !important }
#told { display: none } .told #told { position: fixed; left: 7%; right: 7%; top: 4%; height: 12.5%; display: grid; place-items: center; text-align: center; white-space: pre-line; text-wrap: balance;
  color: var(--ink); font: 700 40px/1.15 -apple-system, "SF Pro Display", Inter, Roboto, "Segoe UI", system-ui, sans-serif }"""

BEGIN = """(async () => {
  const own = %(own)s;
  if (own && !PHONES.some(p => p.id === own.id)) PHONES.push(own);
  const sheet = new CSSStyleSheet(); sheet.replaceSync(%(looks)s); document.adoptedStyleSheets = [sheet];
  const told = document.createElement("div"); told.id = "told"; told.dir = "auto"; told.append(document.createElement("span")); document.body.append(told);
  Object.assign(set, { phone: %(phone)s, dark: %(dark)s, tongue: %(tongue)s, keys: false, letters: 1, turned: false, zoom: 1 });
  for (const [k, v] of Object.entries(%(colors)s)) document.documentElement.style.setProperty("--" + k, v);
  sessionStorage.removeItem("store"); for (const k of Object.keys(store)) delete store[k];
  await load(true); set.tongue = %(tongue)s; changed();
  return [...at("tongue").options].map(o => o.value);
})()"""

READY = """(async () => {
  const end = performance.now() + 8000, rest = ms => new Promise(done => setTimeout(done, ms));
  await rest(700); await document.fonts.ready;
  while (performance.now() < end && [...document.querySelectorAll("#root img[src]")].some(i => !i.complete)) await rest(100);
  document.activeElement?.blur(); await rest(100);
  at("clock").textContent = phone().android ? "12:00" : "9:41";
  await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  const seen = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight; };
  return { wrong: at("wrong").hidden ? "" : at("wrong").textContent, stands: [...document.querySelectorAll("#root .stand")].filter(seen).map(e => e.textContent),
    waits: [...document.querySelectorAll("#waits .wait strong")].map(e => e.textContent) };
})()"""

TELL = """(() => {
  const text = %s, b = document.body, told = at("told"), span = told.firstChild;
  b.classList.toggle("told", !!text); b.classList.toggle("whole", !text); set.zoom = text ? 0.79 : 1; span.textContent = text;
  let size = innerWidth * 0.085; const fits = () => span.offsetHeight <= told.clientHeight && span.scrollWidth <= told.clientWidth;
  if (text) for (told.style.fontSize = size + "px"; !fits() && size > 12; told.style.fontSize = size + "px") size *= 0.95;
  frame(phone());
})()"""

DO = """(async () => {
  const [what, name, x] = %s, rest = ms => new Promise(done => setTimeout(done, ms));
  if (what === "wait") return void await rest(name);
  if (what === "back") { goBack(); await rest(600); return; }
  if (what === "anew") { for (const k of Object.keys(store)) delete store[k]; await load(true); await rest(300); return; }
  const v = views[app.call(N.BROWSER_FIND, new Words().word(...name))[0] ?? NONE];
  if (!v) return "is not on this page";
  if (what === "type") { if (!FIELD.has(v.kind)) return "is no field"; v.el.value = x; v.el.oninput(); await rest(200); return; }
  if (what === "scroll") { if (!SCROLL.has(v.kind)) return "does not scroll"; v.el.scrollTo({ top: v.el.classList.contains("across") ? 0 : x, left: v.el.classList.contains("across") ? x : 0, behavior: "instant" }); await rest(300); return; }
  v.el.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
  if (SWITCH.has(v.kind)) { v.el.click(); await rest(600); return; }
  const r = v.el.getBoundingClientRect(), o = at("root").getBoundingClientRect(), k = zoom(), px = (r.left + r.width / 2 - o.left) / k, py = (r.top + r.height / 2 - o.top) / k;
  moved(v, N.E_TOUCH_START, 1, 1, px, py); await rest(60);
  if (views[v.slot] === v) moved(v, N.E_TOUCH_END, 0, 1, px, py);
  await rest(600);
})()"""


def alpha(data):
    """Whether a PNG can be clear, which Apple does not take."""
    return data[25] in (4, 6)


def size_of(data):
    return struct.unpack(">II", data[16:24])


def shot(browser, page, app, it, plan, dark, tongue, out):
    """All pictures for one kind of phone, one language, light or dark."""
    name, store, phone, own, (wide, high) = it
    table = own and dict(zip(("w", "h", "scale", "top", "bottom"), own), id=phone, name=phone, round=30, cut=None, android=store == "google")
    if not own:
        # As in tools/live/phones.js, so that both can never differ.
        found = re.search(rf'\["{phone}", "[^"]*", (\d+), (\d+), ([\d.]+)', (doctor.ROOT / "tools/live/phones.js").read_text("utf-8"))
        w, h, scale = int(found[1]), int(found[2]), float(found[3])
    else:
        w, h, scale = own[:3]
    if (round(w * scale), round(h * scale)) != (wide, high):
        raise Wrong(f"{phone} in tools/live/phones.js no longer has the {wide} by {high} dots that the store wants.")
    room = browser.page(page + "one")
    browser.ask("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=scale, mobile=False)
    end = time.time() + 30
    while not browser.js('typeof load === "function" && typeof app !== "undefined" && !!app'):
        if time.time() > end:
            raise Wrong("The preview did not begin: " + str(browser.js('document.getElementById("wrong")?.textContent'))[:400])
        time.sleep(0.1)
    end_ = "-dark" if dark else ""
    colors = {"paper": plan.colors["paper" + end_], "ink": plan.colors["ink" + end_]}
    browser.js(BEGIN % {k: json.dumps(v) for k, v in dict(own=table, looks=LOOKS, phone=phone, dark=dark, tongue=tongue, colors=colors).items()})
    made, notes = [], []
    # In a store of pictures for tablets Google wants no text that is not in the app.
    quiet = name == "tablet"
    for number, picture in enumerate(plan.pictures[:MOST[store]], 1):
        for one in picture["steps"]:
            wants = [one[0], name_of(one[1]), *one[2:]] if one[0] in ("tap", "type", "scroll") else one
            wrong = browser.js(DO % json.dumps(wants))
            if wrong:
                raise Wrong(f"The picture {picture['name']}, {one[0]} \"{one[1]}\": this view {wrong} ({name}, {tongue or 'en'}). The names are those of your code, from the outside in, as in a test.")
        say = "" if quiet else picture["say"].get(tongue.lower()) or picture["say"].get(tongue.split("-")[0].lower()) or ""
        if picture["say"] and not say and not quiet:
            notes.append(f"{picture['name']} has no headline in {tongue}")
        browser.js(TELL % json.dumps(say))
        is_ = browser.js(READY)
        if is_["wrong"]:
            raise Wrong(f"The picture {picture['name']}: {is_['wrong']}")
        notes += [f"{picture['name']} shows a box in the place of something only a phone has: {text}" for text in is_["stands"]]
        notes += [f"{picture['name']}: the app still waits for an answer of the phone, {text}" for text in dict.fromkeys(is_["waits"])]
        data = base64.b64decode(browser.ask("Page.captureScreenshot", format="png")["data"])
        if size_of(data) != (wide, high):
            raise Wrong(f"The browser made a picture of {size_of(data)} and not of {(wide, high)}.")
        file = out / store / (tongue or "en") / f"{name}{end_}-{number}-{picture['name']}.png"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        if alpha(data):
            import png
            png.write(png.read(file), file)
        if store == "google" and file.stat().st_size > 8_000_000:
            notes.append(f"{file.name} has {file.stat().st_size / 1e6:.1f} MB, and Google takes 8")
        made.append(file)
    browser.leave(room)
    return made, notes


def main(words, take_app):
    if "--help" in words or "-h" in words:
        print(__doc__)
        return 0
    said = {}
    for key in ("--only", "--look", "--out", "--browser"):
        if key in words[:-1]:
            at = words.index(key)
            said[key] = words[at + 1]
            del words[at:at + 2]
    tablets = "--tablets" in words
    words = [w for w in words if w != "--tablets"]
    if said.get("--only", "apple") not in MOST or said.get("--look", "both") not in ("light", "dark", "both"):
        raise Wrong("It is --only apple or google, and --look light, dark or both.")
    out = pathlib.Path(said["--out"]).resolve() if "--out" in said else None
    app = take_app(words)
    if words:
        raise Wrong(f"bone publish pictures does not know {' '.join(words)}. See: bone publish pictures --help")
    out = out or app / "build/store-pictures"
    file = app / FILE
    plan = Plan(file.read_text("utf-8-sig") if file.is_file() else "")
    looks = {"light": [False], "dark": [True], "both": [False, True]}[said.get("--look", plan.look)]
    info = plistlib.loads((app / "Info.plist").read_bytes())
    shots = [s for s in SHOTS if s[1] == said.get("--only", s[1]) and (s[0] != "ipad-13" or 2 in info.get("UIDeviceFamily", [1])) and (s[0] != "tablet" or tablets)]
    chrome = find_browser(said.get("--browser"))
    if doctor.code()[1]:
        raise Wrong("The pictures need what this computer lacks:\n  " + "\n  ".join(doctor.code()[1]))
    os.environ.update(doctor.settings())

    import browser as preview
    import live
    from words import Book, written
    book = Book(app)
    if book.wrong:
        raise Wrong("The words of the app:\n  " + "\n  ".join(book.wrong))
    tongues = [written(t) for t in book.tags] or [str(info.get("CFBundleDevelopmentRegion") or "en")]
    tongues = [t if re.fullmatch(r"[A-Za-z-]+", t) else "en" for t in tongues]
    # The page has its languages as the files are called.
    asked = book.tags or tongues
    print("Building the preview", flush=True)
    live.TREE = preview.TREE
    build, now = preview.Build(app), preview.Now()
    build.framework()
    try:
        now.put(build.module())
    except live.Broken as error:
        raise Wrong(str(error))
    page = preview.serve(app, build.name, now)
    made, notes = [], []
    it = Browser(chrome)
    try:
        for one in shots:
            for tongue in asked:
                for dark in looks:
                    a, b = shot(it, page, app, one, plan, dark, tongue, out)
                    made += a
                    notes += b
            print(f"  {one[1]:<7} {one[0]:<11} {one[4][0]} x {one[4][1]}", flush=True)
    finally:
        it.close()
    print(f"\n{len(made)} pictures in {out}\nLanguages: {', '.join(tongues)}")
    for note in dict.fromkeys(notes):
        print("look  " + note)
    if len(plan.pictures) < 2 and any(s[1] == "google" for s in shots):
        print(f"look  Google wants at least 2 pictures for phones. Say which in {FILE}: bone publish pictures --help")
    print("\nThey come from the preview in the browser and not from a phone. Letters and controls differ a little from the phone's own. Apple wants pictures that show the app in use\n"
          "as it is (guideline 2.3.3), so put them beside a phone or a simulator before you take them. Nothing was sent.")
    print("Not made here: Google's wide picture (1024 x 500), and those for the iPhone Duo, which Apple wants from April 2027 for apps built with iOS 27.1 or later.")
    return 0
