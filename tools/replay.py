"""bone replay: makes a test of what `bone dev` has recorded.

    bone replay                     which recordings the app has
    bone replay FILE                writes a test of it to the end of the app's app_tests.blood
    bone replay FILE --show         only shows the test
    bone replay FILE --name "..."   gives it a name

Each line of the recording becomes a line of the test, so you can change it. FILE is a path, or a name in the folder `recordings` of the app."""
import json, pathlib, re, sys

SAME = {"tap": "tap", "focus": "focus", "blur": "blur", "submit": "submit", "swipe_back": "swipe_back", "pull": "pull"}


def text(value):
    """A text in Blood. A $ would be the beginning of a value there."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t") + '"'


def number(word):
    if not re.fullmatch(r"-?\d+(\.\d+)?(e[+-]?\d+)?", word):
        raise ValueError(word)
    return word if "." in word else word + ".0"


def step(line, count):
    """The lines of the test for one line of a recording."""
    word, _, rest = line.partition(" ")
    name = ""
    if rest.startswith('"'):
        name, end = json.JSONDecoder().raw_decode(rest)
        rest = rest[end:].strip()
    after = rest.split(" ")
    try:
        if word == "clock":
            return [f"t.now = {int(after[0])}"] + ([f"t.time_zone({int(after[1])})"] if len(after) > 1 else [])
        if word == "screen":
            return [f"assert t.play_line({text(line)})"]
        if word == "wait":
            return [f"t.wait({number(after[0])})"]
        if word in SAME:
            return [f"t.{SAME[word]}({text(name)})"]
        if word == "hold":
            return [f"assert t.play_line({text(line)})"]
        if word == "flip":
            return [f"t.flip({text(name)}, {'true' if after[0] == 'on' else 'false'})"]
        if word in ("slide", "scroll"):
            return [f"t.{'slide' if word == 'slide' else 'scroll_to'}({text(name)}, {number(after[0])})"]
        if word == "type":
            if rest.startswith('"'):
                return [f"t.type_text({text(name)}, {text(json.loads(rest))})"]
            left_out = "x" * (min(int(after[1]), 200) if after[0] == "letters" else 8)
            return ["// What was typed is not in the recording" + (", because it is secret." if after[0] == "secret" else ".") + " Write your own text here.", f"t.type_text({text(name)}, {text(left_out)})"]
        if word == "answer":
            if int(after[0]) == 0:
                return [f"assert t.play_line({text(line)})"]
            return ["// The answer itself is not in the recording. Put one here that your server could give.", f't.reply({text(name)}, {int(after[0])}, "")']
        if word == "choose":
            return [f"t.choose_at({int(after[0])})"]
        if word == "link":
            return [f"t.open_link({text(name)})"]
        if word == "news":
            return ["// Of news only the first word is in the recording.", f"t.news({text(name)})"]
        if word in ("back", "leave", "return"):
            return [f"t.{'come_back' if word == 'return' else word}()"]
        if word == "sound":
            return [f"t.sound_news({'true' if after[0] == 'on' else 'false'})"]
    except (ValueError, IndexError):
        pass
    sys.exit(f"Line {count} is not one of a recording: {line}")


def make(recording, name):
    lines = [f"test {text(name)} {{", "    let t = bone.Test.open<State, Msg>(State {}, draw, on)"]
    moves = {"tap", "hold", "flip", "back", "swipe_back", "choose", "link", "answer"}
    for count, line in enumerate(recording.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            if count > 1:
                lines.append("    // " + line[1:].strip())
            continue
        lines += ["    " + one for one in step(line, count)]
        if line.split(" ")[0] in moves:
            lines.append("    t.settle()")
    return "\n".join([*lines, "    // Say here what should be true now, for example: assert t.text(\"page/total\") == \"3\"", "}"]) + "\n"


def main(words, take_app):
    if "--help" in words or "-h" in words:
        print(__doc__)
        return 0
    show = "--show" in words
    words = [w for w in words if w != "--show"]
    name = None
    if "--name" in words:
        i = words.index("--name")
        if i + 1 >= len(words):
            sys.exit("--name wants a name")
        name = words[i + 1]
        del words[i:i + 2]
    # A file says whose it is, so that this works from anywhere. Otherwise it is the app you are in.
    file = pathlib.Path(words[0]).resolve() if words and pathlib.Path(words[0]).is_file() else None
    app = file.parent.parent if file and file.parent.name == "recordings" and (file.parent.parent / "package.blood").is_file() else take_app([])
    folder = app / "recordings"
    if not words:
        found = sorted(folder.glob("*.txt")) if folder.is_dir() else []
        print("\n".join(f.name for f in found) or "No recordings yet. In `bone dev`, t begins and ends one.")
        return 0
    if len(words) > 1:
        sys.exit("bone replay takes one recording at a time. See: bone replay --help")
    file = file or next((f for f in (folder / words[0], folder / (words[0] + ".txt")) if f.is_file()), None)
    if not file:
        sys.exit(f"There is no recording {words[0]} in {folder}")
    test = make(file.read_text("utf-8"), name or f"recorded {file.stem}")
    if show:
        print(test, end="")
        return 0
    to = app / "app_tests.blood"
    old = to.read_text("utf-8") if to.is_file() else "namespace app\n"
    head = test.split("\n")[0]
    if head in old:
        sys.exit(f"{to} has a test of this name already. Give another one: --name \"...\"")
    to.write_bytes((old.rstrip("\n") + "\n\n" + test).encode())
    print(f"{to} has a new test: {re.match(r'test (.*) {', head)[1]}. Look through it, then: bone test")
    return 0
