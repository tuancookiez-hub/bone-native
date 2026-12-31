#!/usr/bin/env python3
"""How close is `bone dev --browser` to a real phone? The pages of examples/match, once on a phone and once in the preview, and a number for each page.

    python tools/match.py browser [FOLDER] --phone iphone-17     the preview's half, as a phone of tools/live/phones.js. Needs Chrome, Edge or Chromium, and no phone
    python tools/match.py browser [FOLDER] --like PHONE          the same, as the phone whose half is in the folder PHONE: its size, edges and text size
    python tools/match.py build ios|android                      the app with the part that measures, see examples/match/measure.txt
    python tools/match.py phone ios|android [FOLDER]             the phone's half, on a simulator or an emulator that runs and has nothing else to do
    python tools/match.py compare PHONE BROWSER [FOLDER]         the numbers: score.json, and index.html with both and the difference beside each other

--page cards, once or more, takes only these pages. Without FOLDER everything goes to build/match. Two folders of the browser can be compared too, from before a
change of the preview and after it. .github/workflows/match.yml does all of it on GitHub's machines.

THE FORMULA. For each page, three shares from 0 to 1:

    frames    of all texts and controls on the screen, those that stand in the same place with the same size: left, top, width and height each differ by at most
              2 points. One that only one side has counts as wrong.
    lines     of all texts, those that take the same number of lines.
    picture   of all dots where one of the two shows something, those that look alike. A dot is 2 x 2 points, so that the edges of letters, which every system
              smooths in its own way, do not decide. "Something" is what differs from the most frequent color of the phone's picture. Two dots are alike when red,
              green and blue each differ by at most 25 of 255. A dot may also find its like next to its place, one dot away. What the system itself draws at
              the top and at the bottom is left out: the clock, the hole for the camera, the line to go home.

    page  = 100 x (0.4 x frames + 0.3 x lines + 0.3 x picture)
    all   = the mean of the pages. A page that one side lacks counts 0.

Empty paper is not counted anywhere, so a white page with one wrong word does not get 99. `sizes` in the results is frames without the places: when it is high and
frames is low, one thing at the top pushes all others down. It is no part of the score, like `long`: lines, only of the texts that take more than one."""
import argparse, base64, collections, concurrent.futures, html, itertools, json, os, pathlib, plistlib, re, shutil, socket, struct, subprocess, sys, tempfile, time, zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor, png

ROOT = doctor.ROOT
APP = ROOT / "examples/match"
OUT = ROOT / "build/match"
PARTS = {"frames": 0.4, "lines": 0.3, "picture": 0.3}
NEAR = 2.0    # points
DOT = 2       # points
SAME = 25     # of 255


def pages(only=()):
    known = re.search(r'const PAGES: str = "([^"]+)"', (APP / "app.blood").read_text("utf-8"))[1].split()
    if set(only) - set(known):
        sys.exit(f"There is no page {', '.join(sorted(set(only) - set(known)))}. The pages: {' '.join(known)}")
    return [p for p in known if not only or p in only]


# ---------------------------------------------------------------- the numbers

def on_screen(side):
    s = side["screen"]
    return [v for v in side["views"] if v["w"] > 0 and v["h"] > 0 and v["x"] < s["w"] and v["y"] < s["h"] and v["x"] + v["w"] > 0 and v["y"] + v["h"] > 0]


def pairs(one, two):
    """The same views on both sides: the first `Cancel` here belongs to the first one there. None where a side has none."""
    def named(side):
        seen = collections.Counter()
        out = {}
        for v in on_screen(side):
            name = v["kind"], v["text"]
            out[(*name, seen[name])] = v
            seen[name] += 1
        return out
    a, b = named(one), named(two)
    return [(a.get(name), b.get(name)) for name in [*a, *(name for name in b if name not in a)]]


def share(good, all_):
    return good / all_ if all_ else 1.0


def near(a, b, keys):
    # A hair more, because both sides write two digits.
    return all(abs(a[k] - b[k]) <= NEAR + 0.011 for k in keys)


def layout(one, two):
    """Everything but the pictures, and what differs, for a person to read."""
    both = pairs(one, two)
    texts = [(a, b) for a, b in both if (a or b)["kind"] == "text"]
    same = lambda a, b: bool(a and b and a["lines"] == b["lines"])
    long = [(a, b) for a, b in texts if max(v["lines"] for v in (a, b) if v) > 1]
    wrong = []
    for a, b in both:
        v = a or b
        name = v["text"][:60] or v["kind"]
        if not a or not b:
            wrong.append(f"{name}: only {'on the first' if a else 'on the second'}")
            continue
        said = [f"{k} {a[k]:g} and {b[k]:g}" for k in ("x", "y", "w", "h") if not near(a, b, k)]
        if v["kind"] == "text" and not same(a, b):
            said.append(f"{a['lines']} and {b['lines']} lines")
        if said:
            wrong.append(f"{name}: " + ", ".join(said))
    return {"frames": share(sum(bool(a and b and near(a, b, "xywh")) for a, b in both), len(both)), "lines": share(sum(same(a, b) for a, b in texts), len(texts)),
            "sizes": share(sum(bool(a and b and near(a, b, "wh")) for a, b in both), len(both)), "long": share(sum(same(a, b) for a, b in long), len(long)) if long else None,
            "views": len(both), "texts": len(texts), "wrong": wrong}


def score(page):
    return round(100 * sum(part * page[name] for name, part in PARTS.items()), 1)


# ---------------------------------------------------------------- the pictures

def from_p3():
    """An iPhone's picture may say its colors in Apple's own, wider way (Display P3). A function that makes the usual ones of them."""
    curve = [v / 255 / 12.92 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in range(256)]
    # From P3 to sRGB, for light: both matrices to XYZ, multiplied out.
    table = (1.22494, -0.22494, 0.0), (-0.04206, 1.04206, 0.0), (-0.01964, -0.07864, 1.09828)
    known = {}

    def turn(dot):
        if dot not in known:
            light = [curve[v] for v in dot]
            sums = [min(1.0, max(0.0, sum(k * v for k, v in zip(line, light)))) for line in table]
            known[dot] = tuple(round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055)) for v in sums)
        return known[dot]
    return turn


def is_p3(picture):
    for kind, data in picture.notes:
        if kind == b"iCCP":
            try:
                profile = zlib.decompress(data[data.index(b"\0") + 2:])
            except (ValueError, zlib.error):
                return False
            # Its name is in there with one byte or two for each letter.
            return b"P3" in profile.replace(b"\0", b"")
    return False


def dots(path, screen, keep):
    """The picture as rows of (red, green, blue), one for each DOT x DOT points."""
    small = png.small(path, round(screen["w"] / DOT), round(screen["h"] / DOT), keep)
    rows = [list(zip(r[0::4], r[1::4], r[2::4])) for r in small.rows]
    if is_p3(small):
        turn = from_p3()
        rows = [[turn(d) for d in r] for r in rows]
    return rows


def alike(a, b):
    return abs(a[0] - b[0]) <= SAME and abs(a[1] - b[1]) <= SAME and abs(a[2] - b[2]) <= SAME


def differ(one, two, top=0, bottom=0):
    """The share of the dots that look alike, and a picture: what is alike is pale, what is not is red. `top` and `bottom`: so many rows are not looked at."""
    high, wide = min(len(one), len(two)), min(len(one[0]), len(two[0]))
    rows = range(top, high - bottom)
    paper = collections.Counter(itertools.chain.from_iterable(one[y][:wide] for y in rows)).most_common(1)[0][0]
    # Most dots are paper, so each color is asked for only once.
    empty = {d: alike(d, paper) for y in rows for d in {*one[y], *two[y]}}

    def there(dot, other, x, y):
        return any(alike(dot, other[j][i]) for j in range(max(top, y - 1), min(high - bottom, y + 2)) for i in range(max(0, x - 1), min(wide, x + 2)))
    good = all_ = 0
    out = []
    for y in range(high):
        line = bytearray(b"\xe4\xe4\xe4\xff" * wide)
        out.append(line)
        if y not in rows:
            continue
        for x in range(wide):
            a, b = one[y][x], two[y][x]
            if empty[a] and empty[b]:
                line[x * 4:x * 4 + 3] = b"\xff\xff\xff"
                continue
            all_ += 1
            if alike(a, b) or there(a, two, x, y) and there(b, one, x, y):
                good += 1
                line[x * 4:x * 4 + 3] = b"\xb9\xc6\xd6"
            else:
                line[x * 4:x * 4 + 3] = b"\xd9\x20\x2e"
    return share(good, all_), png.Png(wide, high, out)


def one_page(name, phone, browser, out):
    """All numbers of a page. Runs in a process of its own, because reading a large picture takes Python some seconds."""
    phone, browser, out = map(pathlib.Path, (phone, browser, out))
    found = [folder / f"{name}{end}" for folder in (phone, browser) for end in (".json", ".png")]
    lost = [str(f) for f in found if not f.is_file()]
    if lost:
        return {"page": name, "score": 0.0, "frames": 0.0, "lines": 0.0, "picture": 0.0, "wrong": [f"there is no {f}" for f in lost], "lost": True}
    one, two = (json.loads((folder / f"{name}.json").read_text("utf-8")) for folder in (phone, browser))
    a, b = one["screen"], two["screen"]
    said = {"page": name, **layout(one, two)}
    if abs(a["w"] - b["w"]) > 1 or abs(a["h"] - b["h"]) > 1:
        said["wrong"].insert(0, f"the screens differ: {a['w']:g} x {a['h']:g} and {b['w']:g} x {b['h']:g} points, so nothing can agree")
    for key in ("dark", "letters", "top", "bottom"):
        if a[key] != b[key]:
            said["wrong"].insert(0, f"the phones are not set alike: {key} is {a[key]} and {b[key]}")
    keep = out / "small"
    up = lambda points: int(-(-points // DOT))
    said["picture"], picture = differ(dots(phone / f"{name}.png", a, keep), dots(browser / f"{name}.png", b, keep), up(max(a["top"], b["top"])), up(max(a["bottom"], b["bottom"])))
    png.write(picture, out / f"{name}-difference.png")
    for side, folder in (("first", phone), ("second", browser)):
        shutil.copyfile(folder / f"{name}.png", out / f"{name}-{side}.png")
    said["score"] = score(said)
    said["wide"] = a["w"]
    return said


def compare(phone, browser, out, only=()):
    wanted = [p for p in pages(only) if only or (phone / f"{p}.json").is_file() or (browser / f"{p}.json").is_file()]
    if not wanted:
        sys.exit(f"There are no pages in {phone} and {browser}.")
    out.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(min(len(wanted), os.cpu_count() or 1, 8)) as pool:
        done = list(pool.map(one_page, wanted, *([str(f)] * len(wanted) for f in (phone, browser, out))))
    shutil.rmtree(out / "small", ignore_errors=True)
    mean = lambda key: sum(p[key] for p in done) / len(done)
    whole = {"score": round(mean("score"), 1), **{key: round(mean(key), 4) for key in PARTS}, "formula": "100 x (" + " + ".join(f"{part} x {name}" for name, part in PARTS.items()) + "), the mean of all pages",
             "sides": [about(phone), about(browser)], "pages": done}
    (out / "score.json").write_text(json.dumps(whole, indent=1, ensure_ascii=False), "utf-8")
    (out / "index.html").write_text(shown(whole), "utf-8")
    return whole


def about(folder):
    file = folder / "about.json"
    return json.loads(file.read_text("utf-8")) if file.is_file() else {"what": folder.name}


def percent(v):
    return "" if v is None else f"{100 * v:.0f} %"


def table(whole):
    lines = [f"{'page':<12}{'score':>7}{'frames':>9}{'lines':>8}{'picture':>9}{'sizes':>8}{'long':>7}"]
    for p in whole["pages"]:
        lines.append(f"{p['page']:<12}{p['score']:>7.1f}{percent(p['frames']):>9}{percent(p['lines']):>8}{percent(p['picture']):>9}{percent(p.get('sizes')):>8}{percent(p.get('long')):>7}")
    lines.append(f"{'all':<12}{whole['score']:>7.1f}{percent(whole['frames']):>9}{percent(whole['lines']):>8}{percent(whole['picture']):>9}")
    return "\n".join(lines)


LOOK = """body{font:15px/1.5 system-ui,sans-serif;margin:32px;max-width:1300px;color:#16181d;background:#fff}td,th{padding:3px 18px 3px 0;text-align:right}td:first-child,th:first-child{text-align:left}
.side{display:flex;gap:24px;flex-wrap:wrap}figure{margin:0}figcaption{font-size:13px;color:#555;margin-bottom:6px;max-width:340px}img{display:block;border:1px solid #ccc}img[src$="difference.png"]{image-rendering:pixelated}h2{margin-top:48px}"""


def shown(whole):
    e = html.escape
    one, two = (e(side["what"]) for side in whole["sides"])
    rows = "".join(f"<tr><td><a href=\"#{p['page']}\">{p['page']}</a><td><b>{p['score']}</b>" + "".join(f"<td>{percent(p.get(k))}" for k in ("frames", "lines", "picture", "sizes", "long")) for p in whole["pages"])
    parts = []
    for p in whole["pages"]:
        pictures = "" if p.get("lost") else "".join(f"<figure><figcaption>{what}</figcaption><img loading=lazy style=\"width:{p['wide'] * 0.85:.0f}px\" src=\"{p['page']}-{side}.png\" alt=\"{what}\"></figure>"
                                                    for side, what in (("first", one), ("second", two), ("difference", "Red looks other, blue alike, grey was not looked at")))
        wrong = "".join(f"<li>{e(w)}" for w in p["wrong"]) or "<li>nothing"
        parts.append(f"<section id=\"{p['page']}\"><h2>{p['page']}: {p['score']}</h2><div class=side>{pictures}</div><details><summary>Texts and controls that differ ({len(p['wrong'])})</summary><ul>{wrong}</ul></details></section>")
    notes = "".join(f"<li>{name}: {e(side['what'])}{'. ' + e(' '.join(side['notes'])) if side.get('notes') else ''}" for name, side in zip(("First", "Second"), whole["sides"]))
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Match: {whole['score']}</title>
<style>{LOOK}</style>
<h1>{whole['score']} of 100</h1><ul>{notes}</ul><p>{e(whole['formula'])}. What each part means is at the top of tools/match.py.</p>
<table><tr><th>page<th>score<th>frames<th>lines<th>picture<th>sizes<th>long texts{rows}<tr><td>all<td><b>{whole['score']}</b><td>{percent(whole['frames'])}<td>{percent(whole['lines'])}<td>{percent(whole['picture'])}</table>
{''.join(parts)}</html>"""


# ---------------------------------------------------------------- the phone

def app_id():
    return plistlib.loads((APP / "Info.plist").read_bytes())["CFBundleIdentifier"]


def build(kind):
    """The app, with the part that measures in the place of bone/look_in.blood. Afterwards the framework is as before."""
    import bone
    spot = ROOT / "bone/look_in.blood"
    before = spot.read_bytes()
    try:
        spot.write_bytes((APP / "measure.txt").read_bytes())
        return bone.build([kind, str(APP)])
    finally:
        spot.write_bytes(before)


def read_told(text):
    """What the app has written: (page, screen, views), or None as long as it is not whole."""
    lines = text.strip().split("\n")
    if len(lines) < 3 or not lines[0].startswith("page ") or lines[-1] != f"end {len(lines) - 2}":
        return None
    try:
        return lines[0][5:], json.loads(lines[1]), [json.loads(line) for line in lines[2:-1]]
    except ValueError:
        return None


def last_told(log):
    """The newest whole report in the lines of Android's log."""
    turns = {}
    for line in log.splitlines():
        if found := re.match(r"match (\d+) (.*)$", line):
            turns.setdefault(int(found[1]), []).append(found[2])
    for turn in sorted(turns, reverse=True):
        if whole := read_told("\n".join(turns[turn])):
            return whole
    return None


def hear(*words, wait=60, raw=False, must=True):
    done = subprocess.run([str(w) for w in words], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=wait)
    if must and done.returncode:
        sys.exit(f"{' '.join(map(str, words))}\n{(done.stdout + done.stderr).decode('utf-8', 'replace').strip()}")
    return done.stdout if raw else done.stdout.decode("utf-8", "replace")


class Iphone:
    def sim(self, *words, **more):
        return hear("xcrun", "simctl", *words, **more)

    def begin(self):
        self.sim("install", "booted", ROOT / "build/sim/Match.app", wait=300)
        self.files = pathlib.Path(self.sim("get_app_container", "booted", app_id(), "data").strip()) / "Library/Application Support/bone_files"
        # The system stands in a title above the phones that are on.
        system = name = ""
        for line in self.sim("list", "devices", "booted").splitlines():
            if line.startswith("--"):
                system = line.strip("- ")
            elif not name and "(Booted)" in line:
                name = f"{line.split('(')[0].strip()}, simulator, {system}"
        return name

    def look(self, dark, large):
        self.sim("ui", "booted", "appearance", "dark" if dark else "light")
        self.sim("ui", "booted", "content_size", "extra-extra-extra-large" if large else "large")

    def open(self, page):
        self.sim("terminate", "booted", app_id(), must=False)
        self.files.mkdir(parents=True, exist_ok=True)
        (self.files / "match.txt").unlink(missing_ok=True)
        (self.files / "page.txt").write_text(page, "utf-8")
        self.sim("launch", "booted", app_id())

    def told(self):
        try:
            return read_told((self.files / "match.txt").read_text("utf-8"))
        except OSError:
            return None

    def picture(self, to):
        self.sim("io", "booted", "screenshot", "--type=png", "--mask=ignored", to)

    def why(self):
        return self.sim("spawn", "booted", "log", "show", "--last", "1m", "--style", "compact", "--predicate", 'process == "Match"', wait=120, must=False)[-6000:]

    def end(self):
        self.sim("terminate", "booted", app_id(), must=False)
        self.look(False, False)


class Android:
    def shell(self, words, **more):
        return hear("adb", "shell", words, **more)

    def begin(self):
        hear("adb", "install", "-r", ROOT / "build/android/Match.apk", wait=300)
        self.shell("input keyevent WAKEUP; wm dismiss-keyguard", must=False)
        return f"{self.shell('getprop ro.product.model').strip()}, Android {self.shell('getprop ro.build.version.release').strip()}"

    def look(self, dark, large):
        self.shell(f"cmd uimode night {'yes' if dark else 'no'}; settings put system font_scale {'1.3' if large else '1.0'}")

    def open(self, page):
        self.shell(f"am force-stop {app_id()}")
        hear("adb", "logcat", "-c", must=False)
        self.shell(f"am start -W -a android.intent.action.VIEW -d 'bonematch://page/{page}' {app_id()}")

    def told(self):
        # Without the time and the name of the app in front of each line.
        return last_told(hear("adb", "logcat", "-d", "-v", "raw", must=False))

    def picture(self, to):
        pathlib.Path(to).write_bytes(hear("adb", "exec-out", "screencap", "-p", raw=True))

    def why(self):
        return hear("adb", "logcat", "-d", must=False)[-6000:]

    def end(self):
        self.shell(f"am force-stop {app_id()}", must=False)
        self.look(False, False)


def wants(page):
    return page == "dark", page == "large"


def write_page(out, page, screen, views):
    (out / f"{page}.json").write_text(json.dumps({"page": page, "screen": screen, "views": views}, indent=1, ensure_ascii=False), "utf-8")


def still(it, page):
    """Opens the page and waits until it stands still: two looks, one like the other, on the page that was asked for. None after a minute."""
    it.open(page)
    begun, before = time.monotonic(), None
    while time.monotonic() - begun < 60:
        time.sleep(1.5)
        now = it.told()
        if now and now[0] == page and now == before and time.monotonic() - begun > 4:
            return now
        before = now
    return None


def phone(kind, out, only=()):
    it = Iphone() if kind == "ios" else Android()
    out.mkdir(parents=True, exist_ok=True)
    (out / "about.json").write_text(json.dumps({"what": it.begin()}), "utf-8")
    bad = []
    try:
        for page in pages(only):
            it.look(*wants(page))
            # Twice, because Android's log may lose a line, and a busy machine may take long.
            now = still(it, page) or still(it, page)
            if not now:
                bad.append(page)
                print(f"{page}: the phone told nothing whole about it\n{it.why()}", flush=True)
                continue
            it.picture(out / f"{page}.png")
            write_page(out, page, now[1], now[2])
            print(f"{page}: {len(now[2])} views", flush=True)
    finally:
        it.end()
    return 1 if bad else 0


# ---------------------------------------------------------------- the browser

def find_browser():
    """Chrome, Edge or Chromium, or the program that BONE_BROWSER names."""
    if named := os.environ.get("BONE_BROWSER"):
        return shutil.which(named)
    if doctor.WINDOWS:
        usual = [p / end for p in [*doctor.programs(), doctor.local()] for end in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe", "Chromium/Application/chrome.exe")]
    else:
        usual = [pathlib.Path("/Applications", f"{n}.app/Contents/MacOS/{n}") for n in ("Google Chrome", "Microsoft Edge", "Chromium")]
    there = [str(p) for p in usual if p.is_file()] + [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")]
    return next(filter(None, there), None)


class Tab:
    """A page in a browser without a window, over its DevTools protocol: JSON through a WebSocket (RFC 6455), as little of it as is needed."""
    session = line = None

    def __init__(self, program):
        self.home, self.rest, self.count = tempfile.mkdtemp(prefix="bone-match-"), b"", 0
        words = ["--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.home}", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                 "--disable-background-networking", "--hide-scrollbars", "--mute-audio", "--force-color-profile=srgb", "about:blank"]
        self.run = subprocess.Popen([program, *words], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port, path = self.door()
            self.line = socket.create_connection(("127.0.0.1", port), 60)
            key = base64.b64encode(os.urandom(16)).decode()
            self.line.sendall(f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
            while b"\r\n\r\n" not in self.rest:
                self.more()
            head, _, self.rest = self.rest.partition(b"\r\n\r\n")
            if b" 101 " not in head.split(b"\r\n")[0]:
                sys.exit(f"The browser does not talk to this program: {head[:200]!r}")
            target = self.ask("Target.createTarget", url="about:blank")["targetId"]
            self.session = self.ask("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        except BaseException:
            self.close()
            raise

    def door(self):
        file = pathlib.Path(self.home) / "DevToolsActivePort"
        for _ in range(300):
            try:
                lines = file.read_text().split()
            except OSError:
                lines = []                      # it is not there yet, or just being written
            if len(lines) == 2:
                return int(lines[0]), lines[1]
            time.sleep(0.1)
        sys.exit("The browser did not start within half a minute.")

    def more(self):
        got = self.line.recv(1 << 20)
        if not got:
            sys.exit("The browser has ended.")
        self.rest += got

    def take(self, n):
        while len(self.rest) < n:
            self.more()
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def send(self, data, kind=1):
        mask, n = os.urandom(4), len(data)
        size = bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n) if n < 65536 else bytes([255]) + struct.pack(">Q", n)
        # What a browser is sent must be mixed with four random bytes.
        mixed = (int.from_bytes(data, "big") ^ int.from_bytes((mask * (n // 4 + 1))[:n], "big")).to_bytes(n, "big")
        self.line.sendall(bytes([128 | kind]) + size + mask + mixed)

    def hear(self):
        parts = []
        while True:
            first, n = self.take(2)
            n &= 127
            n = struct.unpack(">H", self.take(2))[0] if n == 126 else struct.unpack(">Q", self.take(8))[0] if n == 127 else n
            data, kind = self.take(n), first & 15
            if kind == 8:
                sys.exit("The browser has ended.")
            if kind == 9:
                self.send(data, 10)
            elif kind in (0, 1):
                parts.append(data)
                if first & 128:
                    return json.loads(b"".join(parts))

    def ask(self, method, **words):
        self.count += 1
        self.send(json.dumps({"id": self.count, "method": method, "params": words, **({"sessionId": self.session} if self.session else {})}).encode())
        while True:
            said = self.hear()
            if said.get("id") == self.count:
                if "error" in said:
                    sys.exit(f"The browser refuses {method}: {said['error'].get('message')}")
                return said["result"]

    def js(self, code):
        said = self.ask("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
        if wrong := said.get("exceptionDetails"):
            sys.exit(f"In the page of the preview: {wrong.get('exception', {}).get('description') or wrong.get('text')}\n{code[:300]}")
        return said["result"].get("value")

    def close(self):
        try:
            if self.line:
                self.session = None
                self.ask("Browser.close")
        except (OSError, SystemExit):
            pass                                # it is gone already
        try:
            self.run.wait(10)
        except subprocess.TimeoutExpired:
            self.run.kill()
            self.run.wait(10)
        # Its helpers hold the files a moment longer.
        for _ in range(20):
            shutil.rmtree(self.home, ignore_errors=True)
            if not os.path.exists(self.home):
                break
            time.sleep(0.25)


# Where the texts and controls stand, asked from the page of the preview itself. How many lines a text takes is counted from the boxes of its letters.
MEASURE = """(() => {
  const o = at("root").getBoundingClientRect(), k = o.width / phone().width, two = x => Math.round(x * 100) / 100;
  const kinds = { [N.V_TEXT]: "text", [N.V_INPUT]: "field", [N.V_INPUT_ANDROID]: "field", [N.V_SWITCH]: "switch", [N.V_SWITCH_ANDROID]: "switch", [N.V_SLIDER]: "slider",
    [N.V_SPINNER]: "spinner", [N.V_SPINNER_ANDROID]: "spinner", [N.V_DATE]: "date", [N.V_WHEEL]: "wheel", [N.V_LENGTH]: "wheel" };
  const out = [];
  for (const e of document.querySelectorAll("#root *")) {
    const kind = e.bone && kinds[e.bone.kind];
    if (!kind || !e.getClientRects().length) continue;
    const r = e.getBoundingClientRect();
    let lines = 0;
    if (kind === "text") {
      const range = document.createRange(); range.selectNodeContents(e);
      let low = -Infinity;
      for (const b of [...range.getClientRects()].filter(b => b.width > 0).sort((a, b) => a.top + a.bottom - b.top - b.bottom)) {
        const middle = (b.top + b.bottom) / 2;
        // Behind the last line that a text may have, the browser still knows the others.
        if (middle > low + b.height / 2 && middle < r.bottom) { lines++; low = middle; }
      }
    }
    out.push({ kind, text: kind === "text" ? e.textContent : "", x: two((r.left - o.left) / k), y: two((r.top - o.top) / k), w: two(r.width / k), h: two(r.height / k), lines });
  }
  return out;
})()"""
SCREEN = """(() => { const p = phone(); return { system: p.android ? "android" : "iphone", os: set.system || (p.android ? 36 : 26), w: p.width, h: p.height, scale: p.scale, top: p.top, bottom: p.bottom,
  side: p.side, letters: set.letters, dark: set.dark } })()"""
# The clock and the signs are left out of the comparison anyway, and a phone's picture has no round corners. What turns stands still. In the middle of the page the
# phone may begin at half a dot, and its picture would get a line at the edge.
STILL = """#case { position: fixed !important; left: 0; top: 0 }
#bar, #cut, #home { display: none !important } #screen { border-radius: 0 !important; box-shadow: none !important }
*, *::before, *::after { animation: none !important; transition: none !important }"""
READY = "typeof app !== 'undefined' && !!app && !!document.querySelector('#root .text')"


def tuned(there, name, dark, large):
    """What makes the page of the preview the phone that is wanted: one of its own table, or one with the numbers that a real phone has told."""
    if not there:
        return f"set.phone = {json.dumps(name)}; set.dark = {json.dumps(dark)}; set.letters = {1.3 if large else 1};"
    mine = {"id": "match", "name": "the phone", "w": there["w"], "h": there["h"], "scale": there["scale"], "top": there["top"], "bottom": there["bottom"], "round": 0, "cut": None, "android": there["system"] == "android"}
    return f"PHONES.push({json.dumps(mine)}); set.phone = 'match'; set.dark = {json.dumps(there['dark'])}; set.letters = {there['letters']}; set.system = {there['os']};"


def other_edges(there, table_):
    """What `bone dev --browser` itself shows for a phone of this size may be other than what the phone says."""
    return [f"The preview's own table has edges of {p['top']} and {p['bottom']} points for {p['name']}, and the phone says {there['top']:g} and {there['bottom']:g}, which were taken here." for p in table_
            if p["id"] != "match" and p["android"] == (there["system"] == "android") and abs(p["w"] - there["w"]) <= 1 and abs(p["h"] - there["h"]) <= 1 and (p["top"], p["bottom"]) != (there["top"], there["bottom"])]


def browser(out, name="", like=None, only=()):
    program = find_browser()
    if not program:
        sys.exit("The browser's half needs Chrome, Edge or Chromium, and none is here. Install one, or let BONE_BROWSER name the program. `compare` works without.")
    import browser as preview, fits, live
    if not like and name not in (known := [p["id"] for p in fits.phones()]):
        sys.exit(f"There is no phone {name}. The phones: {', '.join(known)}")
    wanted = pages(only)
    if like and not (wanted := [p for p in wanted if (like / f"{p}.json").is_file()]):
        sys.exit(f"{like} has none of the pages. `python tools/match.py phone ios {like}` fills it.")
    if need := doctor.code()[1]:
        sys.exit("The preview needs what this computer lacks:\n  " + "\n  ".join(need))
    os.environ.update(doctor.settings())
    live.TREE = preview.TREE
    made, now = preview.Build(APP), preview.Now()
    made.framework()
    print("building the preview", flush=True)
    try:
        now.put(made.module())
    except live.Broken as error:
        sys.exit(str(error))
    address = preview.serve(APP, made.name, now)
    out.mkdir(parents=True, exist_ok=True)
    tab, notes = Tab(program), []
    size = lambda scale: tab.ask("Emulation.setDeviceMetricsOverride", width=1400, height=1500, deviceScaleFactor=scale, mobile=False)
    try:
        version = tab.ask("Browser.getVersion")["product"]
        for page in wanted:
            there = json.loads((like / f"{page}.json").read_text("utf-8"))["screen"] if like else None
            size(there["scale"] if there else 3)
            # Anew for each page, as on the phone.
            tab.ask("Page.navigate", url=address + "one")
            for _ in range(600):
                if tab.js(READY):
                    break
                time.sleep(0.1)
            else:
                sys.exit("The preview showed nothing in a minute. It says: " + tab.js("document.getElementById('wrong')?.textContent || 'nothing'"))
            # The rules of the page allow no <style>, but a sheet that a script makes.
            tab.js(f"{{ const s = new CSSStyleSheet(); s.replaceSync({json.dumps(STILL)}); document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; }} 0")
            tab.js(tuned(there, name, *wants(page)) + f" set.turned = false; set.zoom = 1; changed(); tell(w => w.word(N.EV_NEWS).str('link bonematch://page/{page}')); 0")
            screen = tab.js(SCREEN)
            size(screen["scale"])
            before, begun = None, time.monotonic()
            while True:
                time.sleep(0.35)
                tab.js("document.fonts.ready.then(() => 0)")
                views = tab.js(MEASURE)
                if views and views == before and time.monotonic() - begun > 1:
                    break
                before = views
                if time.monotonic() - begun > 30:
                    sys.exit(f"{page}: it does not stand still")
            x, y, w, h = tab.js("(() => { const r = at('screen').getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.width, r.height] })()")
            shot = tab.ask("Page.captureScreenshot", format="png", clip={"x": x, "y": y, "width": w, "height": h, "scale": 1}, captureBeyondViewport=True)
            (out / f"{page}.png").write_bytes(base64.b64decode(shot["data"]))
            write_page(out, page, screen, views)
            if there and not notes:
                notes = other_edges(there, tab.js("PHONES"))
            print(f"{page}: {len(views)} views", flush=True)
    finally:
        tab.close()
    system = {"win32": "Windows", "darwin": "macOS"}.get(sys.platform, "Linux")
    (out / "about.json").write_text(json.dumps({"what": f"bone dev --browser, {version} on {system}, as {'that phone' if like else name}", "notes": notes}, ensure_ascii=False), "utf-8")
    return 0


def main(words=None):
    asked = argparse.ArgumentParser(prog="python tools/match.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    kinds = asked.add_subparsers(dest="what", required=True)
    one = {name: kinds.add_parser(name) for name in ("build", "phone", "browser", "compare")}
    one["build"].add_argument("kind", choices=("ios", "android"))
    one["phone"].add_argument("kind", choices=("ios", "android"))
    one["browser"].add_argument("--phone", default="iphone-17")
    one["browser"].add_argument("--like", type=pathlib.Path)
    one["compare"].add_argument("phone", type=pathlib.Path)
    one["compare"].add_argument("browser", type=pathlib.Path)
    for name in ("phone", "browser", "compare"):
        one[name].add_argument("folder", nargs="?", type=pathlib.Path)
        one[name].add_argument("--page", action="append", default=[])
    said = asked.parse_args(words)
    if said.what == "build":
        return build(said.kind)
    if said.what == "phone":
        return phone(said.kind, (said.folder or OUT / said.kind).resolve(), said.page)
    if said.what == "browser":
        name = f"browser-{said.like.resolve().name if said.like else said.phone}"
        return browser((said.folder or OUT / name).resolve(), said.phone, said.like and said.like.resolve(), said.page)
    for folder in (said.phone, said.browser):
        if not folder.is_dir():
            sys.exit(f"There is no folder {folder}.")
    out = (said.folder or OUT / "score").resolve()
    whole = compare(said.phone.resolve(), said.browser.resolve(), out, said.page)
    print(f"{table(whole)}\n\n{out / 'index.html'}")
    return 1 if any(p.get("lost") for p in whole["pages"]) else 0


if __name__ == "__main__":
    sys.exit(main())
