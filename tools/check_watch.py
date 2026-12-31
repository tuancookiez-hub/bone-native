"""Stands beside the app that checks itself: python3 tools/check_watch.py ios|android APP.app|APP.apk FOLDER

tools/check_phone.sh calls it. It installs the app and starts it, gives it a local server, does for it what an app cannot do by itself (the lines `asks: ..`),
starts it again when it ended or hangs, and films it. FOLDER then has the lines in report.txt, the films, and the phone's log for each unwanted end.
At its end it takes the app and all settings away again, and prints the lines that are not `ok`."""
import datetime, json, pathlib, plistlib, re, shutil, signal, subprocess, sys, threading, time

root = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "examples/check"))
import server

PORT = 8399
APP_ID = plistlib.loads((root / "examples/check/Info.plist").read_bytes())["CFBundleIdentifier"]
# Longer than the longest step, which has 60 seconds. Then the app hangs.
QUIET = 80
# All of it should take about 12 minutes.
WHOLE = 40 * 60
STARTS = 40


def run(*words, wait=60, text=True):
    """What a command says. A failure is an empty answer: one wish that does not work must not stop the rest."""
    try:
        got = subprocess.run([str(w) for w in words], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=wait)
    except (subprocess.TimeoutExpired, OSError) as error:
        return f"failed: {error}" if text else b""
    out = got.stdout if got.returncode == 0 or text else b""
    return out.decode("utf-8", "replace") if text else out


class Android:
    can = "screen tap double hold swipe carry type back keys leave link share dark contrast large turn kill again closed choose refresh place contacts calendar photos film"
    away = ["CAMERA", "RECORD_AUDIO", "ACCESS_COARSE_LOCATION", "ACCESS_FINE_LOCATION", "ACCESS_BACKGROUND_LOCATION", "POST_NOTIFICATIONS", "READ_CONTACTS", "WRITE_CONTACTS",
            "READ_CALENDAR", "WRITE_CALENDAR", "READ_MEDIA_IMAGES", "ACTIVITY_RECOGNITION", "BLUETOOTH_SCAN", "BLUETOOTH_CONNECT"]

    def __init__(self, app, out):
        self.app, self.out, self.films, self.filming = app, out, 0, None
        self.stopped = threading.Event()
        # The phone's own answer to `getprop` comes with an end of the line.
        if int(self.shell("getprop ro.build.version.sdk").strip() or 0) >= 34:
            self.can += " shot"

    def shell(self, words, wait=30):
        return run("adb", "shell", words, wait=wait)

    def install(self):
        self.leave_nothing()
        said = run("adb", "install", "-r", self.app, wait=300)
        if "Success" not in said:
            sys.exit(f"it could not be installed: {said}")
        for one in self.away:
            self.shell(f"pm grant {APP_ID} android.permission.{one}")
        run("adb", "reverse", f"tcp:{PORT}", f"tcp:{PORT}")
        self.place("48.8584", "2.2945")
        self.shell("settings put secure location_mode 3; input keyevent WAKEUP; wm dismiss-keyguard")
        # Android looks at areas every half an hour, which nobody can wait for.
        self.shell("settings put global location_background_throttle_proximity_alert_interval_ms 1000")
        run("adb", "logcat", "-c")
        self.log = subprocess.Popen(["adb", "logcat", "-v", "brief"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.lines, self.raw = [], []
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        for line in self.log.stdout:
            line = line.decode("utf-8", "replace").rstrip()
            self.raw = self.raw[-3000:] + [line]
            # I/bone    ( 1234): check ok files.write
            if re.match(r"^[EF]/(bone|DEBUG|AndroidRuntime)", line):
                (self.out / "faults.txt").open("a", encoding="utf-8").write(line + "\n")
            if found := re.match(r"^I/[^(]*\(\s*\d+\): check (.*)$", line):
                self.lines.append(found[1])

    def news(self):
        new, self.lines = self.lines, []
        return new

    def start(self):
        self.shell(f"monkey -p {APP_ID} -c android.intent.category.LAUNCHER 1")

    def lives(self):
        return bool(re.search(r"\d", self.shell(f"pidof {APP_ID}")))

    def end(self):
        self.shell(f"am force-stop {APP_ID}")

    def end_softly(self):
        """As the phone does it to an app that is out of sight: it keeps its state, and jobs stay planned."""
        self.shell("input keyevent HOME")
        time.sleep(5)
        self.shell(f"am kill {APP_ID}")
        time.sleep(1)
        if self.lives():
            # Android keeps an app that plays or loads. Then harder, by its number, which only a phone for developers allows.
            self.shell(f"su 0 kill -9 $(pidof {APP_ID})")

    def screen(self):
        # A menu that floats over a marked text is a window of its own. First, because the tool below may close it.
        floats = self.shell("dumpsys window windows | grep -E 'Window #' | grep -iE 'popup|floating'")
        self.shell("uiautomator dump --compressed /data/local/tmp/check.xml")   # without it also what a screen reader leaves out
        seen = self.shell("cat /data/local/tmp/check.xml")
        return seen + floats

    def place(self, lat, lon):
        run("adb", "emu", "geo", "fix", lon, lat)

    def tap_word(self, word):
        for _ in range(3):
            self.shell("uiautomator dump /data/local/tmp/check.xml")
            seen = self.shell("cat /data/local/tmp/check.xml")
            if at := re.search(rf'text="{word}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', seen):
                x, y, right, low = map(int, at.groups())
                self.shell(f"input tap {(x + right) // 2} {(y + low) // 2}")
                return

    def does(self, what, words):
        w = words.split()
        if what == "tap":
            self.shell(f"input tap {words}")
        elif what == "double":
            self.shell(f"input tap {words}; input tap {words}")
        elif what == "hold":
            self.shell(f"input swipe {words} {words} 1000")
        elif what == "swipe":
            self.shell(f"input swipe {words} 300")
        elif what == "carry":
            self.shell(f"input draganddrop {words} 1500")
        elif what == "type":
            self.shell(f"input tap {w[0]} {w[1]}")
            time.sleep(1.5)
            self.shell(f"input text {w[2]}")
        elif what == "back":
            self.shell("input keyevent BACK")
        elif what == "keys":
            self.shell("input keycombination CTRL_LEFT S")
            time.sleep(6)
            # After a field with an open keyboard has gone, Android swallows the first press now and then, in a plain Kotlin app just as often. Nobody else is
            # to blame for a second one that is not heard.
            if not any("check ok touch.keys" in line for line in self.raw):
                self.lines.append("Android did not hand over the first press of the keys, so they are pressed again")
                self.shell("input keycombination CTRL_LEFT S")
        elif what == "shot":
            self.shell("input keyevent SYSRQ")
        elif what == "choose":
            self.tap_word("First")
        elif what == "leave":
            self.shell("input keyevent HOME")
            time.sleep(3)
            self.start()
        elif what == "link":
            self.shell(f"am start -a android.intent.action.VIEW -d '{words}' {APP_ID}")
        elif what == "share":
            self.shell(f"am start -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT '{words}' -p {APP_ID}")
        elif what in ("dark", "light"):
            self.shell(f"cmd uimode night {'yes' if what == 'dark' else 'no'}")
        elif what in ("contrast", "plain"):
            on = what == "contrast"
            self.shell(f"settings put secure contrast_level {1.0 if on else 0.0}; settings put secure font_weight_adjustment {300 if on else 0}")
        elif what in ("large", "small"):
            self.shell(f"settings put system font_scale {'1.3' if what == 'large' else '1.0'}")
        elif what in ("turn", "upright"):
            self.shell(f"settings put system accelerometer_rotation 0; settings put system user_rotation {1 if what == 'turn' else 0}")
        elif what == "place":
            self.place(*w)
        elif what == "refresh":
            self.shell(f"cmd jobscheduler run -f {APP_ID} 7303")   # REFRESH_JOB in bone/refresh_droid.blood
        elif what in ("kill", "again"):
            self.end_softly()
            self.start()
        elif what == "closed":
            self.end_softly()
            self.here.closed = True
            self.shell(f"cmd jobscheduler run -f {APP_ID} 7303")
            time.sleep(12)
            self.end_softly()
            self.start()
        elif what == "film":
            self.film()

    def film(self):
        """Android ends a film after three minutes, so another one begins then."""
        if self.filming:
            return
        def go():
            while not self.stopped.is_set() and self.films < 6:
                self.films += 1
                self.recorder = subprocess.Popen(["adb", "shell", f"screenrecord --bit-rate 4000000 --time-limit 180 /sdcard/check{self.films}.mp4"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.recorder.wait()
                time.sleep(0.2)
        self.filming = threading.Thread(target=go, daemon=True)
        self.filming.start()

    def film_ends(self):
        self.stopped.set()
        self.shell("pkill -INT screenrecord")
        if self.filming:
            self.filming.join(20)
            time.sleep(2)
        for n in range(1, self.films + 1):
            run("adb", "pull", f"/sdcard/check{n}.mp4", self.out / f"film{n}.mp4", wait=120)

    def why(self):
        return "\n".join(self.raw[-400:])

    def picture(self, to):
        to.write_bytes(run("adb", "exec-out", "screencap", "-p", text=False))

    def leave_nothing(self):
        self.does("light", "")
        self.does("small", "")
        self.does("plain", "")
        self.shell("settings put system user_rotation 0; settings put system accelerometer_rotation 1")
        self.shell("settings delete global location_background_throttle_proximity_alert_interval_ms")
        self.shell("rm -f /sdcard/check*.mp4 /data/local/tmp/check.xml")
        run("adb", "uninstall", APP_ID)
        run("adb", "reverse", "--remove", f"tcp:{PORT}")
        if getattr(self, "log", None):
            self.log.kill()


class Iphone:
    can = "leave dark contrast large kill again place contacts calendar film"
    # Not the photos: iOS 26.5 asks all the same, once for adding and once for the rest, and no tool can answer. That was tried on iOS 27.
    given = ["contacts", "calendar", "reminders", "location-always", "microphone", "motion"]

    def __init__(self, app, out):
        self.app, self.out, self.filming, self.seen = app, out, None, 0
        self.idb = shutil.which("idb")
        on = re.search(r"\(([0-9A-F-]{36})\) \(Booted\)", run("xcrun", "simctl", "list", "devices", "booted"))
        self.which = ["--udid", on[1]] if on else []
        if self.idb:
            self.can += " tap double hold swipe type choose back link screen"

    def sim(self, *words, wait=60):
        return run("xcrun", "simctl", *words, wait=wait)

    def install(self):
        self.leave_nothing()
        said = self.sim("install", "booted", self.app, wait=300)
        home = self.sim("get_app_container", "booted", APP_ID, "data").strip()
        if not home.startswith("/"):
            sys.exit(f"it could not be installed: {said} {home}")
        self.file = pathlib.Path(home) / "Library/Application Support/bone_files/check.txt"
        for one in self.given:
            self.sim("privacy", "booted", "grant", one, APP_ID)
        self.place("48.8584", "2.2945")
        self.began = datetime.datetime.now()

    def news(self):
        try:
            # Only whole lines. The app writes a new file when it begins from the start.
            data = self.file.read_bytes()
        except OSError:
            return []
        if len(data) < self.seen:
            self.seen = 0
        whole = data[:data.rfind(b"\n") + 1]
        new, self.seen = whole[self.seen:], len(whole)
        return new.decode("utf-8", "replace").splitlines()

    def start(self):
        self.sim("launch", "booted", APP_ID)

    def lives(self):
        return any(line.split()[0].isdigit() for line in self.sim("spawn", "booted", "launchctl", "list").splitlines() if APP_ID in line)

    def end(self):
        self.sim("terminate", "booted", APP_ID)

    def end_softly(self):
        # Another app in front, as when a person leaves: that is when the state is kept.
        self.sim("launch", "booted", "com.apple.Preferences")
        time.sleep(6)
        self.end()

    def screen(self):
        return run(self.idb, "ui", "describe-all", *self.which) if self.idb else ""

    def place(self, lat, lon):
        self.sim("location", "booted", "set", f"{lat},{lon}")

    def finger(self, *words):
        # Without it idb lifts the finger in the same moment, and then not even a switch of iOS feels it.
        if words[0] == "tap" and "--duration" not in words:
            words += ("--duration", "0.1")
        said = run(self.idb, "ui", *words, *self.which)
        if said.strip():
            (self.out / "idb.txt").open("a").write(said + "\n")

    def tap_word(self, *names):
        """Presses the first thing on the screen that has one of these names, also in a question of iOS itself."""
        for _ in range(4):
            try:
                seen = json.loads(run(self.idb, "ui", "describe-all", *self.which))
            except ValueError:
                seen = []
            for one in seen:
                if one.get("AXLabel") in names:
                    at = one["frame"]
                    self.finger("tap", str(int(at["x"] + at["width"] / 2)), str(int(at["y"] + at["height"] / 2)))
                    return True
            time.sleep(1)
        return False

    def does(self, what, words):
        w = words.split()
        if what == "tap":
            self.finger("tap", *w)
        elif what == "choose":
            self.tap_word("First")
        elif what == "back":
            # The arrow in the header. idb cannot swipe from the edge: not even a bare UIScreenEdgePanGestureRecognizer hears it.
            self.finger("tap", "24", "86")
        elif what == "link":
            self.sim("openurl", "booted", words)
            # iOS asks first, in a question that no tool can read. Where its button stands on an iPhone 17.
            for _ in range(4):
                time.sleep(4)
                # The app has it, and is at its next step already.
                if b"ok touch.link_in" in self.file.read_bytes():
                    break
                self.finger("tap", "268", "472")
        elif what == "double":
            # Each start of idb takes a while, so both at once.
            both = [subprocess.Popen([self.idb, "ui", "tap", *w, "--duration", "0.05", *self.which]) for _ in range(2)]
            for one in both:
                one.wait(20)
        elif what == "hold":
            self.finger("tap", *w, "--duration", "1.0")
        elif what == "swipe":
            self.finger("swipe", *w, "--duration", "0.3")
        elif what == "type":
            self.finger("tap", w[0], w[1])
            time.sleep(1.5)
            self.finger("text", w[2])
        elif what == "leave":
            self.sim("launch", "booted", "com.apple.Preferences")
            time.sleep(4)
            self.start()
        elif what in ("dark", "light"):
            self.sim("ui", "booted", "appearance", what)
        elif what in ("contrast", "plain"):
            self.sim("ui", "booted", "increase_contrast", "enabled" if what == "contrast" else "disabled")
        elif what in ("large", "small"):
            self.sim("ui", "booted", "content_size", "accessibility-medium" if what == "large" else "large")
        elif what == "place":
            self.place(*w)
        elif what in ("kill", "again"):
            self.end_softly()
            self.start()
        elif what == "film":
            self.film()

    def film(self):
        if not self.filming:
            self.filming = subprocess.Popen(["xcrun", "simctl", "io", "booted", "recordVideo", "--codec", "h264", "--force", str(self.out / "film1.mp4")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def film_ends(self):
        if self.filming:
            self.filming.send_signal(signal.SIGINT)
            try:
                self.filming.wait(60)
            except subprocess.TimeoutExpired:
                self.filming.kill()

    def why(self):
        reports = sorted((pathlib.Path.home() / "Library/Logs/DiagnosticReports").glob("Check*"), key=lambda p: p.stat().st_mtime)
        fresh = [p for p in reports if p.stat().st_mtime > self.began.timestamp()]
        log = self.sim("spawn", "booted", "log", "show", "--last", "1m", "--style", "compact", "--predicate", 'process == "Check"', wait=90)
        return (fresh[-1].read_text("utf-8", "replace")[:60000] + "\n\n" if fresh else "") + "\n".join(log.splitlines()[-200:])

    def picture(self, to):
        self.sim("io", "booted", "screenshot", to)

    def leave_nothing(self):
        self.does("light", "")
        self.does("small", "")
        self.does("plain", "")
        self.sim("location", "booted", "clear")
        self.sim("terminate", "booted", APP_ID)
        self.sim("uninstall", "booted", APP_ID)
        self.sim("privacy", "booted", "reset", "all", APP_ID)


def watch(phone, out):
    """Until the app says that it is done. All lines that it wrote."""
    all_, starts, ends = [], 1, 0
    began = heard = time.monotonic()
    phone.start()
    while time.monotonic() - began < WHOLE:
        time.sleep(0.3)
        new = phone.news()
        for line in new:
            heard = time.monotonic()
            all_.append(line)
            if line.startswith("done: "):
                return all_
            if line.startswith("asks: "):
                what, _, words = line[6:].partition(" ")
                phone.does(what, words)
                heard = time.monotonic()
        if new:
            continue
        silent = time.monotonic() - heard
        # Looking costs time itself, so not at each turn.
        gone = silent > 4 and not phone.lives()
        if not gone and silent < QUIET:
            continue
        # Its last lines may come only now.
        time.sleep(1)
        late = phone.news()
        if late:
            all_ += [line for line in late if not line.startswith("asks: ")]
            if any(line.startswith("done: ") for line in late):
                return all_
        ends += 1
        if starts >= STARTS:
            all_.append(f"wrong the check: it was started {starts} times, which is enough")
            return all_
        (out / f"end{ends}.txt").write_text(f"{'it was gone' if gone else 'it hung'} after: {all_[-1] if all_ else 'nothing'}\n\n{phone.why()}", "utf-8")
        if not gone:
            phone.picture(out / f"end{ends}.png")
            phone.end()
            time.sleep(1)
        if not all_ and starts == 3:
            return ["wrong the check: the app ended three times and never said a word"]
        starts += 1
        phone.start()
        heard = time.monotonic()
    all_.append(f"wrong the check: it was not done after {WHOLE // 60} minutes")
    return all_


def main():
    kind, app, out = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    phone = (Iphone if kind == "ios" else Android)(app, out)
    with server.start(out, PORT, phone.can, screen=phone.screen) as here:
        phone.here = here
        threading.Thread(target=here.serve_forever, daemon=True).start()
        try:
            phone.install()
            lines = watch(phone, out)
            phone.film_ends()
            # The report that the app sends at its end is on its way.
            time.sleep(2)
        finally:
            phone.leave_nothing()
            here.shutdown()
    (out / "report.txt").write_text("\n".join(lines) + "\n", "utf-8")
    # `ok` and what the app asked for are in the file. Here only what somebody has to read.
    for line in lines:
        if not line.startswith(("ok ", "asks: ", "begins ")):
            print(line)
    done = lines and lines[-1].startswith("done: ")
    print(f"{out}: report.txt and {len(list(out.glob('film*.mp4')))} films, {len(list(out.glob('end*.txt')))} ends that nobody asked for")
    # The end that the app makes on purpose, last.crash, leaves a file too.
    sys.exit(0 if done and not any(line.startswith("wrong ") for line in lines) else 1)


if __name__ == "__main__":
    main()
