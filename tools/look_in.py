"""The inspector and the recorder of `bone dev`. tools/live.py starts both. The app's half is tools/live/look_in.blood, which only a development build has.

The page is served on 127.0.0.1 alone, on a port and below a key that are new each time. It asks this program, and this program asks the app."""
import http.server, json, pathlib, secrets, threading, time

PAGE = pathlib.Path(__file__).resolve().parent / "live/inspector.html"
WHY = {1: "start", 2: "screen", 3: "touch", 4: "timer", 5: "frame", 6: "touch", 7: "answer", 8: "redraw", 9: "back", 10: "sound", 11: "news", 40: "kept", 44: "sight", 60: "add-on"}


def told(place, forms, slot):
    """What the app says about itself, as the page wants it. None when it says nothing."""
    text = place.ask(f"look {slot}")
    if not text or text.startswith("no: "):
        return None
    raw = json.loads(text)
    number = lambda v: forms.read(v, "f32", "bone")
    state = forms.all["app.State"]
    kinds = {k: name for k, name in raw["names"]}
    out = {"now": raw["now"], "memory": raw["memory"], "platform": raw["platform"], "width": number(raw["width"]), "height": number(raw["height"]), "inside": raw["inside"], "count": raw["count"]}
    out["state"] = {name: forms.read(raw["state"][name], kind, state.space) for name, kind, _ in state.fields if name in raw["state"]}
    out["lost"] = [name for name, _, _ in state.fields if name not in raw["state"]]
    out["turns"] = [{"at": at, "why": WHY.get(why, ""), "views": views, **{k: number(v) for k, v in zip(("draw", "compare", "change", "whole"), times)}} for at, why, views, times in raw["turns"]]
    msg = forms.known.get("app.Msg")
    out["msgs"] = [{"at": at, "text": message(value, forms, msg)} for at, value in raw["msgs"]]
    out["calls"] = [{"at": at, "module": module, "method": method, "text": words, "ms": number(ms), "ok": ok, "status": status, "long": long, "waits": token != 0 and number(ms) < 0}
                    for at, module, method, words, ms, ok, status, long, token in raw["calls"]]
    out["views"] = [{"slot": slot_, "parent": parent, "kind": kinds.get(kind, "?"), "path": path, "words": words, "label": label, "box": [number(v) for v in box]}
                    for slot_, parent, kind, path, words, label, box in raw["views"]]
    if raw.get("style"):
        style, plain = (forms.read(raw[k], "Style", "bone") for k in ("style", "plain"))
        out["style"] = {k: shown(k, v) for k, v in style.items() if v != plain.get(k)}
    return out


def message(value, forms, whole):
    """A message. When not all of them can be written down, the others are still told by their names."""
    if not value or value[0] == "":
        return "(cannot be written down)"
    try:
        said = forms.read(value, "Msg", "app")
    except (KeyError, IndexError, TypeError, AttributeError):
        return "." + str(value[0])
    return said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)


def shown(name, value):
    if isinstance(value, dict) and list(value) == ["argb"]:
        a, rgb = value["argb"] >> 24, value["argb"] & 0xFFFFFF
        return f"#{rgb:06x}" + ("" if a == 255 else f" at {round(a / 2.55)} %")
    return value


class Page(http.server.BaseHTTPRequestHandler):
    """A page for this computer only, below a key. tools/browser.py has one too."""
    key = ""
    rules = ()

    def answer(self, code, kind="text/plain", data=b""):
        self.send_response(code)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"), *self.rules):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def path_in(self):
        """What follows the key, or None. The name of the host counts too, so that no page of the internet gets here through a name of its own."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        parts = self.path.split("/", 2)
        if host not in ("127.0.0.1", "localhost") or len(parts) != 3 or not secrets.compare_digest(parts[1].encode(), self.key.encode()):
            self.close_connection = True
            self.answer(404)
            return None
        return parts[2]

    def log_message(self, *_):
        pass

    @classmethod
    def begin(cls, port=0):
        """Starts it, below a new key. Returns its address."""
        cls.key = secrets.token_urlsafe(24)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", port), cls)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{server.server_address[1]}/{cls.key}/"


def serve(build, places, recorder):
    """Starts the page. Returns its address."""
    class Door(Page):
        rules = (("X-Frame-Options", "DENY"), ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'"))

        def do_GET(self):
            path = self.path_in()
            if path is None:
                return
            if path == "":
                return self.answer(200, "text/html; charset=utf-8", PAGE.read_bytes())
            words = path.split("/")
            if words[0] != "look" or len(words) != 3 or not all(w.isdigit() for w in words[1:]) or int(words[1]) >= len(places):
                return self.answer(404)
            place = places[int(words[1])]
            out = {"app": build.name, "places": [p.name for p in places], "recording": recorder.on}
            try:
                out["it"] = told(place, build.forms, int(words[2])) if build.forms else None
            except (OSError, RuntimeError, ValueError, KeyError, IndexError, TypeError) as error:
                # New code is on its way, and the types here are ahead of those in the app.
                out["it"], out["why"] = None, str(error)
            self.answer(200, "application/json", json.dumps(out).encode())

        def do_POST(self):
            path = self.path_in()
            if path is None:
                return
            # A form on another page cannot send this name along.
            if path not in ("record", "record-typed") or self.headers.get("X-Bone") != "1":
                return self.answer(404)
            recorder.press(typed=path == "record-typed")
            self.answer(200, "application/json", b"{}")

    return Door.begin()


class Recorder:
    """What a person does in the app, in the file APP/recordings/TIME.txt. It listens to the first phone."""

    def __init__(self, app, places, say):
        self.app, self.places, self.say = app, places, say
        self.on, self.typed, self.lines, self.last = False, False, [], 0.0
        self.lock = threading.RLock()

    def ask(self, text):
        try:
            answer = self.places[0].ask(text)
        except (OSError, RuntimeError) as error:
            self.say(f"the recording: {error}")
            return None
        return None if answer is None or answer.startswith("no: ") else [line for line in answer.split("\n") if line]

    def press(self, typed=False):
        with self.lock:
            if self.on:
                return self.end()
            begun = self.ask("record typed" if typed else "record on")
            if begun is None:
                return self.say("the app does not answer, so nothing is recorded")
            self.on, self.typed, self.lines, self.last = True, typed, begun, time.time()
            self.say("recording" + (", with what is typed" if typed else ", without what is typed") + ". A test begins with a new app, so begin the same way: r begins anew")

    def look(self):
        with self.lock:
            # A real iPhone answers through files, which takes a while. It keeps all of it until the end.
            if self.on and getattr(self.places[0], "kind", "") != "phone" and time.time() - self.last > 2:
                more = self.ask("record")
                self.lines += more or []
                # An app that is out of sight is not asked again at once.
                self.last = time.time() + (10 if more is None else 0)

    def pause(self):
        """New code comes, and what the old one has noted would be gone."""
        with self.lock:
            if self.on:
                self.lines += self.ask("record off") or []

    def go_on(self):
        with self.lock:
            if self.on:
                begun = self.ask("record typed" if self.typed else "record on")
                if begun is None:
                    self.end(gone=True)
                else:
                    # The clock and the screen are said already.
                    self.lines += ["# here the app got new code", *begun[2:]]

    def end(self, gone=False):
        with self.lock:
            if not self.on:
                return
            self.on = False
            if not gone:
                self.lines += self.ask("record off") or []
            folder = self.app / "recordings"
            folder.mkdir(exist_ok=True)
            file = folder / time.strftime("%Y-%m-%d-%H%M%S.txt")
            file.write_bytes(("# What a person did. Make a test of it: bone replay FILE\n" + "\n".join(self.lines) + "\n").encode())
            self.say(f"recorded: {file}\n          make a test of it: bone replay {file.name}")
