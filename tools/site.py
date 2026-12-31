#!/usr/bin/env python3
"""Builds the web site of Bone Native into a folder: the front page, the guide, and examples that run in the browser.

    python tools/site.py OUT             everything. Needs Blood and Clang, as `bone dev --browser` does
    python tools/site.py OUT --again     takes the examples as they were compiled last time, for work on the pages

The result is plain files with relative addresses, so any web server shows it, below any path. Nothing in it comes from another server. To look at it:

    python -m http.server --directory OUT --bind 127.0.0.1

The pages are made of docs/guide/*.md, README.md (its numbers) and the folder `site`. The phones are those of `bone dev --browser`, copied from tools/live
as they are; site/static.js answers there what the tool answers on a developer's computer. A link inside the site that leads nowhere ends the build."""
import argparse, html, html.parser, json, os, pathlib, plistlib, posixpath, re, shutil, sys, urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor

ROOT = doctor.ROOT
FROM = ROOT / "site"
MADE = ROOT / "build/site"
GITHUB = "https://github.com/tuancookiez-hub/bone-native"
# Only for what needs a whole address: the picture that other sites show beside a link, and the page for a wrong address.
HOME = "https://tuancookiez-hub.github.io/bone-native/"
# The examples that run on the site: folder, name, what it is, what to try.
EXAMPLES = [
    ("hello", "Counter", "The smallest app: a number and a button. Its whole code fits on one screen.", "Press the button."),
    ("list", "Shopping list", "What the first lesson of the guide builds: a field, a list, and saving.", "Type a thing and press Add. Tick it off, or drag its row to the left."),
    ("looks", "Looks", "The four usual kinds of text, a number that rolls, and a title that arrives.", "Press Next week a few times."),
    ("reach", "Letters", "Pages that slide in, and a layout that runs from the right for Arabic.", "Choose Right at the top. Open a letter, and drag from the edge of the screen to go back."),
    ("words", "Four languages", "English, Arabic, Spanish and Polish, with each language's own plurals and numbers.", "Press the buttons, then choose another language."),
    ("ink", "Ink", "A drawing, a text with mixed styles, and a font of its own.", "Look at it with large text, and as an Android phone."),
    ("tour", "Tour", "Most parts in one app: typing, switches, a sheet, questions, a list of 1,000 rows and a chat.", "Open the second page, pull the first one down, press Ask."),
]
LIVE = {e[0] for e in EXAMPLES}


class Broken(Exception):
    """What is wrong, as the person should read it."""


# ---------------------------------------------------------------- code with a little color

WORDS = set("namespace pub priv fn struct enum layer linear let mut move match if else for in while return const is catch break continue provide test assert true false derive".split())
KINDS = set("u8 u16 u32 u64 i8 i16 i32 i64 f32 f64 bool str".split())
PIECE = re.compile(r"""(?P<c>//[^\n]*)|(?P<s>r\#".*?"\#|'(?:\\.[^']*|[^'\\])')|(?P<q>")|(?P<a>@\w+)|(?P<n>\b\d[\d_]*(?:\.\d+)?(?:x[0-9A-Fa-f_]+)?\w*)|(?P<v>\.[A-Z]\w*)|(?P<w>[A-Za-z_]\w*)|(?P<o>[{}])""", re.S | re.X)


def mark(kind, text):
    return f'<i class="{kind}">{html.escape(text, False)}</i>'


def blood(text):
    """Blood code as HTML. It only knows how things look, so it also takes the pieces of an app that the guide shows."""
    return colored(text, 0, False)[0]


def colored(text, at, inside):
    """From `at` on, to the end or, `inside` a string, to the bracket that closes the piece of code there."""
    out, depth = [], 0
    while at < len(text):
        found = PIECE.search(text, at)
        if not found:
            break
        out.append(html.escape(text[at:found.start()], False))
        kind, word, at = found.lastgroup, found[0], found.end()
        if kind == "q":
            piece, at = quoted(text, at)
            out.append(piece)
        elif kind == "o":
            depth += 1 if word == "{" else -1
            if inside and depth < 0:
                return "".join(out), at
            out.append(word)
        elif kind == "w":
            look = "k" if word in WORDS else "t" if word in KINDS or word[0].isupper() else "f" if text[at:at + 1] == "(" else ""
            out.append(mark(look, word) if look else word)
        else:
            out.append(mark({"a": "k", "v": "t"}.get(kind, kind), word))
    out.append(html.escape(text[at:], False))
    return "".join(out), len(text)


def quoted(text, at):
    """A string, whose first quote stands before `at`. The code in it, ${like.this}, is code again."""
    out, begin = [], at - 1
    while at < len(text) and text[at] != '"':
        if text[at] == "\\":
            at += 2
        elif text.startswith("${", at):
            out.append(mark("s", text[begin:at + 2]))
            piece, at = colored(text, at + 2, True)
            out.append(piece)
            begin = at - 1
        else:
            at += 1
    at = min(at + 1, len(text))
    out.append(mark("s", text[begin:at]))
    return "".join(out), at


def code(text, kind):
    if kind == "blood":
        inner = blood(text)
    elif kind in ("sh", "bash", "yaml"):
        inner = re.sub(r"(^|\s)(#[^\n]*)", r'\1<i class="c">\2</i>', html.escape(text, False))
    elif kind in ("xml", "html"):
        inner = re.sub(r"(&lt;/?)([\w:]+)", r'\1<i class="k">\2</i>', html.escape(text, False))
    else:
        inner = html.escape(text, False)
    return f'<pre class="code" tabindex="0"><code>{inner}</code></pre>'


# ---------------------------------------------------------------- Markdown, as far as the guide uses it

INLINE = re.compile(r"""\\(?P<plain>[\\`*_{}\[\]()#+.!|<>-])|(?P<tick>`+)(?P<code>.+?)(?<!`)(?P=tick)(?!`)|(?P<pic>!?)\[(?P<text>(?:[^\[\]`]|`[^`]*`|\[[^\]]*\])*)\]\((?P<to>[^)\s]+)(?:\s+"[^"]*")?\)"""
                    r"""|<(?P<auto>https?://[^>\s]+)>|(?P<tag></?(?:br|b|i|em|strong|kbd|sub|sup|code)\s*/?>)|\*\*(?P<bold>(?:`[^`]*`|(?!\*\*).)+)\*\*|(?<![\w*])\*(?=\S)(?P<slant>(?:`[^`]*`|[^*`])+)(?<=\S)\*(?![\w*])""", re.S)


def inline(text, link):
    """One run of text. `link` turns an address of the source into one of the site."""
    out, at = [], 0
    for m in INLINE.finditer(text):
        out.append(html.escape(text[at:m.start()], False))
        at = m.end()
        if m["plain"]:
            out.append(html.escape(m["plain"], False))
        elif m["code"] is not None:
            inner = m["code"]
            out.append(f"<code>{html.escape(inner[1:-1] if inner[0] == inner[-1] == ' ' and inner.strip() else inner, False)}</code>")
        elif m["to"]:
            to = html.escape(link(m["to"]))
            out.append(f'<img src="{to}" alt="{html.escape(m["text"])}" loading="lazy">' if m["pic"] else f'<a href="{to}">{inline(m["text"], link)}</a>')
        elif m["auto"]:
            out.append(f'<a href="{html.escape(m["auto"])}">{html.escape(m["auto"], False)}</a>')
        elif m["tag"]:
            out.append(m["tag"])
        elif m["bold"]:
            out.append(f"<strong>{inline(m['bold'], link)}</strong>")
        else:
            out.append(f"<em>{inline(m['slant'], link)}</em>")
    out.append(html.escape(text[at:], False))
    return "".join(out)


def bare(piece):
    """The text of a piece of HTML."""
    return html.unescape(re.sub(r"<[^>]+>", "", piece))


def slug(text, used):
    """The name of a heading, made as GitHub makes it, so that a link works in both places."""
    name = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
    n = used.get(name, -1) + 1
    used[name] = n
    return f"{name}-{n}" if n else name


def cells(line):
    line = re.sub(r"^\s*\||\|\s*$", "", line.strip())
    return [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|(?=(?:[^`]*`[^`]*`)*[^`]*$)", line)]


ITEM = re.compile(r"(\s*)([-*+]|\d+[.)])\s+(.*)")
RULER = re.compile(r"\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-*:?\s*)*$")


def markdown(text, link=lambda to: to, headings=None, used=None):
    """HTML of a Markdown text. `headings` gets (depth, name, HTML) of each heading."""
    lines, out, i, used = text.replace("\t", "    ").split("\n"), [], 0, {} if used is None else used
    begins = lambda line: re.match(r"\s*(```|#{1,6} |>|<(?!https?:)[a-z/!])|\s*([-*+]|1[.)])\s", line)
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif fence := re.match(r"(\s*)(`{3,})\s*(\w*)", line):
            body, i = [], i + 1
            while i < len(lines) and not re.match(rf"\s*{fence[2]}`*\s*$", lines[i]):
                body.append(re.sub(rf"^ {{0,{len(fence[1])}}}", "", lines[i]))
                i += 1
            if i == len(lines):
                raise Broken(f"a piece of code has no end: {line.strip()} {body[0] if body else ''}")
            i += 1
            out.append(code("\n".join(body), fence[3]))
        elif head := re.match(r"(#{1,6})\s+(.*?)\s*#*$", line):
            inner = inline(head[2], link)
            name, depth = slug(bare(inner), used), len(head[1])
            if headings is not None:
                headings.append((depth, name, inner))
            out.append(f'<h{depth} id="{name}">{inner}' + (f' <a class="here" href="#{name}" aria-label="Link to this part">#</a>' if depth > 1 else "") + f"</h{depth}>")
            i += 1
        elif re.match(r"\s*([-*_])(\s*\1){2,}\s*$", line):
            out.append("<hr>")
            i += 1
        elif "|" in line and i + 1 < len(lines) and "|" in lines[i + 1] and RULER.match(lines[i + 1]):
            top, i, rows = cells(line), i + 2, []
            while i < len(lines) and "|" in lines[i]:
                rows.append(cells(lines[i]))
                i += 1
            row = lambda all_, kind: "<tr>" + "".join(f"<{kind}>{inline(c, link)}</{kind}>" for c in (all_ + [""] * len(top))[:len(top)]) + "</tr>"
            out.append('<div class="wide" tabindex="0"><table>' + (f"<thead>{row(top, 'th')}</thead>" if any(top) else "") + "<tbody>" + "".join(row(r, "td") for r in rows) + "</tbody></table></div>")
        elif line.lstrip().startswith(">"):
            body = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                body.append(re.sub(r"^\s*> ?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>{markdown(chr(10).join(body), link, headings, used)}</blockquote>")
        elif item := ITEM.match(line):
            numbers, edge, items = item[2][0].isdigit(), len(item[1]), []
            first = int(re.match(r"\d+", item[2])[0]) if numbers else 1
            while i < len(lines):
                item = ITEM.match(lines[i])
                if not item or len(item[1]) != edge or item[2][0].isdigit() != numbers:
                    break
                deep, body, i = lines[i].index(item[3], len(item[1]) + len(item[2])) if item[3] else edge + 2, [item[3]], i + 1
                while i < len(lines):
                    indent = len(lines[i]) - len(lines[i].lstrip())
                    if lines[i].strip() and indent > edge:
                        body.append(lines[i][min(indent, deep):])
                    elif not lines[i].strip() and any(l.strip() for l in lines[i:]) and re.match(rf"\s{{{edge + 1}}}", next(l for l in lines[i:] if l.strip())):
                        body.append("")
                    elif lines[i].strip() and body[-1].strip() and not begins(lines[i]):
                        body.append(lines[i])
                    else:
                        break
                    i += 1
                inner = markdown("\n".join(body), link, headings, used)
                items.append("<li>" + (re.sub(r"^<p>(.*?)</p>", r"\1", inner, count=1, flags=re.S) if inner.count("<p>") == 1 else inner) + "</li>")
                # A blank line between two things of one list does not end it.
                k = i
                while k < len(lines) and not lines[k].strip():
                    k += 1
                if k < len(lines) and (n := ITEM.match(lines[k])) and len(n[1]) == edge and n[2][0].isdigit() == numbers:
                    i = k
            kind = "ol" if numbers else "ul"
            out.append(f"<{kind}{f' start={chr(34)}{first}{chr(34)}' if first != 1 else ''}>{''.join(items)}</{kind}>")
        elif re.match(r"\s*<(?!https?:)[a-zA-Z/!]", line) and not re.match(r"\s*<(b|i|em|strong|code|kbd)>", line):
            while i < len(lines) and lines[i].strip():
                out.append(lines[i])
                i += 1
        else:
            body = [line.strip()]
            i += 1
            while i < len(lines) and lines[i].strip() and not begins(lines[i]):
                body.append(lines[i].strip() if not lines[i - 1].endswith("  ") else "<br>" + lines[i].strip())
                i += 1
            out.append(f"<p>{inline(chr(10).join(body), link)}</p>")
    return "\n".join(out)


# ---------------------------------------------------------------- links

NAMES = {}


def names_in(path):
    """The names of all headings in a Markdown file."""
    if path not in NAMES:
        found = []
        markdown(path.read_text("utf-8"), headings=found)
        NAMES[path] = {name for _, name, _ in found}
    return NAMES[path]


def linker(source, page):
    """For links of the file `source`, as they stand on `page`, both relative. What is on the site is linked there, the rest of the repository on GitHub."""
    def link(to):
        if re.match(r"[a-z][a-z0-9+.-]*:", to, re.I):
            return to
        path, _, name = to.partition("#")
        path = posixpath.normpath(posixpath.join(posixpath.dirname(source), urllib.parse.unquote(path))) if path else source
        real = ROOT / path
        if path.startswith("..") or not real.exists():
            raise Broken(f"{source}: the link {to} leads nowhere")
        if name and path.endswith(".md") and name not in names_in(real):
            raise Broken(f"{source}: the link {to} names a heading that is not there")
        there = place_of(path)
        if there is None:
            return f"{GITHUB}/{'tree' if real.is_dir() else 'blob'}/main/{urllib.parse.quote(path)}" + (f"#{name}" if name else "")
        if there == page and name:
            return "#" + name
        return posixpath.relpath(there, posixpath.dirname(page) or ".") + (f"#{name}" if name else "")
    return link


def place_of(path):
    """Where a file of the repository is on the site, or None."""
    if found := re.fullmatch(r"docs/guide/([\w-]+)\.md", path):
        return f"guide/{'index' if found[1] == 'README' else found[1]}.html"
    if path == "docs/guide":
        return "guide/index.html"
    if (found := re.fullmatch(r"examples/([\w-]+)(/app\.blood)?", path)) and found[1] in LIVE:
        return f"examples/{found[1]}.html"
    return None


class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.ids, self.loads = [], set(), []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id":
                if value in self.ids:
                    self.links.append(("twice", value))
                self.ids.add(value)
            elif name in ("href", "src", "data-src") and value is not None:
                self.links.append((tag, value))
                if tag not in ("a", "meta"):
                    self.loads.append(value)


def check(out):
    """Every link inside the site leads somewhere, and nothing is loaded from outside. Returns the faults."""
    pages, faults = {}, []
    for path in sorted(out.rglob("*.html")):
        pages[path] = Links()
        pages[path].feed(path.read_text("utf-8"))
    for path, page in pages.items():
        here = path.relative_to(out).as_posix()
        for tag, to in page.links:
            if tag == "twice":
                faults.append(f"{here}: two things have the name {to}")
                continue
            if re.match(r"[a-z][a-z0-9+.-]*:|//", to, re.I):
                if to in page.loads and not to.startswith(("data:", HOME)):
                    faults.append(f"{here}: {to} would be loaded from another server")
                continue
            if to.startswith("/"):
                faults.append(f"{here}: {to} is not relative, and the site lives below a path")
                continue
            file, _, name = to.partition("#")
            file = urllib.parse.unquote(file.partition("?")[0])
            there = (path.parent / file).resolve() if file else path.resolve()
            if there.is_dir():
                there /= "index.html"
            if not there.is_file():
                faults.append(f"{here}: {to} leads nowhere")
            elif name and there.suffix == ".html" and there.parent.name != "live":
                target = next((p for q, p in pages.items() if q.resolve() == there), None)
                if target and urllib.parse.unquote(name) not in target.ids:
                    faults.append(f"{here}: {to} names a place that is not there")
    return faults


# ---------------------------------------------------------------- the pages

def frame(page, title, about, body, now="", more="", look=""):
    """A whole page around `body`. `now` is the entry of the menu above that is lit."""
    up = "../" * page.count("/")
    menu = "".join(f'<a href="{up}{to}"{" aria-current=" + chr(34) + "true" + chr(34) if name == now else ""}>{name}</a>' for name, to in
                   (("Guide", "guide/index.html"), ("Examples", "examples/index.html"), ("Questions", "questions.html"))) + f'<a href="{GITHUB}">GitHub</a>'
    whole = title if title == "Bone Native" else f"{title} - Bone Native"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'">
<title>{html.escape(whole, False)}</title><meta name="description" content="{html.escape(about)}">
<meta property="og:title" content="{html.escape(whole)}"><meta property="og:description" content="{html.escape(about)}"><meta property="og:image" content="{HOME}social.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}skull.png"><link rel="stylesheet" href="{up}site.css"><script src="{up}look.js"></script>{more}<script src="{up}site.js" defer></script></head>
<body{f' class="{look}"' if look else ''}>
<a class="skip" href="#main">To the text</a>
<header class="top"><a class="logo" href="{up}index.html"><img src="{up}skull.png" alt="" width="26" height="26"><span>Bone Native</span></a>
<nav aria-label="Site">{menu}</nav>
<button id="find" data-up="{up}" hidden>Search <kbd>/</kbd></button><button id="look" hidden>Dark</button></header>
{body}
<footer class="end"><p>Bone Native is open source under the <a href="{GITHUB}/blob/main/LICENSE">MIT License</a>. An independent project, not affiliated with the Blood team.</p>
<p><a href="{up}guide/index.html">Guide</a> <a href="{up}examples/index.html">Examples</a> <a href="{up}questions.html">Questions</a> <a href="{GITHUB}">GitHub</a> <a href="{GITHUB}/blob/main/CHANGELOG.md">Changes</a> <a href="{GITHUB}/blob/main/THIRD_PARTY_NOTICES.md">What comes from others</a></p></footer>
</body></html>
"""


def menu_of(text):
    """The groups of the guide, read from its first page: [(title, [(file, name)])]. A page that is missing there comes at the end."""
    groups = [("Begin", [])]
    for line in text.split("\n"):
        if found := re.fullmatch(r"\*\*(.+)\*\*", line.strip()):
            groups.append((found[1], []))
        elif found := re.match(r"\s*(?:[-*]|\d+\.)\s+\[(.+?)\]\(([\w-]+)\.md\)", line):
            groups[-1][1].append((found[2], found[1]))
    known = {file for _, pages in groups for file, _ in pages}
    rest = []
    for path in sorted((ROOT / "docs/guide").glob("*.md")):
        if path.stem not in known and path.stem != "README":
            rest.append((path.stem, re.search(r"^# (.+)$", path.read_text("utf-8"), re.M)[1]))
            print(f"docs/guide/README.md does not name {path.name}. It stands under More")
    return [g for g in groups + [("More", rest)] if g[1]]


def guide(out):
    """The pages of the guide. Returns what the search knows of them."""
    first = (ROOT / "docs/guide/README.md").read_text("utf-8")
    groups, found = menu_of(first), []
    order = [("README", "The guide")] + [page for _, pages in groups for page in pages]
    for at, (file, name) in enumerate(order):
        source, page = f"docs/guide/{file}.md", f"guide/{'index' if file == 'README' else file}.html"
        heads = []
        try:
            body = markdown((ROOT / source).read_text("utf-8"), linker(source, page), heads)
        except Broken as error:
            raise Broken(f"{error}" if str(error).startswith(source) else f"{source}: {error}")
        title = bare(heads[0][2]) if heads else name
        entry = lambda f, n: f'<li><a href="{"index" if f == "README" else f}.html"{" aria-current=" + chr(34) + "page" + chr(34) if f == file else ""}>{html.escape(n, False)}</a></li>'
        side = f"<ul>{entry(*order[0])}</ul>" + "".join(f"<h2>{html.escape(t, False)}</h2><ul>{''.join(entry(*p) for p in pages)}</ul>" for t, pages in groups)
        parts = [h for h in heads if h[0] == 2]
        toc = f'<nav class="parts" aria-label="On this page"><h2>On this page</h2><ul>{"".join(f"<li><a href={chr(34)}#{n}{chr(34)}>{re.sub(r"</?a[^>]*>", "", t)}</a></li>" for _, n, t in parts)}</ul></nav>' if len(parts) > 1 else ""
        step = "".join(f'<a class="{look}" href="{"index" if f == "README" else f}.html"><span>{word}</span>{html.escape(n, False)}</a>' for look, word, (f, n) in
                       ([("before", "Before", order[at - 1])] if at else []) + ([("after", "Next", order[at + 1])] if at + 1 < len(order) else []))
        text = re.sub(r"<pre.*?</pre>|<h1.*?</h1>", "", body, flags=re.S)
        about = re.sub(r"\s+", " ", bare((re.search(r"<p>(.*?)</p>", text, re.S) or ["", title])[1])).strip()
        put(out / page, frame(page, title, about if len(about) < 160 else about[:157].rsplit(" ", 1)[0] + "...", f"""<div class="book">
<details class="all"><summary>All pages of the guide</summary><nav aria-label="Guide">{side}</nav></details>
<nav class="side" aria-label="Guide">{side}</nav>
<main id="main" class="text">{body}
<p class="edit"><a href="{GITHUB}/blob/main/{source}">This page on GitHub</a></p><nav class="steps" aria-label="Pages beside this one">{step}</nav></main>
{toc}</div>""", "Guide"))
        found += pieces(page, title, body)
    return found


def pieces(page, title, body):
    """For the search: each part of a page, from one heading to the next, as [address, page, heading, text]."""
    out = []
    for part in re.split(r"(?=<h[1-4] id=)", body):
        head = re.match(r'<h(\d) id="([^"]*)">(.*?)</h\d>', part, re.S)
        if head:
            name = bare(re.sub(r'<a class="here".*?</a>', "", head[3])).strip()
            out.append([page if head[1] == "1" else f"{page}#{head[2]}", title, "" if head[1] == "1" else name, re.sub(r"\s+", " ", bare(part[head.end():].replace("><", "> <"))).strip()])
    return out


def phone(app, up, name, hint="", most=1):
    """One phone that a visitor can use, at `most` so large. site/phone.js fills it. The line `hint` stands below until the app asks for something."""
    return f"""<section class="phone" data-app="{app}" data-src="{up}live/one.html" data-most="{most}" aria-label="{html.escape(name)}, running in this page">
<div class="glass"><p class="wait">The app starts here. It needs JavaScript.</p></div>
<div class="keys" hidden><span class="pair"><button data-phone="iphone-17" aria-pressed="true">iPhone</button><button data-phone="pixel-10" aria-pressed="false">Android</button></span><button data-large aria-pressed="false">Large text</button><button data-fresh>Start over</button></div>
<p class="asks" aria-live="off">{html.escape(hint, False)}</p>
<p class="many"><a href="{up}live/index.html?{app}">See it on many phones at once</a></p></section>"""


def examples(out, version):
    more = '<script src="../live/phones.js" defer></script><script src="../phone.js" defer></script>'
    lines = []
    for app, name, what, how in EXAMPLES:
        source = (ROOT / "examples" / app / "app.blood").read_text("utf-8").strip()
        size = (MADE / f"{app}.wasm").stat().st_size
        tabs = "".join(f'<a href="{a}.html"{" aria-current=" + chr(34) + "page" + chr(34) if a == app else ""}>{n}</a>' for a, n, _, _ in EXAMPLES)
        put(out / f"examples/{app}.html", frame(f"examples/{app}.html", name, what, f"""<main id="main" class="show"><nav class="tabs" aria-label="Examples">{tabs}</nav>
<div class="say"><h1>{name}</h1><p class="lead">{html.escape(what, False)}</p><p><strong>Try:</strong> {html.escape(how, False)}</p></div>
{phone(app, "../", name)}
<div class="source"><h2>Its code</h2><p>All of <code>app.blood</code>, {len(source.splitlines())} lines. <a href="{GITHUB}/tree/main/examples/{app}">The folder on GitHub</a> has its test and its <code>Info.plist</code>.</p>{code(source, "blood")}</div></main>""", "Examples", more))
        lines.append(f'<li><a href="{app}.html"><b>{name}</b></a><span>{html.escape(what, False)}</span><small>{len(source.splitlines())} lines, {size / 1000:.0f} KB here</small></li>')
    put(out / "examples/index.html", frame("examples/index.html", "Examples", "Apps made with Bone Native that run in this page, with their source.", f"""<main id="main" class="text index"><h1>Examples</h1>
<p class="lead">Each of these runs in your browser, with its source beside it.</p><ul class="works">{"".join(lines)}</ul>
<h2>What runs here</h2>
<p>The code of the app, the search for changes and the layout are the same as on a phone, compiled to WebAssembly. Your browser takes the place of the phone's own system: it draws the letters, the switches and the fields. So sizes and places are close to a phone, and the controls look a little different.</p>
<p>Requests to the internet are off here, so an app that asks for something is told that there is none. Sound, taps that one feels, and notifications need a phone. The line below the phone says when the app asks for one of them.</p>
<p>On your own computer <code>bone dev --browser</code> shows your app in the same way, with the change after each save. See <a href="../guide/developing.html">Seeing changes, looking inside</a>. More examples are <a href="{GITHUB}/tree/main/examples">on GitHub</a>.</p></main>""", "Examples"))


def section(text, title, deep=2):
    """The part of README.md below a heading, up to the next one as high."""
    found = re.search(rf"^{'#' * deep} {re.escape(title)}\n(.*?)(?=^#{{1,{deep}}} |\Z)", text, re.M | re.S)
    if not found:
        raise Broken(f'README.md has no part "{title}" any more. tools/site.py takes the numbers of the front page from it')
    return found[1]


def table(text):
    """The first table of a text: the names above, and a dict of rows."""
    rows = [cells(l) for l in text.split("\n") if l.startswith("|")]
    if len(rows) < 3:
        raise Broken("README.md has no table of sizes any more. tools/site.py takes the numbers of the front page from it")
    return rows[0][1:], {r[0]: r[1:] for r in rows[2:]}


def bars(title, names, values):
    """Bars, in the order of the table. In SVG, because its widths need no style in the page."""
    numbers = [float(re.search(r"[\d.]+", v)[0]) for v in values]
    most, out = max(numbers), []
    for name, value, number in zip(names, values, numbers):
        out.append(f'<li{" class=" + chr(34) + "ours" + chr(34) if name == "Bone Native" else ""}><span>{html.escape(name, False)}</span><svg aria-hidden="true" height="22"><rect width="{max(number / most * 100, 0.8):.1f}%" height="22" rx="3"/></svg><b>{html.escape(value.strip("*"), False)}</b></li>')
    return f'<figure class="bars"><figcaption>{title}</figcaption><ul>{"".join(out)}</ul></figure>'


def front(out, version):
    text = (ROOT / "README.md").read_text("utf-8")
    link = linker("README.md", "index.html")
    speed = section(text, "Size and speed")
    apple, google = section(speed, "iPhone", 3), section(speed, "Android", 3)
    (names1, rows1), (names2, rows2) = table(apple), table(google)
    only = lambda t: "\n".join(l for l in t.split("\n") if l.startswith("|"))
    how = re.search(r"<summary><b>How this was measured</b></summary>\n(.*?)</details>", speed, re.S)
    # The three pieces of the counter: what it is, what changes it, how it looks.
    source = (ROOT / "examples/hello/app.blood").read_text("utf-8")
    cut = re.search(r"(@derive.*?)\n+(/// What a message changes\..*?)\n+(/// What the screen.*?)\n+/// This app is silent", source, re.S)
    if not cut or not how:
        raise Broken("examples/hello/app.blood or the measuring notes of README.md look different now. See front() in tools/site.py")
    fill = {"PHONE": phone("looks", "", "A page about reading", "This app runs in your browser. Press Next week."), "COUNTER": phone("hello", "", "The counter", "Press the button.", 0.66), "GITHUB": GITHUB, "VERSION": version, "STATE": code(cut[1], "blood"), "ON": code(cut[2], "blood"), "DRAW": code(cut[3], "blood"),
            "BARS": bars("App on the iPhone", names1, rows1["App on the iPhone"]) + bars("APK file on Android", names2, rows2["APK file"]),
            "TABLES": markdown(only(apple), link) + markdown(only(google), link), "WHEN": markdown(speed.split("### iPhone")[0], link), "HOW": markdown(how[1], link),
            "MORE": "".join(f'<li><a href="examples/{a}.html"><b>{n}</b></a><span>{html.escape(w, False)}</span></li>' for a, n, w, _ in EXAMPLES[1:])}
    put(out / "index.html", frame("index.html", "Bone Native", "iPhone and Android apps in the Blood language. Describe the screen once, and it keeps the phone's own views in step with it.",
                                  filled("home.html", fill), "", '<script src="live/phones.js" defer></script><script src="phone.js" defer></script>', "front"))
    put(out / "questions.html", frame("questions.html", "Questions", "Where to ask about Bone Native, and what to write so that somebody can help.", filled("questions.html", {"GITHUB": GITHUB}), "Questions"))
    put(out / "404.html", frame("404.html", "Not here", "This page does not exist.", '<main id="main" class="text"><h1>Not here</h1><p class="lead">This page does not exist, or has another name now.</p><p>Begin again at the <a href="index.html">front page</a> or in the <a href="guide/index.html">guide</a>.</p></main>'))
    # GitHub shows this page at any wrong address, where a relative one would lead nowhere.
    page = out / "404.html"
    put(page, re.sub(r'(href|src)="(?![a-z]+:|#)', rf'\1="{HOME}', page.read_text("utf-8")).replace("'self'", "'self' " + HOME.split("/bone-native")[0]))


def filled(name, words):
    text = (FROM / name).read_text("utf-8")
    text = re.sub(r"\{([A-Z]+)\}", lambda m: words[m[1]], text)
    return text


# ---------------------------------------------------------------- the phones

def small(wasm):
    """A module without the parts that only name things, which a browser does not need."""
    def number(at):
        out = shift = 0
        while True:
            out |= (wasm[at] & 127) << shift
            shift, at = shift + 7, at + 1
            if wasm[at - 1] < 128:
                return out, at
    out, at = [wasm[:8]], 8
    while at < len(wasm):
        size, body = number(at + 1)
        if wasm[at] != 0:
            out.append(wasm[at:body + size])
        at = body + size
    return b"".join(out)


def compile_all():
    """One module for each example. They are compiled one after the other in build/browser, for release and for size."""
    import browser, live
    live.TREE = browser.TREE

    class Build(browser.Build):
        def module(self):
            self.make(lambda: self.blood("build", "browser", "--release", "--opt", "s", "--target", "wasm32-unknown-unknown", "--emit", "cdylib", "-o", "build/site.wasm", env=self.tool))
            return small((browser.TREE / "build/site.wasm").read_bytes())

    for app, *_ in EXAMPLES:
        build = Build(ROOT / "examples" / app)
        build.framework()
        try:
            wasm = build.module()
        except live.Broken as error:
            raise Broken(f"examples/{app} does not build for the browser:\n{error}")
        put(MADE / f"{app}.wasm", wasm)
        print(f"examples/{app}: {len(wasm) / 1000:.0f} KB", flush=True)


# No request leaves the page, and no picture comes from elsewhere. The rules of the tool, without what only a server can say, and without other servers.
RULES = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self' data:; frame-src 'self'; base-uri 'none'; form-action 'none'"
# What site/phone.js answers to a phone, in the place of tools/live/wall.js. A new question there ends the build here, and not a visitor's app.
KNOWN = set(re.findall(r"^  (\w+)(?=[(:])", (FROM / "phone.js").read_text("utf-8").partition("window.wall = {")[2].partition("\n};")[0], re.M))


def phones(out):
    """The page with one phone and the one with many, as files."""
    import browser, fits
    there = out / "live"
    for name, (file, _) in browser.FILES.items():
        data = (browser.HERE / file).read_bytes()
        name = {"": "index.html", "one": "one.html"}.get(name, name)
        if name.endswith(".html"):
            text = data.decode()
            text = text.replace("<head>", f'<head><meta http-equiv="Content-Security-Policy" content="{RULES}">', 1).replace('href="one"', 'href="../examples/index.html"')
            data = re.sub(r"(<script )", r'<script src="static.js"></script>\1', text, count=1).encode()
        elif name.endswith(".js"):
            data = data.replace(b'"one#inside"', b'"one.html#inside"')
        put(there / name, data)
    page = (there / "wall.js").read_text("utf-8")
    if '"one.html#inside"' not in page:
        raise Broken('tools/live/wall.js opens its phones in another way now. See phones() in tools/site.py, which turns "one#inside" into the name of a file')
    asked = {name for file, _ in browser.FILES.values() if file.endswith(".js") for name in re.findall(r"\bWALL\??\.(\w+)", (browser.HERE / file).read_text("utf-8"))}
    if asked - KNOWN:
        raise Broken(f"the phone in tools/live asks the page around it for {', '.join(sorted(asked - KNOWN))}, and window.wall in site/phone.js has no answer")
    put(there / "names.js", browser.numbers())
    names, faces = {}, ""
    for app, name, *_ in EXAMPLES:
        folder = ROOT / "examples" / app
        names[app] = name
        faces += browser.faces(folder)
        put(there / f"{app}.wasm", (MADE / f"{app}.wasm").read_bytes())
        for path in sorted((folder / "assets").rglob("*")):
            to = there / "asset" / path.relative_to(folder / "assets")
            if path.is_file():
                if to.is_file() and to.read_bytes() != path.read_bytes():
                    raise Broken(f"two examples have a different file {path.name}, and on the site they share one folder")
                put(to, path.read_bytes())
    put(there / "fonts.css", faces)
    put(there / "static.js", f"const SITE = {json.dumps({'apps': names, 'systems': fits.systems()})};\n" + (FROM / "static.js").read_text("utf-8"))


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)


def build(out, again=False):
    if out.exists() and any(out.iterdir()):
        # Never somebody's own folder.
        if not (out / ".nojekyll").is_file():
            raise Broken(f"{out} has other things in it. Name an empty folder, or one that this program made")
        shutil.rmtree(out)
    if not again:
        compile_all()
    missing = [a for a in LIVE if not (MADE / f"{a}.wasm").is_file()]
    if missing:
        raise Broken(f"not compiled yet: {', '.join(sorted(missing))}. Run it without --again")
    # GitHub Pages would leave out files whose names begin with a line, and read the pages as templates.
    put(out / ".nojekyll", "")
    phones(out)
    found = guide(out)
    examples(out, doctor.VERSION)
    front(out, doctor.VERSION)
    for app, name, what, how in EXAMPLES:
        found.append([f"examples/{app}.html", "Examples", name, f"{what} {how}"])
    put(out / "search.js", "FOUND(" + json.dumps(found, ensure_ascii=False, separators=(",", ":")) + ");\n")
    for name in ("site.css", "site.js", "look.js", "phone.js", "name.webp", "skull.png", "anton.woff2", "openmono.woff2"):
        put(out / name, (FROM / name).read_bytes())
    put(out / "social.png", (ROOT / "docs/assets/social.png").read_bytes())
    faults = check(out)
    if faults:
        raise Broken("\n".join(faults))
    all_ = [p for p in out.rglob("*") if p.is_file()]
    print(f"{out}: {len(list(out.rglob('*.html')))} pages, {len(all_)} files, {sum(p.stat().st_size for p in all_) / 1e6:.1f} MB, every link inside it leads somewhere")


def main():
    asked = argparse.ArgumentParser(description="Builds the web site of Bone Native into a folder.")
    asked.add_argument("out", type=pathlib.Path)
    asked.add_argument("--again", action="store_true", help="takes the examples as they were compiled last time")
    said = asked.parse_args()
    try:
        build(said.out.resolve(), said.again)
    except Broken as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
