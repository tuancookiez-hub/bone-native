#!/usr/bin/env python3
"""Shows changes of an app at once, while it runs and keeps its state.

    python tools/live.py ../my-app                   on everything that is there: a booted simulator, emulators and Android phones
    python tools/live.py ../my-app android           only there; also: sim, phone
    python tools/live.py ../my-app --device SERIAL   on one Android phone, or with `phone` on one iPhone
    python tools/live.py ../my-app --check           only writes the development build and checks it

On every save of a .blood file the app gets the new code within its running process: Android and the simulator. Pictures, fonts, Info.plist
and packages need a new installation; the app is then started again where it was. So does every change on a real iPhone, which runs no code
that came later. A mistake in the code is shown over the app, and the app goes on with the old code.

Keys, each followed by Enter: r begins anew, b builds and installs again, q ends.

The state goes over as text. This program writes the functions for that, for `State`, `Msg` and what they are made of, into its own copy of
the app in build/live. The app's folder is never changed. The same copy has the part that listens, on this machine only and with a key that
is new each time. tools/iphone.sh and tools/android.sh never put it into an app.

BLOOD            how Blood is called, when it is not on the PATH
BONE_SIGN        for `phone`: the identity to sign with, such as "Apple Development: ..."
BONE_PROFILE     for `phone`: the .mobileprovision file that knows the app and the iPhone"""
import argparse, json, os, pathlib, plistlib, queue, re, secrets, shlex, shutil, socket, subprocess, sys, tempfile, threading, time, zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
TREE = ROOT / "build/live"
WINDOWS = os.name == "nt"
# Which file of tools/live goes where.
PARTS = {"form.blood": "bone/live_form.blood", "state.blood": "bone/live_state.blood", "wire.blood": "bone/live_wire.blood", "phone.blood": "bone/live_phone.blood",
         "droid.blood": "bone/live_droid.blood", "entry.blood": "entry/door.blood", "droid_door.blood": "droid/door.blood"}
SKIP = {"build", "node_modules"}


class Broken(Exception):
    """A mistake in the code, as the person should read it."""


def say(text):
    print(f"{time.strftime('%H:%M:%S')}  {text}", flush=True)


def put(path, data):
    """Writes only what is different, so that Blood need not look at the rest again."""
    if isinstance(data, str):
        data = data.encode()
    if path.is_file() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def files(folder):
    for path in sorted(folder.iterdir()):
        # Editors write beside a file first and then put it in its place. That is no change of the app.
        if path.name.startswith(".") or path.name in SKIP or re.search(r"\.sb-|~$|\.(swp|swx|tmp|part|bak)$|^4913$", path.name):
            continue
        if path.is_dir():
            yield from files(path)
        else:
            yield path


# ---------------------------------------------------------------- reading the types of the app

NUMBERS = {"u8", "u16", "u32", "u64", "i8", "i16", "i32", "i64", "f32", "f64", "bool", "str"}


def plain(text):
    """The same text at the same places, with comments, strings and signs made of spaces."""
    out, i = list(text), 0

    def blank(a, b):
        for k in range(a, min(b, len(out))):
            if out[k] != "\n":
                out[k] = " "

    while i < len(text):
        if text.startswith("//", i):
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
        elif text.startswith('r#"', i):
            end = text.find('"#', i + 3)
            end = len(text) if end < 0 else end + 2
        elif text[i] == '"':
            end = i + 1
            while end < len(text) and text[end] != '"':
                end += 2 if text[end] == "\\" else 1
            end += 1
        elif text[i] == "'":
            found = re.compile(r"'(\\.[^']*|[^'\\])'").match(text, i)
            if not found:
                i += 1
                continue
            end = found.end()
        else:
            i += 1
            continue
        blank(i, end)
        i = end
    return "".join(out)


def closing(text, at):
    """The place of the bracket that closes the one at `at`."""
    depth = 0
    for i in range(at, len(text)):
        if text[i] in "([{":
            depth += 1
        elif text[i] in ")]}":
            depth -= 1
            if depth == 0:
                return i
    return len(text)


def split(text, lines=False):
    """At the commas that are in no bracket, and at the ends of lines too when `lines`."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        if c in "([{" or c == "<":
            depth += 1
        elif c in ")]}" or c == ">" and text[i - 1] not in "-=":
            depth -= 1
        elif depth == 0 and (c == "," or lines and c == "\n"):
            out.append(text[start:i])
            start = i + 1
        i += 1
    out.append(text[start:])
    return [part.strip() for part in out if part.strip()]


class Type:
    def __init__(self, space, name, kind, body, private):
        self.space, self.name, self.kind, self.private = space, name, kind, private
        self.path = f"{space}.{name}"
        self.fields, self.variants = [], []
        if kind == "struct":
            self.fields = fields(body)
        else:
            for part in split(body, lines=True):
                found = re.match(r"(?:@[\w.]+(?:\([^)]*\))?\s*)*(\w+)\s*(.*)$", part, re.S)
                rest = found[2].strip()
                if rest.startswith("("):
                    self.variants.append((found[1], "()", [(None, t, False) for t in split(rest[1:closing(rest, 0)])]))
                elif rest.startswith("{"):
                    self.variants.append((found[1], "{}", fields(rest[1:closing(rest, 0)])))
                else:
                    self.variants.append((found[1], "", []))


def fields(body):
    """Name, type, and whether it has a value of its own."""
    out = []
    for part in split(body, lines=True):
        found = re.match(r"(?:@[\w.]+(?:\([^)]*\))?\s*)*(?:(?:pub|priv)\s+)?(\w+)\s*:\s*(.*)$", part, re.S)
        if not found:
            continue
        depth, end = 0, len(found[2])
        for i, c in enumerate(found[2]):
            depth += (c in "([{<") - (c in ")]}" or c == ">" and found[2][i - 1] != "-")
            if c == "=" and depth == 0:
                end = i
                break
        out.append((found[1], found[2][:end].strip(), end < len(found[2])))
    return out


READ = {}


def types(folder):
    """All structs and enums below a folder, by their full name. A file that is as it was is not read again: the framework has far more than the app."""
    out = {}
    for path in files(folder):
        if path.suffix != ".blood" or path.name in ("package.blood", "workspace.blood") or path.name.endswith("_tests.blood"):
            continue
        s = path.stat()
        if READ.get(path, (None,))[0] != (s.st_mtime_ns, s.st_size):
            READ[path] = (s.st_mtime_ns, s.st_size), types_in(path.read_text("utf-8", errors="replace"))
        out.update(READ[path][1])
    return out


def types_in(text):
    out = {}
    text = plain(text)
    spaces = [(m.start(), m[1]) for m in re.finditer(r"^\s*namespace\s+([\w.]+)", text, re.M)]
    for m in re.finditer(r"\b(?:(pub|priv)\s+)?(linear\s+)?(struct|enum)\s+(\w+)\s*(<[^{]*>)?\s*\{", text):
        space = next((name for at, name in reversed(spaces) if at < m.start()), None)
        if space is None or m[2] or m[5]:
            continue
        open_ = m.end() - 1
        out[f"{space}.{m[4]}"] = Type(space, m[4], m[3], text[open_ + 1:closing(text, open_)], m[1] == "priv")
    return out


class Forms:
    """Writes how the types of an app are put down and read again. What it does not know is left out, and begins anew with each change."""

    def __init__(self, all_, bare=False):
        self.all, self.bare = all_, bare
        self.known, self.need, self.lengths = {}, [], set()

    def find(self, name, space):
        parts = space.split(".")
        for n in range(len(parts), -1, -1):
            path = ".".join(parts[:n] + [name])
            if path in self.all:
                return self.all[path]
        return None

    def can(self, t, space):
        """Whether a type can be written down, looked at from a namespace."""
        t = t.strip()
        if t in NUMBERS:
            return True
        if t.startswith("("):
            inside = split(t[1:closing(t, 0)])
            return 2 <= len(inside) <= 4 and all(self.can(one, space) for one in inside)
        if t.startswith("["):
            found = re.fullmatch(r"\[(.*);\s*([\d_]+)\]", t, re.S)
            if not found or not self.can(found[1], space) or not self.copies(found[1], space):
                return False
            self.lengths.add(int(found[2].replace("_", "")))
            return True
        found = re.fullmatch(r"(?:std\.)?(Vec|Option|Map)<(.*)>", t, re.S)
        if found:
            inside = split(found[2])
            return len(inside) == (2 if found[1] == "Map" else 1) and all(self.can(one, space) for one in inside)
        it = self.find(t, space)
        if it is None:
            return False
        # A type of the framework that only the framework may build.
        if it.private and it.space != space:
            return False
        if it.path not in self.known:
            self.known[it.path] = True          # it may hold itself, in a Vec
            ok = all(self.can(f[1], it.space) for f in it.fields) if it.kind == "struct" else all(self.can(f[1], it.space) for v in it.variants for f in v[2])
            self.known[it.path] = ok
            if ok:
                self.need.append(it)
        return self.known[it.path]

    def copies(self, t, space):
        if t in NUMBERS - {"str"}:
            return True
        it = self.find(t, space)
        return it is not None and it.kind == "struct" and all(self.copies(f[1], it.space) for f in it.fields)

    @staticmethod
    def put_list(names, first):
        """The lines that write `names` after a text that is there already."""
        out = []
        for i, (before, value) in enumerate(names):
            out.append(f'out.push_str("{"," if i > 0 or not first else ""}{before}")' if (before or i > 0 or not first) else "")
            out.append(f"bone.LiveForm.live_put({value}, mut out)")
        return [line for line in out if line]

    def struct(self, t):
        put_ = self.put_list([(f'\\"{name}\\":', f"x.{name}") for name, _, _ in t.fields], True)
        need = ", ".join(f'{name}: bone.live_need<{kind}>(c, "{name}")?' for name, kind, value in t.fields if not value)
        get = [f"let out = {t.name} {{ {need} }}" if need else f"let out = {t.name} {{}}"]
        get += [f'if move bone.live_kept<{kind}>(c, "{name}")? is .Some(v) {{ out.{name} = move v }}' for name, kind, value in t.fields if value]
        return self.impl(t, ['out.push_str("{")', *put_, 'out.push_str("}")'], [*get, "out"])

    def enum(self, t, whole=True):
        put_, get = ["match x {"], ["let name = bone.live_at<str>(c, 0)?"]
        for name, shape, inside in t.variants:
            ok = whole or all(self.can(f[1], t.space) for f in inside)
            if not inside or not ok:
                bind = "" if not inside else "(..)" if shape == "()" else " { .. }"
                if shape == "()" and inside:
                    bind = "(" + ", ".join("_" for _ in inside) + ")"
                # A name that is never read again.
                put_.append(f'    .{name}{bind} => out.push_str("[\\"{name if ok else ""}\\"]")')
                if ok:
                    get.append(f'if name == "{name}" {{ return .{name} }}')
                continue
            names = [f"a{i}" for i in range(len(inside))] if shape == "()" else [f[0] for f in inside]
            put_.append(f"    .{name}" + (f"({', '.join(names)})" if shape == "()" else f" {{ {', '.join(names)} }}") + " => {")
            put_.append(f'        out.push_str("[\\"{name}\\"")')
            put_ += ["        " + line for line in self.put_list([("", n) for n in names], False)]
            put_ += ['        out.push_str("]")', "    }"]
            values = [f"bone.live_at<{f[1]}>(c, {i + 1})?" for i, f in enumerate(inside)]
            made = f"({', '.join(values)})" if shape == "()" else " { " + ", ".join(f"{n}: {v}" for n, v in zip(names, values)) + " }"
            get.append(f'if name == "{name}" {{ return .{name}{made} }}')
        return self.impl(t, [*put_, "}"], [*get, f'fail bone.live_bad(c, "a {t.name}")'])

    @staticmethod
    def impl(t, put_, get):
        body = ["    fn live_put(x: Self, mut out: std.bytes.Bytes) {", *("        " + line for line in put_), "    }",
                f"    fn live_get(c: std.json.Cursor) -> {t.name} fails {{ std.json.Bad }} {{", *("        " + line for line in get), "    }"]
        return "\n".join([f"impl bone.LiveForm for {t.name} {{", *body, "}", ""])

    def state(self, t):
        """`State` itself, field by field. Returns the text and the fields that always begin anew."""
        good = [f for f in t.fields if not self.bare and self.can(f[1], t.space)]
        put_ = self.put_list([(f'\\"{name}\\":', f"x.{name}") for name, _, _ in good], True)
        get = [f'try {{ if move bone.live_kept<{kind}>(c, "{name}")? is .Some(v) {{ x.{name} = move v }} }} catch {{ std.json.Bad {{ .. }} => lost.push("{name}") }}'
               for name, kind, _ in good]
        body = ["    fn live_all(x: Self, mut out: std.bytes.Bytes) {", '        out.push_str("{")', *("        " + line for line in put_), '        out.push_str("}")', "    }",
                "    fn live_wear(mut x: Self, c: std.json.Cursor, mut lost: Vec<str>) {", *("        " + line for line in get), "    }"]
        return "\n".join(["impl bone.LiveWhole for State {", *body, "}", ""]), [f[0] for f in t.fields if f not in good]

    def lengths_text(self):
        out = ["/// Written by tools/live.py: lists of a fixed length.", "namespace bone", ""]
        for n in sorted(self.lengths):
            if n == 0:
                continue
            out.append(f"""impl<T: LiveForm + std.Copy> LiveForm for [T; {n}] {{
    fn live_put(x: Self, mut out: std.bytes.Bytes) {{
        for i in 0..x.len {{
            out.push_str(if i > 0 {{ "," }} else {{ "[" }})
            LiveForm.live_put(x[i], mut out)
        }}
        out.push_str("]")
    }}
    fn live_get(c: std.json.Cursor) -> [T; {n}] fails {{ std.json.Bad }} {{
        let out: [T; {n}] = [live_at<T>(c, 0)?; {n}]
        for i in 0u64..{n}u64 {{ out[i] = live_at<T>(c, i)? }}
        out
    }}
}}
""")
        return "\n".join(out)


def write_forms(tree, bare=False):
    """Writes bone/live_types.blood and app/live_types.blood. Returns the fields of `State` that cannot be kept."""
    all_ = {**types(tree / "bone"), **types(tree / "app")}
    if "app.State" not in all_ or all_["app.State"].kind != "struct":
        raise Broken("The app needs a struct State in the namespace app, without type parameters.")
    if "app.Msg" not in all_ or all_["app.Msg"].kind != "enum":
        raise Broken("The app needs an enum Msg in the namespace app, without type parameters.")
    forms = Forms(all_, bare)
    state, lost = forms.state(all_["app.State"])
    msg = all_["app.Msg"]
    # A message whose parts cannot be written down is lost only when it waits for a timer.
    for _, _, inside in msg.variants:
        for f in inside:
            if not bare:
                forms.can(f[1], msg.space)
    if bare:
        forms.can = lambda t, space: False
    pieces = {}
    pieces.setdefault("app", []).extend([state, forms.enum(msg, whole=False)] if not forms.known.get("app.Msg") else [state])
    for t in forms.need:
        if t.path != "app.State":
            pieces.setdefault(t.space, []).append(forms.struct(t) if t.kind == "struct" else forms.enum(t))
    note = "/// Written by tools/live.py: how the types of the app are put down and read again."
    ours = {space: texts for space, texts in pieces.items() if space == "bone" or space.startswith("bone.")}
    theirs = {space: texts for space, texts in pieces.items() if space not in ours}
    put(tree / "app/live_types.blood", note + "\n" + "\n".join(f"namespace {space}\n\n" + "\n".join(texts) for space, texts in theirs.items()))
    put(tree / "bone/live_types.blood", forms.lengths_text() + "\n" + "\n".join(f"namespace {space}\n\n" + "\n".join(texts) for space, texts in ours.items()))
    return lost


# ---------------------------------------------------------------- the development build


class Build:
    def __init__(self, app, port, key):
        self.app, self.port, self.key = app, port, key
        self.info = plistlib.loads((app / "Info.plist").read_bytes())
        self.id, self.name = self.info["CFBundleIdentifier"], self.info["CFBundleExecutable"]
        self.told = None

    def blood(self, *words, **more):
        call = shlex.split(os.environ.get("BLOOD", "blood"))
        return subprocess.run([shutil.which(call[0]) or call[0], *call[1:], *words], cwd=TREE, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", **more)

    def framework(self):
        """The framework, with the development part in it."""
        for folder in ("bone", "entry", "droid", "tools"):
            here = {path.relative_to(ROOT) for path in files(ROOT / folder) if path.name != "package.blood"}
            for path in here:
                if path.parts[:2] != ("tools", "live") and path.as_posix() not in ("entry/door.blood", "droid/door.blood"):
                    put(TREE / path, (ROOT / path).read_bytes())
            if (TREE / folder).is_dir():
                for path in list(files(TREE / folder)):
                    name = path.relative_to(TREE)
                    if name not in here and name.suffix == ".blood" and name.name != "package.blood" and name.as_posix() not in PARTS.values() and name.as_posix() != "bone/live_key.blood":
                        path.unlink()
        for name, to in PARTS.items():
            put(TREE / to, (ROOT / "tools/live" / name).read_bytes())
        script = TREE / "tools/android.sh"
        text = script.read_text("utf-8")
        if "BONE_BUILD" not in text:
            put(script, re.sub(r"--release --opt=\$\{BONE_OPT:-z\} --lto=full", "${BONE_BUILD:---release --opt=z --lto=full}", text))
        self.key_for(self.port)

    def key_for(self, port):
        put(TREE / "bone/live_key.blood", f'/// Written by tools/live.py, new each time. Port 0: a real iPhone, where nobody listens.\nnamespace bone\n\n'
                                          f'pub const LIVE_PORT: u32 = {port}\npub const LIVE_KEY: str = "{self.key if port else ""}"\n')

    def copy(self, bare=False):
        """The app as it is now. Returns the fields of `State` that cannot be kept."""
        here = set()
        for path in files(self.app):
            name = path.relative_to(self.app)
            here.add(name)
            data = path.read_bytes()
            if name.as_posix() == "package.blood":
                data = re.sub(rb'(name: "bone", source: \.Path \{ path: ")[^"]*', rb"\1../bone", data)
            put(TREE / "app" / name, data)
        for path in list(files(TREE / "app")):
            if path.relative_to(TREE / "app") not in here and path.name != "live_types.blood":
                path.unlink()
        lost = write_forms(TREE, bare)
        if lost != self.told and lost:
            say(f"cannot be kept, so they begin anew with each change: {', '.join(lost)}")
        self.told = lost
        return lost

    def lock(self):
        run([sys.executable, "tools/names.py", "app"], cwd=TREE)
        done = self.blood("pkg", "lock")
        if done.returncode:
            raise Broken(self.readable(done))

    def readable(self, done):
        """What Blood said, with the names of the app's own files."""
        text = re.sub(r"\x1b\[[0-9;]*m", "", done.stdout + "\n" + done.stderr).replace("\r", "")
        text = text.replace(str(TREE) + os.sep, "").replace(TREE.as_posix() + "/", "").replace("./app/", "app/")
        lines = [line for line in text.split("\n") if line.strip() and not line.startswith(("pkg: 0", "query-v2"))]
        text = "\n".join(line.replace("app/", "") if re.search(r"\bapp/[\w/]+\.blood", line) else line for line in lines)
        first = re.search(r"([\w/]+\.blood)(?: at [\w/.]+)?:(\d+):(\d+)", text)
        head = f"{first[1]}, line {first[2]}\n\n" if first else ""
        return head + "\n".join(text.split("\n")[:40])

    def make(self, what):
        """Builds with `what`, a function that returns a finished process. Tries without the state when only that is the trouble."""
        self.copy()
        self.lock()
        done = what()
        if done.returncode and "live_types.blood" in done.stdout + done.stderr:
            first = self.readable(done)
            self.copy(bare=True)
            self.lock()
            again = what()
            if again.returncode == 0:
                say("the state cannot be written down, so it begins anew with each change:\n" + first)
                return again
            done = again
        if done.returncode:
            raise Broken(self.readable(done))
        return done

    def check(self):
        self.framework()
        self.make(lambda: self.blood("check", "--all-errors"))


def run(words, **more):
    done = subprocess.run([str(w) for w in words], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", **more)
    if done.returncode:
        raise RuntimeError(f"{' '.join(str(w) for w in words[:4])}: {(done.stderr or done.stdout).strip()[-1500:]}")
    return done.stdout


def bash():
    """Git's own on Windows. The one on the PATH there may be that of WSL."""
    if not WINDOWS:
        return "bash"
    git = shutil.which("git")
    for up in pathlib.Path(git).resolve().parents if git else []:
        if (up / "bin/bash.exe").is_file():
            return str(up / "bin/bash.exe")
    raise RuntimeError("Git for Windows is needed: its bash runs tools/android.sh")


def send(port, key, kind, data=b"", patient=False):
    """One visit to the app. Returns its answer, or None when nobody opens."""
    end = time.time() + (25 if patient else 3)
    while True:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
                s.settimeout(40)
                s.sendall(f"bone {key} {kind} {len(data)}\n".encode() + data)
                answer = b""
                while part := s.recv(65536):
                    answer += part
            # adb opens the door even when the app behind it does not.
            if answer:
                return answer.decode("utf-8", "replace")
        except OSError:
            pass
        if time.time() > end:
            return None
        time.sleep(0.4)


# ---------------------------------------------------------------- where the app runs


class Android:
    def __init__(self, build, serial, port):
        self.build, self.serial, self.port, self.name = build, serial, port, f"Android {serial}"

    @staticmethod
    def adb():
        home = os.environ.get("ANDROID_HOME")
        own = pathlib.Path(home) / "platform-tools" / ("adb.exe" if WINDOWS else "adb") if home else None
        return str(own) if own and own.is_file() else shutil.which("adb")

    @classmethod
    def all(cls):
        if not cls.adb():
            return []
        return [line.split()[0] for line in run([cls.adb(), "devices"]).splitlines()[1:] if line.strip().endswith("device")]

    def call(self, *words):
        return run([self.adb(), "-s", self.serial, *words])

    def whole(self):
        key = ROOT / "build/android/debug.keystore"
        env = {**os.environ, "BONE_BUILD": "--dev"}
        if key.is_file() and "BONE_KEY" not in env:
            env["BONE_KEY"] = key.as_posix()
        for name in ("ANDROID_HOME", "ANDROID_NDK_HOME"):
            if name in env:
                env[name] = env[name].replace("\\", "/")
        return subprocess.run([bash(), "tools/android.sh", "app"], cwd=TREE, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")

    def start(self, keep):
        self.build.make(self.whole)
        self.call("install", "-r", str(TREE / "build/android/App.apk"))
        # Only this machine reaches the door, through the cable or the emulator.
        self.call("forward", f"tcp:{self.port}", f"tcp:{self.build.port}")
        self.call("shell", "am", "force-stop", self.build.id)
        self.call("shell", "am", "start", "-n", f"{self.build.id}/bone.Main", "--ez", "bone.live", "true" if keep else "false")

    def swap(self, kind):
        out = TREE / "build/swap.so"
        out.unlink(missing_ok=True)
        out.parent.mkdir(exist_ok=True)
        self.build.make(lambda: self.build.blood("build", "droid", "--dev", "--emit", "cdylib", "--target", "android-arm64", "-o", "build/swap.so"))
        return send(self.port, self.build.key, kind, out.read_bytes())

    def tell(self, kind, text=""):
        return send(self.port, self.build.key, kind, text.encode())

    def end(self):
        run([self.adb(), "-s", self.serial, "forward", "--remove", f"tcp:{self.port}"])


class Apple:
    """What the simulator and a real iPhone have in common: tools/iphone.sh."""
    kind = "sim"

    def __init__(self, build, device):
        self.build, self.device, self.name = build, device, "simulator" if self.kind == "sim" else f"iPhone {device}"

    def script(self, **more):
        return subprocess.run(["bash", "tools/iphone.sh", self.kind, "app"], cwd=TREE, env={**os.environ, "BONE_BUILD": "--dev", **more}, stdin=subprocess.DEVNULL, capture_output=True, text=True)

    @property
    def app(self):
        return TREE / f"build/{self.kind}/{self.build.name}.app"


class Simulator(Apple):
    @staticmethod
    def all():
        if sys.platform != "darwin":
            return []
        found = json.loads(run(["xcrun", "simctl", "list", "devices", "booted", "-j"]))["devices"]
        return [d["udid"] for list_ in found.values() for d in list_ if d.get("state") == "Booted"]

    def start(self, keep):
        self.build.make(self.script)
        run(["xcrun", "simctl", "install", self.device, self.app])
        env = {**os.environ, "SIMCTL_CHILD_BONE_LIVE": "1"} if keep else os.environ
        run(["xcrun", "simctl", "launch", "--terminate-running-process", self.device, self.build.id], env=env)

    def swap(self, kind):
        out = TREE / "build/swap.dylib"
        out.unlink(missing_ok=True)
        self.build.make(lambda: self.script(BONE_LIBRARY=str(out)))
        return send(self.build.port, self.build.key, kind, out.read_bytes())

    def tell(self, kind, text=""):
        return send(self.build.port, self.build.key, kind, text.encode())

    def end(self):
        pass


class Phone(Apple):
    """A real iPhone runs only what was signed with the app. So each change installs the app again, and it goes on where it was."""
    kind = "phone"

    @staticmethod
    def all():
        with tempfile.TemporaryDirectory() as folder:
            out = pathlib.Path(folder) / "list.json"
            run(["xcrun", "devicectl", "list", "devices", "--json-output", out])
            found = json.loads(out.read_text())["result"]["devices"]
        return [d["identifier"] for d in found if d.get("connectionProperties", {}).get("tunnelState") != "unavailable"]

    def sign(self):
        who, profile = os.environ.get("BONE_SIGN"), os.environ.get("BONE_PROFILE")
        if not who or not profile:
            raise RuntimeError("A real iPhone needs BONE_SIGN and BONE_PROFILE, see the head of tools/live.py")
        shutil.copyfile(profile, self.app / "embedded.mobileprovision")
        rights = plistlib.loads(run(["security", "cms", "-D", "-i", profile]).encode())["Entitlements"]
        team = rights["application-identifier"].split(".")[0]
        rights["application-identifier"] = f"{team}.{self.build.id}"
        with tempfile.TemporaryDirectory() as folder:
            file = pathlib.Path(folder) / "rights.plist"
            for part in sorted((self.app / "PlugIns").glob("*.appex")) if (self.app / "PlugIns").is_dir() else []:
                own = plistlib.loads((part / "Info.plist").read_bytes())["CFBundleIdentifier"]
                file.write_bytes(plistlib.dumps({"application-identifier": f"{team}.{own}", "get-task-allow": True, "com.apple.developer.team-identifier": team}))
                shutil.copyfile(profile, part / "embedded.mobileprovision")
                run(["codesign", "-f", "-s", who, "--entitlements", file, part])
            file.write_bytes(plistlib.dumps(rights))
            run(["codesign", "-f", "-s", who, "--entitlements", file, self.app])

    def start(self, keep):
        self.build.make(self.script)
        self.sign()
        run(["xcrun", "devicectl", "device", "install", "app", "--device", self.device, self.app])
        words = ["--environment-variables", json.dumps({"BONE_LIVE": "1"})] if keep else []
        run(["xcrun", "devicectl", "device", "process", "launch", "--device", self.device, "--terminate-existing", *words, self.build.id])

    def swap(self, kind):
        self.start(keep=kind == "code")
        return "ok"

    def tell(self, kind, text=""):
        with tempfile.TemporaryDirectory() as folder:
            file = pathlib.Path(folder) / "bone-live.txt"
            file.write_text(text, "utf-8")
            run(["xcrun", "devicectl", "device", "copy", "to", "--device", self.device, "--domain-type", "appDataContainer", "--domain-identifier", self.build.id,
                 "--source", file, "--destination", "tmp/bone-live.txt"])
        return "ok"

    def end(self):
        pass


# ---------------------------------------------------------------- watching


def look(folder):
    """When each file was changed, and how long it is."""
    out = {}
    for path in files(folder):
        try:
            s = path.stat()
            out[path.relative_to(folder).as_posix()] = (s.st_mtime_ns, s.st_size)
        except OSError:
            pass                                # an editor is just writing it
    return out


def only_code(names):
    return all(n.endswith(".blood") and n.split("/")[-1] not in ("package.blood", "workspace.blood") for n in names)


def changed(places, how):
    """New code for every place. `how`: code, fresh, or start for a new installation. Returns whether the code is wrong now."""
    began = time.time()
    for place in places:
        try:
            if how == "start":
                place.start(keep=True)
                say(f"{place.name}: installed again, {time.time() - began:.1f} s")
                continue
            answer = place.swap(how)
            if answer is None:
                say(f"{place.name}: the app is gone, so it starts again")
                place.start(keep=how == "code")
            elif answer.startswith("no: "):
                say(f"{place.name}: {answer[4:]}")
            else:
                say(f"{place.name}: new code, {time.time() - began:.1f} s" + ("" if answer == "ok" else f"\n{answer}"))
        except Broken as e:
            say(f"a mistake, the app goes on with the old code\n{e}")
            for one in places:
                try:
                    one.tell("text", f"{e}\n\nThe app goes on with the old code. Tap to hide this.")
                except RuntimeError as why:
                    say(f"{one.name}: {why}")
            return True
        except RuntimeError as e:
            say(f"{place.name}: {e}")
    return False


def main():
    words = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    words.add_argument("app", type=pathlib.Path)
    words.add_argument("where", nargs="?", choices=["android", "sim", "phone"])
    words.add_argument("--device")
    words.add_argument("--check", action="store_true")
    said = words.parse_args()
    app = said.app.resolve()
    if not (app / "package.blood").is_file() or not (app / "Info.plist").is_file():
        sys.exit(f"{app} has no package.blood and Info.plist")
    # The same port for the same app. The key is new each time.
    number = 20000 + zlib.crc32(plistlib.loads((app / "Info.plist").read_bytes())["CFBundleIdentifier"].encode()) % 20000
    build = Build(app, 0 if said.where == "phone" else number, secrets.token_hex(16))
    try:
        if said.check:
            build.check()
            say("ok: the development build")
            return
        places = []
        if said.where in (None, "android"):
            found = [said.device] if said.device else Android.all()
            places += [Android(build, serial, number + 1 + i) for i, serial in enumerate(found)]
        if said.where in (None, "sim") and not (said.device and said.where is None):
            # They share this machine's ports, so only one.
            places += [Simulator(build, d) for d in ([said.device] if said.device else Simulator.all())[:1]]
        if said.where == "phone":
            places += [Phone(build, d) for d in ([said.device] if said.device else Phone.all())[:1]]
        if not places:
            sys.exit("Nothing to show it on: start an emulator or a simulator, or connect a phone.")
        build.framework()
    except (Broken, RuntimeError) as e:
        sys.exit(str(e))

    was = look(app)
    wrong = False
    for place in places:
        say(f"{place.name}: building {build.name}")
        try:
            place.start(keep=False)
            say(f"{place.name}: it runs. Save a file to see the change.")
        except (Broken, RuntimeError) as e:
            wrong = True
            say(f"{place.name}: {e}")

    keys = queue.Queue()
    threading.Thread(target=lambda: [keys.put(line.strip()) for line in sys.stdin], daemon=True).start()
    try:
        while True:
            time.sleep(0.05)
            key = None if keys.empty() else keys.get()
            if key == "q":
                break
            if key == "r":
                wrong = changed(places, "fresh")
                continue
            now = look(app)
            if key != "b" and now == was:
                continue
            # Until the editor has written everything.
            while (later := look(app)) != now or time.sleep(0.05):
                now = later
            names = {n for n in {*was, *now} if was.get(n) != now.get(n)}
            was = now
            if names:
                say("saved: " + ", ".join(sorted(names)[:5]))
            before = wrong
            try:
                wrong = changed(places, "code" if key != "b" and only_code(names) else "start")
                if before and not wrong:
                    for place in places:
                        place.tell("fine")
            except (OSError, RuntimeError, KeyError) as e:
                say(str(e))
    except KeyboardInterrupt:
        pass
    for place in places:
        try:
            place.end()
        except RuntimeError:
            pass


if __name__ == "__main__":
    main()
