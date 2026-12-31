"""One or two plain lines below what Blood says, for the mistakes that somebody new makes in an app: what it means there, and how to mend it.

    import explain
    explain.explain(text)      the lines, or "" when nothing is known about it. `text` is what `blood check`, `blood build` or `blood test` wrote

`bone dev`, `bone check` and `bone test` put them below Blood's own words and never in their place. Where Blood says itself what to do, nothing is added.
All of it is the one table MISTAKES. Each text in tools/explain_said.json is what Blood 0.0.28 really wrote, so after a new Blood the test says which lines no longer fit."""
import difflib, functools, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOST = 3
# What people write who know the web or another framework, and what it is here.
FIELDS = {"backgroundcolor": "background", "borderradius": "radius", "cornerradius": "radius", "fontsize": "font_size", "size": "font_size", "fontweight": "weight", "bold": "weight: .Bold", "fontfamily": "font",
          "textcolor": "color", "foreground": "color", "justifycontent": "justify", "alignitems": "align", "flexdirection": "dir", "direction": "dir", "margin": "margin_x and margin_y", "marginhorizontal": "margin_x",
          "marginvertical": "margin_y", "paddinghorizontal": "padding_x", "paddingvertical": "padding_y", "bordercolor": "border_color", "borderwidth": "border_width", "lineheight": "line_height",
          "letterspacing": "letter_spacing", "textalign": "text_align", "spacing": "gap", "tint": "color"}
VIEWS = {"column": "col", "vstack": "col", "hstack": "row", "div": "col", "box": "col", "view": "col", "container": "col", "stack": "col", "spacer": "space", "img": "image", "input": "field", "textfield": "field",
         "text_field": "field", "text_input": "field", "toggle": "switch", "checkbox": "switch", "link": "button", "scroll": "scroll", "scrollview": "scroll", "tap": "on_press", "on_tap": "on_press", "on_click": "on_press",
         "onclick": "on_press", "request": "fetch", "http": "fetch", "timer": "every", "interval": "every", "timeout": "after"}
LISTS = {"enumerate": "for i in 0..list.len() { .. list[i] .. }", "iter": "for x in list { .. }", "for_each": "for x in list { .. }", "foreach": "for x in list { .. }", "append": "list.push(x)", "add": "list.push(x)", "size": "list.len()",
         "length": "list.len()", "count": "list.len()", "map": "a `for` that pushes into a new list", "filter": "list.retain { x => .. }, or a `for` with an `if`", "join": "std.text.join(list, \", \")",
         "indexof": "list.find_index { x => x == y }", "position": "list.find_index { x => x == y }", "first": "list[0], after asking whether list.is_empty()", "last": "list[list.len() - 1], after asking whether list.is_empty()"}


class Said:
    """One message of Blood: its words, the file, the line, where in it, and the line of code."""

    def __init__(self, text):
        self.text = text
        found = re.search(r"([\w./-]+\.blood):(\d+)(?::(\d+))?", text)
        self.file, self.line, self.at = (found[1], int(found[2]), int(found[3] or 1)) if found else ("", 0, 1)
        code = re.search(rf"^\s*{self.line} \| ?(.*)$", text, re.M)
        self.code = code[1] if code else ""
        place = re.search(r"\((app[:.][\w.]+)\) at ", text)
        self.function = place[1].split(".")[-1] if place else ""

    @property
    def ours(self):
        """In the framework's own files, which the person did not write."""
        return bool(re.match(r"(.*/)?(bone|droid|entry|browser|slow)/[\w.]+\.blood$", self.file))

    def here(self):
        return self.code[self.at - 1:]


@functools.lru_cache(None)
def source():
    return "\n".join(p.read_text("utf-8") for p in sorted((ROOT / "bone").glob("*.blood")) if not p.name.endswith("_tests.blood"))


@functools.lru_cache(None)
def calls(kind):
    """{name: the names of what it wants} for View, Cmds or Test, from the framework's own code."""
    out = {}
    for name, inside in re.findall(rf"^pub fn {kind}\.(\w+)(?:<[^(]*>)?\(((?:[^()]|\([^()]*\))*)\)", source(), re.M):
        depth, parts, start = 0, [], 0
        for i, c in enumerate(inside):
            depth += (c in "([{<|" and not (c == "|" and depth)) - (c in ")]}" or c == ">" and inside[i - 1] != "-" or c == "|" and depth > 0)
            if c == "," and depth == 0:
                parts.append(inside[start:i])
                start = i + 1
        parts.append(inside[start:])
        out[name] = [re.sub(r"^\s*(?:mut|move) ", "", p).strip() for p in parts[1:] if p.strip()]
    return out


@functools.lru_cache(None)
def fields(kind):
    found = re.search(rf"^pub struct {kind}(?:<\w+>)? \{{\n(.*?)^\}}", source(), re.M | re.S)
    return re.findall(r"^\s+(?:pub )?(\w+):", found[1], re.M) if found else []


def near(name, known, table={}):
    said = table.get(name.lower())
    if said:
        return said
    found = difflib.get_close_matches(name, list(known), 1, 0.7)
    return found[0] if found else None


KINDS = {"v": "View", "cmds": "Cmds", "c": "Cmds", "t": "Test"}


def wants(s, m):
    """A call with too much or too little: what it takes, in the words of the framework."""
    call = re.match(r"(\w+)\.(\w+)\(", s.here())
    if m[1] == "1" and m[2] == "0" and re.search(r"\{\s*$", s.code):
        return "The views inside need the name of what they are drawn on: write `{ mut v =>` at the end of this line and not only `{`."
    known = calls(KINDS[call[1]]).get(call[2]) if call and call[1] in KINDS else None
    if not known:
        return None
    line = f"{call[1]}.{call[2]} takes {len(known)}: {', '.join(p.split(':')[0] for p in known)}" + ("" if all("=" not in p for p in known) else ". Those with a = may be left out")
    if known[0].startswith("key"):
        line += ". The key is a name of your own for this view, another one for each view beside it"
    if known[-1].split(":")[0] == "s":
        line += ". s is how it looks: bone.Style { .. }, or one that is ready, such as bone.BODY"
    return line + "."


def no_field(s, m):
    kind = re.findall(r"\bbone\.(\w+) \{", s.code[:s.at]) or re.findall(r"\bbone\.(\w+) \{", s.code) or ["Style"]
    better = near(m[1], fields(kind[-1]), FIELDS if kind[-1] == "Style" else {})
    return f"bone.{kind[-1]} has no {m[1]}." + (f" You mean: {better}." if better else " All that it has is in docs/guide/layout.md and text.md.")


def no_view(s, m):
    better = near(m[1], calls("View"), VIEWS)
    return f"There is no v.{m[1]}." + (f" You mean v.{better}: it takes {', '.join(p.split(':')[0] for p in calls('View').get(better, []))}." if better else " docs/guide/README.md says where each kind of view is explained.")


def no_cmd(s, m):
    better = near(m[1], calls("Cmds"))
    return f"There is no cmds.{m[1]}." + (f" You mean cmds.{better}." if better else " docs/guide/phone.md has what the phone can do.")


def no_name(s, m):
    name = m[1]
    if name in ("cmds", "cmds.") or name.startswith("cmds."):
        return "cmds is only there in `on`. `draw` shows and does nothing: send a message, such as with v.on_open(.Begin), and do it where `on` hears that."
    if name == "v" or name.startswith("v."):
        return "v is only there in `draw`. What `on` needs of it goes into the message, or into the state."
    if name in ("null", "nil", "undefined", "None"):
        return "Nothing is called .None, and only an Option can be that. A text without letters is \"\", a list with nothing in it []."
    if name in ("print", "println", "console.log", "log", "alert"):
        return "Into the phone's log goes cmds.log(\"..\"), in `on`. In a test: dbg(x)."
    if re.fullmatch(r"[A-Z]\w*", name) and re.search(rf"^pub (?:const|struct|enum) {name}\b", source(), re.M):
        return f"{name} belongs to the framework: write bone.{name}."
    if name.startswith("bone."):
        better = near(name[5:], re.findall(r"^pub (?:const|fn|struct|enum) (\w+)\b(?!\.)", source(), re.M))
        return f"The framework has no {name}." + (f" You mean bone.{better}." if better else "")
    if re.fullmatch(r"[A-Z]\w*", name) and s.function != "" or re.search(rf"[(,]\s*{re.escape(name)}\b", s.code) and name[:1].isupper():
        return f"A message begins with a dot: .{name}. It has to stand in `pub enum Msg` too."
    if re.fullmatch(r"[a-z]\w*", name) and "hint:" not in s.text:
        return f"Nothing here is called {name}. A field of the state is s.{name}, and a constant or a function has to stand in this file or in one with the same namespace."
    return None


def missing(s, m):
    field, whose = m[1], m[2]
    if whose == "app.State":
        return f"The app begins with State {{}}, so each field of it needs a value to begin with: give {field} one, such as `= false`, `= 0`, `= \"\"` or `= []`."
    if whose.startswith("app.Msg."):
        return f"This message carries something, so it needs that here: .{whose[8:]}(..)." if field.isdigit() else f"This message carries something, so it needs that here: .{whose[8:]} {{ {field}: .. }}."
    return f"{whose.split('.')[-1]} {{ .. }} needs {field} here, or a value to begin with where the struct is written."


def mismatch(s, m):
    want, got = m[1], m[2]
    whole = got in ("u8", "u16", "u32", "u64", "i32", "i64")
    if want == "f32" and got == "u64" and re.match(r"\d", s.here()):
        return "Sizes have a point: " + re.match(r"\d+", s.here())[0] + ".0."
    if want == "str" and (whole or got in ("f32", "f64", "bool")):
        return "A number becomes a text in quotes: \"${..}\", such as \"${s.count}\"."
    if want == "bone.Color":
        return "A color is bone.rgb(0x1E7B4F), or bone.WHITE, bone.BLACK, v.ink() and v.paper()."
    if want == "bool" and got == "()":
        return "One = puts something in. To compare, write ==."
    if got.startswith("std.Option<"):
        return "There may be nothing in it. Say what counts then, `.. ?? 0`, or look: `if x is .Some(n) { .. }`."
    return None


# What Blood writes, as a regular expression, and the lines for it: a text, or a function of the message and of what was found.
MISTAKES = [
    # What is written wrongly
    (r"unclosed_delimiter", "The bracket that opens here is never closed. Blood notices that further down, the mistake is in this line or just below."),
    (r"unterminated_string", "Somewhere above, or in this line, a \" is missing at the end of a text. Look for the line from which on everything has the color of a text."),
    (r"expected a newline or ';'", "Often a } is missing above this line: at the end of the arm, the `if` or the function before it."),
    (r"expected `\{`, found", "What belongs to an `if`, `for` or `while` always stands in braces: if s.busy { .. }"),
    (r"expected an unescaped identifier(?=[\s\S]*[!=]==)", "Equal is ==, and not equal is !=. There are no longer ones."),
    (r"expected `=>`, found `->`", "An arm of `match` has =>. The arrow -> only says what a function gives back."),
    (r"expected `:`, found `=`", "Each field says what it is: items: Vec<Item> = []"),
    # The state and the messages
    (r"non_exhaustive_match: no arm matches `(\w+)`", lambda s, m: f"`on` has to say what happens at each message. Add an arm for .{m[1]}, also when nothing happens: .{m[1]} => {{}}" if s.function == "on" else None),
    (r"no variant `(\w+)` on app\.Msg", lambda s, m: f"There is no message .{m[1]}. Add it to `pub enum Msg`, and an arm for it to `on`."),
    (r"missing_struct_field: missing field `(\w+): [^`]*` in `([\w.]+)`", missing),
    (r"cannot_mutate_immutable_borrow: this parameter is a read borrow", lambda s, m: "`draw` only shows. The state changes in `on`, when a message comes: v.on_press(.Add), v.on_open(.Begin) or v.every(..)." if s.function == "draw" else None),
    (r"cannot mutate local `(\w+)` through an immutable borrow", lambda s, m: f"`for {m[1]} in list` only looks at the list. To change what is in it: for {m[1]} in mut list {{ .. }}"),
    (r"unbound_name: app\.(Sound|State|Msg|draw|on)\b(?: is not bound|$)", lambda s, m: "Each app has a Sound, also a silent one. These three lines belong into app.blood:\n"
     "    pub struct Sound {}\n    pub fn Sound.new() -> Sound { Sound {} }\n    pub fn Sound.step(mut s: Sound, knobs: [f32; 64]) -> (f32, f32) { (0.0, 0.0) }"
     if m[1] == "Sound" else f"The framework looks for app.{m[1]}. Is `namespace app` the first line, and is {m[1]} written as in docs/guide/first-app.md?"),
    # Views
    (r"argument_arity_mismatch: expected (\d+) arguments?, got (\d+)", wants),
    (r"extra_struct_field: (\w+)", no_field),
    (r"no method `\.(\w+)` on `bone\.View<", no_view),
    (r"no method `\.(\w+)` on `bone\.Cmds<", no_cmd),
    (r"convention_mismatch: closure parameter 1 expects `move`", "What comes here is yours to keep, and that is said with `move`: { move r => .Loaded(r.body.clone()) }"),
    # Values
    (r"type_mismatch: expected `([^`]+)`, found `([^`]+)`", mismatch),
    (r"untyped_literal|type_mismatch: found `\?\d+`", "Nobody can tell what this will hold, so say it: let n: u32 = 0, or let list: Vec<str> = []"),
    (r"use_after_move: use of moved value", "What is given away once is gone. Give away a copy: .clone() at the place that is named last."),
    (r"unhandled_failure: `std\.num\.parse_", "The text may be no number. Say what counts then: std.num.parse_u32(text) ?? 0"),
    (r"unhandled_failure", "This may fail. Say what counts then, `.. ?? other`, or `try { .. } catch { _ => .. }`."),
    (r"no method `\.push` on `\[([\w.]+)\]`", lambda s, m: f"[T] is a look at a list, and a list that grows is Vec<T>: write Vec<{m[1].split('.')[-1]}> where the field is."),
    (r"no method `\.(\w+)` on `(?:std\.Vec<|\[)", lambda s, m: f"Lists have no .{m[1]} in Blood. Here it is: {LISTS[m[1].lower()]}" if m[1].lower() in LISTS else None),
    (r"unbound_name: ([\w.]+)", no_name),
    # What a test says
    (r"(\w+ '[^']*'|\w+) and (\w+ '[^']*'|\w+) have the same key", lambda s, m: "Two views beside each other have the same first text, by which they are told apart. In a loop put the number or an id into it: v.text(\"row$i\", ..)"),
    (r"assertion_failed in bone:bone\.Test\.(press_with|type_text|flip|slide|event|scroll_in)\b", "No view has the path that the test names. It is made of the names of all views around it: \"page/new/add\". t.sketch() shows what is there."),
    (r"assertion_failed in bone:bone\.Test\.(reply|fail_fetch)\b", "The app asked for nothing of that kind, so there is nothing to answer. The request must be drawn first, often after a message."),
    (r"The call \w+\.\w+: (?:phones know|no phone knows)", "A name in cmds.call or v.call is written wrongly. Most calls have a function of their own, such as cmds.play()."),
    (r"bounds_check in app:([\w.]+) at (\S+?):(\d+): index (\d+) out of bounds for len (\d+)", lambda s, m: f"{m[2].split('/')[-1]}, line {m[3]}, asks for place {m[4]} of a list that has {m[5]}. The first place is 0. Ask before: if i < list.len() {{ .. }}. On a phone this ends the app."),
    (r"integer_overflow in app:([\w.]+)", "The number became too large or smaller than 0. A u32 or u64 has no numbers below 0: ask before you take something away, or use i64."),
]


def messages(text):
    text = re.sub(r"\x1b\[[0-9;]*m", "", text).replace("\r", "")
    # Each begins like this, and a test that failed with its own line.
    parts = re.split(r"^(?=(?:refused [^\n]*?: )?\[\w+\] rejected |refused request: |  fail cases=)", text, flags=re.M)
    return [Said(part) for part in parts[1:]] or ([Said(text)] if text.strip() else [])


def explain(text):
    """The lines for all of it, at most for three different mistakes. The first one counts most."""
    said = messages(text)
    mine = [s for s in said if not s.ours] or said
    out = []
    for s in mine:
        for pattern, about in MISTAKES:
            found = re.search(pattern, s.text)
            line = found and (about(s, found) if callable(about) else about)
            if line:
                where = f"{s.file.split('/')[-1]}, line {s.line}: " if s.file and not s.ours and not line.startswith(s.file.split('/')[-1]) else ""
                if where + line not in out and not any(o.endswith(line) for o in out):
                    out.append(where + line)
                break
        if len(out) == MOST:
            break
    # One wrong sign, and Blood cannot read the file: then all that is in it is missing everywhere else.
    first = next((s for s in mine if re.search(r"syntax_error|old_syntax|unclosed_delimiter|unterminated_string", s.text)), None)
    if first and not first.ours and any(s.ours for s in said):
        words = re.search(r"(?:syntax_error|old_syntax|unclosed_delimiter|unterminated_string): (.*?)(?: \([\w./-]+\.blood\))? at ", first.text)
        out.insert(0, f"Only this one counts: {first.file.split('/')[-1]}, line {first.line}" + (f": {words[1]}." if words else ".") + " The others come from it, because Blood could not read the file.")
    return "\n".join("  > " + line.replace("\n", "\n    ") for line in out)


def below(text):
    """The same with an empty line before it, to put behind Blood's own words."""
    lines = explain(text)
    return "\n\n" + lines if lines else ""


def run(words, cwd):
    """Runs Blood as always, and writes the lines at the end when it did not go well."""
    color = ["--color=always"] if sys.stdout.isatty() else []
    with subprocess.Popen([*words, *color], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
        heard = []
        while part := child.stdout.read1(65536):
            heard.append(part)
            sys.stdout.buffer.write(part)
            sys.stdout.flush()
    if child.returncode:
        print(below(b"".join(heard).decode("utf-8", "replace")))
    return child.returncode
