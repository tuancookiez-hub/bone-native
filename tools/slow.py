"""What makes an app slow, found on this computer: without a phone, a simulator or a browser.

    bone slow [APP]            goes through the pages of the app and says what costs most, the worst first, and what to do about it
    bone slow [APP] --numbers  the numbers of every page as well
    bone slow [APP] --json     everything as one line of JSON, for scripts

It builds the app for this computer with the framework's own Runtime, presses whatever there is, and counts: views, views that the phone has to change after one press, rows
that are all made though few are seen, drawings while nobody touches anything, and dots of pictures. A computer is much faster than a phone, so believe the counts more than the
times. What only a phone does, such as laying out, painting and decoding, is not measured here.

An app begins empty, and an empty one is quick. Give yours a function with as much in it as somebody has after a year, and it begins with that:

    pub fn plenty() -> State { .. }

Only this tool and your tests call it, and a finished app does not have it."""
import argparse, json, os, pathlib, re, struct, subprocess, sys

import doctor
import explain
import live
import weight

ROOT = live.ROOT
TREE = ROOT / "build/slow"
PARTS = {"tools/live/form.blood": "bone/live_form.blood", "tools/live/state.blood": "bone/live_state.blood", "tools/live/look_in.blood": "bone/look_in.blood", "tools/slow.blood": "bone/live_slow.blood"}
PACKAGE = """Package {
    name: "slow"
    version: "0.1.0"
    deps: [
        Dep { name: "bone", source: .Path { path: "../bone" }, allow_ffi: true }
        Dep { name: "app", source: .Path { path: "../PLACE" }, allow_ffi: true, caps: [.Fs] }
    ]
}
"""
DOOR = """/// Written by tools/slow.py.
namespace slow

pub fn main() needs { std.sys.Stdio, std.sys.Clock } {
    let t = bone.Test.open<app.State, app.Msg>(STATE, app.draw, app.on)
    t.slow_walk()
}
"""
# Dots for one point on the sharpest phones.
SHARP = 3
# From here on something is told. Counts, because they are the same on a phone.
ROWS, VIEWS, CHANGED, LARGE = 30, 500, 60, 1_000_000
# Milliseconds of this computer for one drawing. At 120 pictures in a second a phone has 8 for everything.
LONG = 4.0


class Build(live.Build):
    """The development build of tools/live.py in a folder of its own, as a program for this computer."""

    def __init__(self, app):
        super().__init__(app, 0, "")
        # `inside`: tools/names.py leaves the interpreter and the add-ons out.
        self.env = {**{k: v for k, v in os.environ.items() if k != "BONE_LIVE_MODULE"}, "BONE_OTA_INSIDE": "1"}
        code = "\n".join(live.plain(p.read_text("utf-8")) for p in live.files(app) if p.suffix == ".blood" and not p.name.endswith("_tests.blood"))
        self.plenty = bool(re.search(r"^pub fn plenty\(\) -> State\b", code, re.M))

    def framework(self):
        live.copy_framework(("bone", "tools"), {*PARTS.values(), "bone/live_types.blood"})
        for name, to in PARTS.items():
            live.put(TREE / to, (ROOT / name).read_bytes())
        for door in ("entry", "droid"):
            (TREE / door).mkdir(exist_ok=True)
        live.put(TREE / "slow/main.blood", DOOR.replace("STATE", "app.plenty()" if self.plenty else "app.State {}"))

    def lock(self):
        done = live.run_all([sys.executable, "tools/names.py", "app"], cwd=TREE, env=self.env)
        if done.returncode:
            raise live.Broken((done.stderr or done.stdout).strip())
        parts = TREE / "bone/parts.blood"
        parts.write_bytes(parts.read_bytes().replace(b"OTA_INSIDE: bool = true", b"OTA_INSIDE: bool = false"))
        space = TREE / "workspace.blood"
        place = re.search(r'"([^"]+)"\] \}', space.read_text("utf-8"))[1]
        space.write_bytes(f'Workspace {{ members: ["bone", "{place}", "slow"] }}\n'.encode())
        live.put(TREE / "slow/package.blood", PACKAGE.replace("PLACE", place))
        done = self.blood("pkg", "lock")
        if done.returncode:
            raise live.Broken(self.readable(done))

    def program(self):
        out = "build/slow" + (".exe" if live.WINDOWS else "")
        self.make(lambda: self.blood("build", "slow.main", "--release", "-o", out))
        return TREE / out


def dots(path):
    """How many dots a picture has, from the first bytes of a PNG, JPEG, GIF or WebP, or None."""
    data = path.read_bytes()[:400_000]
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:4] == b"GIF8":
        return struct.unpack("<HH", data[6:10])
    if data[:4] == b"RIFF" and data[12:16] == b"VP8X":
        return tuple(int.from_bytes(data[i:i + 3], "little") + 1 for i in (24, 27))
    if data[:4] == b"RIFF" and data[12:16] == b"VP8 ":
        return tuple(n & 0x3FFF for n in struct.unpack("<HH", data[26:30]))
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 < len(data) and data[at] == 0xFF:
            kind, long = data[at + 1], struct.unpack(">H", data[at + 2:at + 4])[0]
            if 0xC0 <= kind <= 0xCF and kind not in (0xC4, 0xC8, 0xCC):
                return struct.unpack(">HH", data[at + 5:at + 9])[::-1]
            at += 2 + long
    return None


def read(text):
    """The lines of tools/slow.blood as pages: {key: {..}} in the order they were found, and how it ended."""
    pages, last, end = {}, "", None
    for line in text.splitlines():
        what, *more = line.split("\t")
        if what == "page":
            key, title, views, hidden, kept, best, frames, timers = more
            pages[key] = {"title": title or key, "views": int(views), "hidden": int(hidden), "kept": int(kept), "ms": int(best) / 1e6, "frames": int(frames) / 2, "timers": int(timers) / 2,
                          "every": [], "rows": [], "pictures": [], "did": []}
        elif what == "press":
            last = more[1]
        elif what == "end":
            end = more[1] == "1"
        elif what in ("every", "rows", "picture", "did") and more[0] in pages:
            page = pages[more[0]]
            if what == "every":
                page["every"].append(float(more[1]))
            elif what == "rows":
                page["rows"].append({"in": more[1], "name": more[2], "count": int(more[3]), "scrolls": more[4] == "1", "views": int(more[5])})
            elif what == "picture":
                page["pictures"].append({"path": more[1], "file": more[2], "wide": float(more[3]), "high": float(more[4])})
            else:
                page["did"].append({"press": more[1], "changed": int(more[2]), "of": int(more[3]), "stays": more[4] == "1"})
    return pages, last, end


def advice(pages, assets):
    """[(weight, what it is, what to do)], the worst first. The weight is about how many views too many, so that different things can be put in one order."""
    out, seen, files = [], set(), set()

    def add(weight_, mark, what, do):
        # The same thing on several pages, such as a page that stays below others, is told once.
        if mark not in seen:
            seen.add(mark)
            out.append((weight_, what, do))
    for page in pages.values():
        on = f"\"{page['title']}\""
        moves = round(page["frames"])
        if moves >= 20:
            add(moves * page["views"], ("moves", page["title"]), f"{on} draws {moves} times in a second while nobody touches it, with {page['views']} views each time. That empties the battery.",
                "Something in it moves for ever by `v.spring` or the like. Let the phone move it alone with `v.glide` (docs/guide/motion.md), or stop when it has arrived.")
        for ms in page["every"]:
            if ms < 250:
                add(1000 / ms * page["views"], ("every", ms), f"{on} has a v.every of {ms:g} ms: {1000 / ms:.0f} drawings in a second, with {page['views']} views each time.",
                    "For a clock 1000 is enough. What only moves belongs to `v.glide`, which draws nothing.")
        for rows in page["rows"]:
            where = rows["in"] or "the page"
            if rows["count"] >= ROWS:
                add(rows["views"] * 10, ("rows", where, rows["name"]), f"{on}: {where} makes all {rows['count']} of \"{rows['name']}\" at each message, {rows['views']} views, also those that nobody sees.",
                    "Use `v.list` when all rows have one height, else `v.feed`: they make only what is on the screen (docs/guide/lists.md).")
            elif rows["scrolls"]:
                add(rows["views"], ("rows", where, rows["name"]), f"{on}: {where} makes all {rows['count']} of \"{rows['name']}\" at each message. That is fine for so few, and not when there will be hundreds.",
                    "If this can grow, use `v.list` or `v.feed` (docs/guide/lists.md).")
        if page["views"] >= VIEWS and not any(r["count"] >= ROWS for r in page["rows"]):
            more = f", {page['hidden']} of them on pages and tabs that are not seen" if page["hidden"] * 3 > page["views"] else ""
            add(page["views"] * 4, ("views", page["views"] // 100), f"{on} is made of {page['views']} views at each message{more}.",
                ("Draw less on what is not seen: a page below another needs only its first screen. " if more else "") + "Parts that seldom change stay as they are with `v.keep_drawn` (docs/guide/speed.md).")
        for did in sorted(page["did"], key=lambda d: -d["changed"])[:1]:
            if did["stays"] and did["changed"] >= CHANGED and did["changed"] * 3 > did["of"]:
                add(did["changed"] * 6, ("did", did["press"]), f"{on}: a press on {did['press']} changes {did['changed']} of {did['of']} views on the phone.",
                    "When rows moved or went away, tell which is which with `v.list_by` and a key of the thing, not its place. When all change their color or size, that is so and rarely matters.")
        if page["ms"] >= LONG:
            add(page["ms"] * 200, ("ms", page["title"]), f"{on} takes {page['ms']:.1f} ms to draw on this computer. A phone is slower, and has 8 to 16 ms for everything.",
                "Look for a calculation in `draw`: sorting, searching, reading JSON. Do it once in `on` and keep the result in the state, or give it to `v.work` (docs/guide/speed.md).")
        for picture in page["pictures"]:
            path = assets / picture["file"]
            size = path.is_file() and dots(path)
            if not size:
                continue
            files.add(picture["file"])
            wide, high = size
            # Without a size of its own it is at most as wide as the page.
            needs = (picture["wide"] or 440) * SHARP, (picture["high"] or 956) * SHARP
            if wide * high >= LARGE and wide > needs[0] * 1.5 and high > needs[1] * 1.5:
                # It keeps its shape and fills the box in both directions.
                part = max(needs[0] / wide, needs[1] / high)
                shown = f"{picture['wide']:g} x {picture['high']:g} points" if picture["wide"] and picture["high"] else "at most as large as the screen"
                add(wide * high / 2000, ("picture", picture["file"]), f"{on}: {picture['file']} has {wide} x {high} dots and is shown {shown}. Unpacked it takes {weight.size(wide * high * 4)} of memory.",
                    f"Make it smaller: {round(wide * part)} x {round(high * part)} dots are enough for every phone.")
    for path in sorted(p for p in assets.rglob("*") if p.is_file()) if assets.is_dir() else []:
        name, size = path.relative_to(assets).as_posix(), path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and dots(path)
        if name not in files and size and size[0] * size[1] >= 4 * LARGE:
            add(size[0] * size[1] / 8000, ("file", name), f"{name} has {size[0]} x {size[1]} dots, more than any phone shows. No page that was seen has it. Unpacked it would take {weight.size(size[0] * size[1] * 4)} of memory.",
                "Make it as large as it is shown, three dots for each point.")
    return sorted(out, key=lambda one: -one[0])


def numbers(pages):
    lines = [f"{'views':>6} {'unseen':>6} {'taken over':>10} {'ms':>6} {'most changed by a press':>24}  page"]
    for page in pages.values():
        most = max((d for d in page["did"]), key=lambda d: d["changed"], default=None)
        lines.append(f"{page['views']:>6} {page['hidden']:>6} {page['kept']:>10} {page['ms']:>6.2f} {most['changed'] if most else 0:>24}  {page['title']}")
    return "\n".join([*lines, "unseen: on tabs and pages that are not on top. taken over: kept by v.keep_drawn. ms: one drawing on this computer, without the phone's part."])


def tell(pages, found, all_numbers, plenty, trouble=""):
    lines = [f"{len(pages)} page{'s' if len(pages) != 1 else ''} seen: " + ", ".join(f"\"{p['title']}\"" for p in list(pages.values())[:12]) + (" .." if len(pages) > 12 else ""), ""]
    if trouble:
        lines += [trouble, ""]
    for n, (_, what, do) in enumerate(found, 1):
        lines += [f"{n}. {what}", f"   {do}", ""]
    if not found:
        lines += ["Nothing that was seen makes it slow.", ""]
    if all_numbers:
        lines += [numbers(pages), ""]
    if not plenty:
        lines += ["The app began empty, and what is not there cannot be slow. `pub fn plenty() -> State` in app.blood lets it begin full: see bone slow --help."]
    lines += ["Counted on a computer, which is much faster than a phone: believe the counts, not the times. Every question to the phone was answered with no."]
    return "\n".join(lines)


def main(words, take_app, need):
    asked = argparse.ArgumentParser(prog="bone slow", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage="bone slow [APP] [--numbers] [--json]")
    asked.add_argument("--numbers", action="store_true", help=argparse.SUPPRESS)
    asked.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    asked.add_argument("app", nargs="?", help=argparse.SUPPRESS)
    said = asked.parse_args(words)
    app = take_app([said.app] if said.app else [])
    need(doctor.code()[1], "bone slow")
    os.environ.update(doctor.settings())
    live.TREE = TREE
    build = Build(app)
    build.framework()
    if not said.json:
        print(f"{build.name}: building for this computer ..", flush=True)
    try:
        program = build.program()
    except live.Broken as error:
        sys.exit(str(error))
    try:
        done = subprocess.run([str(program)], cwd=TREE, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
        text, wrong = done.stdout, done.stderr if done.returncode else ""
    except subprocess.TimeoutExpired as error:
        text, wrong = (error.stdout or b"").decode("utf-8", "replace") if isinstance(error.stdout, bytes) else error.stdout or "", "It was not done after four minutes"
    pages, last, more = read(text)
    if not pages:
        sys.exit("The app stopped before its first page:\n" + (wrong or text)[-1500:] + explain.below(wrong))
    found, trouble = advice(pages, app / "assets"), ""
    if wrong:
        why = next((line for line in wrong.splitlines() if "trap" in line), wrong.strip().splitlines()[-1] if wrong.strip() else "")
        trouble = f"The app stopped after a press on {last or 'nothing'}, so what comes behind that was not seen:\n   {why}" + explain.explain(wrong).replace("  > ", "\n   ")
    elif more:
        trouble = "It has more to press than was pressed here, so some pages may be missing."
    if said.json:
        print(json.dumps({"pages": list(pages.values()), "advice": [{"what": what, "do": do} for _, what, do in found], "stopped": trouble}))
    else:
        print(tell(pages, found, said.numbers, build.plenty, trouble))
    return 1 if wrong else 0
