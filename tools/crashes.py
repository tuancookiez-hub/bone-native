"""Reports of crashes from all the phones that have the app: the other end of bone/crash_send.blood.

    bone crashes [APP]               the same fault in one line: how often, in how many versions, on how many kinds of phones, when first and last
    bone crashes show N [APP]        all about number N of that list, with the place in the code
    bone crashes serve               the receiver, for any computer or server with Python. It listens on 127.0.0.1:8378 and keeps the reports in the folder `crashes`

Where the list comes from: BoneCrashURL in the app's Info.plist, or --from URL, or --folder FOLDER on the computer with the receiver. From an address it needs the secret
for reading, which the receiver writes into the file `secret` of its folder: put it into BONE_CRASH_SECRET, or name a file with --secret FILE.

    --days 7         only what came in the last days
    --json           the reports as they are, one in each line
    --symbols FILE   for `show`: the NAME.app.dSYM of the same build, when it is no longer in build/phone
    --folder, --port, --address      for `serve`: where the reports lie, and where it listens
    --most 20000     for `serve`: so many reports are kept. When it is full it takes no more, and the phones keep theirs
    --proxy          for `serve`: a web server of yours stands in front, as it should for https. Without this all phones share one limit

Nothing in here knows a person: the receiver uses the address of a phone only to count, in memory, and writes it nowhere."""
import argparse, datetime, hashlib, hmac, http.server, json, os, pathlib, plistlib, re, secrets, struct, sys, threading, time, urllib.error, urllib.request

import doctor

ROOT = doctor.ROOT
PORT = 8378
LARGEST = 32_000
# So many reports in an hour, from one address and from all.
EACH, ALL = 20, 2000
# What a report has, and how long it may be. All else is thrown away.
FIELDS = {"id": 200, "kind": 20, "name": 200, "text": 4000, "app": 80, "bone": 40, "system": 80, "phone": 120, "language": 40}


def clean(data):
    """A report as we keep it, or None when it is none. It comes from anywhere in the world, so nothing in it is believed, and no sign in it moves a terminal."""
    if not isinstance(data, dict) or data.get("form") != 1 or data.get("kind") not in ("stop", "signal", "exception"):
        return None

    def words(text, most):
        text = text if isinstance(text, str) else ""
        return "".join(c for c in text if c == "\n" or c.isprintable())[:most]
    out = {"form": 1, **{name: words(data.get(name), most) for name, most in FIELDS.items()}}
    when = data.get("time")
    out["time"] = when if type(when) is int and 0 <= when < 1 << 45 else 0
    last = data.get("last")
    out["last"] = [words(one, 80).replace("\n", " ") for one in last[:16]] if isinstance(last, list) else []
    return out if out["name"] else None


# ---------------------------------------------------------------- the receiver


class Limit:
    """Counts by the hour, in memory."""

    def __init__(self, each=EACH, all_=ALL):
        self.each, self.all, self.hour, self.seen, self.sum, self.lock = each, all_, 0, {}, 0, threading.Lock()

    def takes(self, who, now=None):
        with self.lock:
            hour = int((now or time.time()) // 3600)
            if hour != self.hour:
                self.hour, self.seen, self.sum = hour, {}, 0
            if self.sum >= self.all or self.seen.get(who, 0) >= self.each:
                return False
            self.seen[who] = self.seen.get(who, 0) + 1
            self.sum += 1
            return True


class Shelf:
    """The folder: one file for each report, and the secret."""

    def __init__(self, folder, most=20000):
        self.folder, self.most, self.lock = pathlib.Path(folder), most, threading.Lock()
        (self.folder / "reports").mkdir(parents=True, exist_ok=True)
        file = self.folder / "secret"
        if not file.is_file():
            # Only for the one who runs this, where the system knows such a thing.
            with os.fdopen(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
                out.write(secrets.token_urlsafe(24) + "\n")
        self.secret = file.read_text("utf-8").strip()
        if len(self.secret) < 16:
            sys.exit(f"{file} is too short for a secret. Delete it, and a new one is made.")
        self.count = sum(1 for _ in (self.folder / "reports").glob("*.json"))

    def put(self, report):
        """False when it is full. The same report twice is one: a phone sends it again when it did not hear the answer."""
        text = json.dumps(report, ensure_ascii=False, sort_keys=True)
        name = hashlib.sha256(text.encode()).hexdigest()[:32]
        with self.lock:
            file = self.folder / "reports" / f"{name}.json"
            if file.exists():
                return True
            if self.count >= self.most:
                return False
            half = file.with_suffix(".half")
            half.write_text(json.dumps({**report, "came": int(time.time() * 1000)}, ensure_ascii=False), "utf-8")
            half.replace(file)
            self.count += 1
        return True

    def all(self):
        return read_folder(self.folder)


def read_folder(folder):
    out = []
    for file in sorted((pathlib.Path(folder) / "reports").glob("*.json")):
        try:
            out.append(json.loads(file.read_text("utf-8")))
        except (OSError, ValueError):
            print(f"{file} cannot be read, and is left out", file=sys.stderr)
    return out


def door(shelf, limit, proxy):
    room = threading.BoundedSemaphore(32)

    class Door(http.server.BaseHTTPRequestHandler):
        timeout = 15
        server_version, sys_version = "bone", ""

        def handle(self):
            # Who opens many lines and says nothing on them gets no more than these.
            if not room.acquire(blocking=False):
                return
            try:
                super().handle()
            except (ConnectionError, TimeoutError):
                pass
            finally:
                room.release()

        def answer(self, code, text=b"", kind="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(text)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(text)

        def who(self):
            # The last one is what our own web server has seen. What stands before it anybody can write.
            said = (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip() if proxy else ""
            return said or self.client_address[0]

        def do_POST(self):
            size = self.headers.get("Content-Length") or ""
            if not re.fullmatch(r"\d{1,9}", size):
                return self.answer(411)
            if int(size) > LARGEST:
                return self.answer(413)
            if not limit.takes(self.who()):
                return self.answer(429)
            try:
                report = clean(json.loads(self.rfile.read(int(size))))
            except (ValueError, RecursionError):
                report = None
            if not report:
                return self.answer(400)
            try:
                kept = shelf.put(report)
            except OSError as error:
                print(f"A report could not be written: {error}", file=sys.stderr)
                kept = False
            self.answer(204 if kept else 503)

        def do_GET(self):
            said = self.headers.get("Authorization") or ""
            # A wrong guess counts like a report, so nobody can try many.
            if not said.startswith("Bearer "):
                return self.answer(404)
            if not hmac.compare_digest(said[7:].encode(), shelf.secret.encode()):
                return self.answer(404 if limit.takes(self.who()) else 429)
            self.answer(200, "".join(json.dumps(one, ensure_ascii=False) + "\n" for one in shelf.all()).encode(), "application/x-ndjson; charset=utf-8")

        def log_message(self, *_):
            pass                                # the address of a phone belongs into no log

    return Door


def serve(said):
    shelf = Shelf(said.folder or "crashes", said.most)
    server = http.server.ThreadingHTTPServer((said.address, said.port), door(shelf, Limit(), said.proxy))
    server.daemon_threads = True
    print(f"Reports of crashes: http://{said.address}:{server.server_port}, kept in {shelf.folder.resolve()}, {shelf.count} so far\n"
          f"The secret for reading them is in {(shelf.folder / 'secret').resolve()}\n"
          "Phones send only over https, so a web server with a certificate belongs in front: see docs/guide/after-launch.md. Ctrl+C ends this.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


# ---------------------------------------------------------------- the list


def place(report):
    """The function and the place, of what Blood says when it stops: "trap: bounds_check in app:app.on at app.blood:41: index 9 out of bounds for len 2"."""
    found = re.search(r"\bin (?:\w+:)?([\w.<>, ]+?)(?: at ([\w/.-]+\.blood):(\d+)|\s*\(| *$|:)", report["text"].split("\n")[0]) if report["kind"] == "stop" else None
    return (found[1], found[2] or "", int(found[3] or 0)) if found else ("", "", 0)


def fault(report):
    """What makes two reports the same fault. A line moves with each version and a number is another each time, so neither counts."""
    function, file, _ = place(report)
    if report["kind"] == "stop":
        where = f"{function} {file}" if function else re.sub(r"\d+", "#", report["text"])
    elif report["kind"] == "signal":
        # Only numbers, which mean something in one build alone.
        where = report["app"] + report["text"]
    else:
        where = "\n".join(re.sub(r":\d+\)", ")", line) for line in report["text"].split("\n")[:3])
    return report["id"], report["kind"], report["name"], where


def groups(reports):
    found = {}
    for one in reports:
        found.setdefault(fault(one), []).append(one)
    out = [sorted(list_, key=lambda r: r["time"]) for list_ in found.values()]
    return sorted(out, key=lambda list_: (-len(list_), -list_[-1]["time"], fault(list_[0])))


def day(ms):
    return datetime.datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d") if ms else "?"


def title(report):
    function, file, line = place(report)
    if function:
        return f"{report['name']} in {function}" + (f", {file}:{line}" if file else "")
    return " ".join([report["name"], *report["text"].split("\n")[:1]])[:110]


def table(found):
    if not found:
        return "No reports."
    apps = {list_[0]["id"] for list_ in found}
    lines = [f"{'N':>3} {'times':>6} {'versions':>8} {'phones':>6}  {'first':<10}  {'last':<10}  what"]
    for n, list_ in enumerate(found, 1):
        lines.append(f"{n:>3} {len(list_):>6} {len({r['app'] for r in list_}):>8} {len({r['phone'] for r in list_}):>6}  {day(list_[0]['time']):<10}  {day(list_[-1]['time']):<10}  "
                     + (f"{list_[0]['id']}: " if len(apps) > 1 else "") + title(list_[-1]))
    return "\n".join([*lines, "", "phones: how many models, not how many people. All about one: bone crashes show N"])


# ---------------------------------------------------------------- one of them


def symbols(data):
    """The functions in a program with their places, counted from its beginning: a Mach-O of 64 bits, such as inside a .dSYM, or an ELF."""
    found = []
    if data[:4] == b"\xcf\xfa\xed\xfe":
        base, at = 0, 32
        for _ in range(struct.unpack_from("<I", data, 16)[0]):
            what, size = struct.unpack_from("<II", data, at)
            if what == 0x19 and data[at + 8:at + 24].rstrip(b"\0") == b"__TEXT":
                base = struct.unpack_from("<Q", data, at + 24)[0]
            elif what == 2:
                table_, count, names, _ = struct.unpack_from("<IIII", data, at + 8)
                for i in range(count):
                    name, kind, _, _, value = struct.unpack_from("<IBBHQ", data, table_ + i * 16)
                    # In a section, and no line of a debugger.
                    if kind & 0x0E == 0x0E and not kind & 0xE0:
                        found.append((value, data[names + name:data.index(b"\0", names + name)]))
            at += size
        found = [(value - base, name) for value, name in found]
    elif data[:5] == b"\x7fELF\x02":
        at, = struct.unpack_from("<Q", data, 40)
        size, count = struct.unpack_from("<HH", data, 58)
        parts = [struct.unpack_from("<IIQQQQIIQQ", data, at + i * size) for i in range(count)]
        for part in parts:
            if part[1] != 2:
                continue
            names = parts[part[6]][4]
            for i in range(part[4], part[4] + part[5], 24):
                name, info, _, _, value, _ = struct.unpack_from("<IBBHQQ", data, i)
                if info & 15 == 2 and value:
                    found.append((value, data[names + name:data.index(b"\0", names + name)]))
    return sorted((value, name.decode("utf-8", "replace")) for value, name in found)


def named(text, table_):
    """Behind each place such as app+0x1a2b the function that it is in."""
    def one(found):
        at = int(found[1], 16)
        before = [name for value, name in table_ if value <= at]
        return f"{found[0]}  {before[-1]}" if before else found[0]
    return re.sub(r"app\+0x([0-9a-f]+)", one, text)


def find_symbols(asked, app):
    """The program with the names, and the version it is of when that is known."""
    if asked:
        path = pathlib.Path(asked)
    elif app:
        name = plistlib.loads((app / "Info.plist").read_bytes()).get("CFBundleExecutable", "")
        path = ROOT / f"build/phone/{name}.app.dSYM"
    else:
        return None, ""
    inside = sorted((path / "Contents/Resources/DWARF").glob("*")) if path.is_dir() else [path] if path.is_file() else []
    if asked and not inside:
        sys.exit(f"There are no symbols in {asked}")
    info = path.with_suffix("") / "Info.plist"
    return (inside[0] if inside else None), version(info) if info.is_file() else ""


def version(info):
    table_ = plistlib.loads(info.read_bytes())
    return f"{table_.get('CFBundleShortVersionString', '')} ({table_.get('CFBundleVersion', '')})"


def often(list_, name):
    count = {}
    for one in list_:
        count[one[name]] = count.get(one[name], 0) + 1
    return ", ".join(f"{key or '?'}" + (f" x{n}" if len(list_) > 1 else "") for key, n in sorted(count.items(), key=lambda kv: -kv[1])[:8])


def show(list_, app=None, asked=None):
    one = list_[-1]
    text = one["text"]
    lines = [title(one), "", f"{len(list_)} time{'s' if len(list_) > 1 else ''}, first {day(list_[0]['time'])}, last {day(one['time'])}"]
    for name, label in (("app", "versions"), ("bone", "Bone Native"), ("system", "systems"), ("phone", "phones"), ("language", "languages")):
        lines.append(f"{label + ':':<13}{often(list_, name)}")
    if one["last"]:
        lines.append(f"{'before that:':<13}{', '.join(one['last'])}")
    if "app+0x" in text:
        file, of = find_symbols(asked, app)
        if file and of and of != one["app"]:
            lines += ["", f"The symbols in build/phone are of version {of}, so they say nothing about this one. Name those of its own build with --symbols."]
        elif file:
            table_ = symbols(file.read_bytes())
            text = named(text, table_) if one["system"].startswith("iOS") or asked else text
            if not table_:
                lines += ["", f"{file} has no names in it."]
        elif not one["system"].startswith("Android"):
            lines += ["", "The names of the functions are in NAME.app.dSYM of the same build: --symbols FILE"]
    lines += ["", text]
    function, file, line = place(one)
    source = app / file if app and file else None
    if source and source.is_file() and app.resolve() in source.resolve().parents:
        code = source.read_text("utf-8", errors="replace").splitlines()
        mine = version(app / "Info.plist")
        lines += ["", f"{file}, as it is now" + (f". The app here is {mine} and the report is of {one['app']}, so the line may have moved" if mine != one["app"] else "")]
        lines += [f"{'>' if n == line else ' '} {n:>4}  {code[n - 1]}" for n in range(max(1, line - 3), min(len(code), line + 3) + 1)]
    return "\n".join(lines)


def fetch(url, secret):
    if not secret:
        sys.exit("The reports are read with a secret. It is in the file `secret` in the folder of the receiver: put it into BONE_CRASH_SECRET, or name a file with --secret.")
    near = re.match(r"http://(localhost|127\.0\.0\.1)(:|/|$)", url)
    if not url.startswith("https://") and not near:
        sys.exit("The secret goes only over https, or to this computer.")

    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *_):
            return None                         # the secret is for this address and no other
    try:
        with urllib.request.build_opener(Stay).open(urllib.request.Request(url, headers={"Authorization": "Bearer " + secret}), timeout=60) as answer:
            lines = answer.read().decode("utf-8").splitlines()
    except urllib.error.HTTPError as error:
        sys.exit(f"{url} says {error.code}. " + ("Is the secret right?" if error.code == 404 else ""))
    except OSError as error:
        sys.exit(f"{url} cannot be reached: {error}")
    try:
        return [json.loads(line) for line in lines if line]
    except ValueError:
        sys.exit(f"{url} is no receiver of `bone crashes serve`.")


def main(words, take_app, is_app=lambda folder: False):
    asked = argparse.ArgumentParser(prog="bone crashes", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage="bone crashes [show N | serve] [APP] ...")
    asked.add_argument("what", nargs="*", help=argparse.SUPPRESS)
    for name in ("--from", "--folder", "--secret", "--symbols"):
        asked.add_argument(name, dest=name[2:] + "_" if name == "--from" else name[2:], help=argparse.SUPPRESS)
    asked.add_argument("--days", type=float, help=argparse.SUPPRESS)
    asked.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    asked.add_argument("--port", type=int, default=PORT, help=argparse.SUPPRESS)
    asked.add_argument("--address", default="127.0.0.1", help=argparse.SUPPRESS)
    asked.add_argument("--most", type=int, default=20000, help=argparse.SUPPRESS)
    asked.add_argument("--proxy", action="store_true", help=argparse.SUPPRESS)
    said = asked.parse_args(words)
    what = said.what.pop(0) if said.what and said.what[0] in ("serve", "show") else "list"
    if what == "serve":
        return serve(said)
    number = said.what.pop(0) if what == "show" and said.what else ""
    if what == "show" and not re.fullmatch(r"\d+", number):
        sys.exit("bone crashes show N: the number from the list of `bone crashes`")
    # An app is not needed for a folder or an address, but it shows the code.
    here = any(is_app(f) for f in (pathlib.Path.cwd(), *pathlib.Path.cwd().parents))
    app = take_app(said.what) if said.what or here or not (said.folder or said.from_) else None
    if said.folder:
        if not (pathlib.Path(said.folder) / "reports").is_dir():
            sys.exit(f"{said.folder} is no folder of `bone crashes serve`.")
        reports = read_folder(said.folder)
    else:
        url = said.from_ or plistlib.loads((app / "Info.plist").read_bytes()).get("BoneCrashURL")
        if not url:
            sys.exit("This app sends no reports: BoneCrashURL in its Info.plist names the address. See docs/guide/after-launch.md")
        reports = fetch(url, pathlib.Path(said.secret).read_text("utf-8").strip() if said.secret else os.environ.get("BONE_CRASH_SECRET", ""))
    # Once more: what a server says is not believed either.
    reports = [{**clean(one), "came": one["came"] if type(one.get("came")) is int else 0} for one in reports if clean(one)]
    if said.days:
        reports = [one for one in reports if one["came"] >= (time.time() - said.days * 86400) * 1000]
    if said.json:
        print("\n".join(json.dumps(one, ensure_ascii=False) for one in reports))
        return 0
    found = groups(reports)
    if what == "list":
        print(table(found))
        return 0
    if not 1 <= int(number) <= len(found):
        sys.exit(f"There is no number {number}: the list has {len(found)}.")
    print(show(found[int(number) - 1], app, said.symbols))
    return 0
