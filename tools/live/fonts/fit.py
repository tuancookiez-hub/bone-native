"""Makes inter.woff2 for the preview: Inter, with each letter as wide as the iPhone's own, so that lines break where they do there.

    pip install fonttools brotli
    python tools/live/fonts/fit.py InterVariable.ttf      (from https://github.com/rsms/inter/releases, version 4.1)

Only for whoever changes the font: nothing else in the tools needs these two packages. Apple does not allow its own font on other systems, and nothing of it is
here. widths.json holds widths that an app measured on the iPhone simulator with iOS 26.5 on 1 January 2027, in parts of the size of the letters."""
import json, pathlib, sys

from fontTools import subset
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont
from fontTools.varLib.iup import iup_delta

HERE = pathlib.Path(__file__).parent
data = json.loads((HERE / "widths.json").read_text("utf-8"))
font = TTFont(sys.argv[1])
o = subset.Options(layout_features=["ccmp", "locl", "tnum"], name_IDs=["*"], notdef_outline=True, glyph_names=True)
s = subset.Subsetter(o)
s.populate(unicodes=[int(k, 16) for k in data["widths"]["17-400"]] + [0x20, 0xA0])
s.subset(font)

EM = font["head"].unitsPerEm
# The six places at which the font is drawn: design for small or large letters, and weight.
SMALL, LARGE, THIN, BLACK, LARGE_THIN, LARGE_BLACK = range(6)
FROM = ["17-400", "28-400", "17-100", "17-900", "28-100", "28-900"]
glyf, gvar, hmtx, cmap = font["glyf"], font["gvar"].variations, font["hmtx"], font.getBestCmap()


def place(axes):
    big, w = "opsz" in axes, axes.get("wght")
    if not w:
        return LARGE
    return ((LARGE_THIN if big else THIN) if w[1] < 0 else (LARGE_BLACK if big else BLACK))


def parts(v):
    """From the values at the six places to the steps that the font stores."""
    return {LARGE: v[LARGE] - v[SMALL], THIN: v[THIN] - v[SMALL], BLACK: v[BLACK] - v[SMALL], LARGE_THIN: v[LARGE_THIN] - v[LARGE] - v[THIN] + v[SMALL],
            LARGE_BLACK: v[LARGE_BLACK] - v[LARGE] - v[BLACK] + v[SMALL]}


def whole(name):
    """How wide a letter is at the six places."""
    step = {place(t.axes): (t.coordinates[-3] or (0, 0))[0] - (t.coordinates[-4] or (0, 0))[0] for t in gvar.get(name, [])}
    a = hmtx[name][0]
    g = {k: step.get(k, 0) for k in range(1, 6)}
    return [a, a + g[LARGE], a + g[THIN], a + g[BLACK], a + g[LARGE] + g[THIN] + g[LARGE_THIN], a + g[LARGE] + g[BLACK] + g[LARGE_BLACK]]


names = {}
for u, name in cmap.items():
    key = f"{u if u != 0x20 else 0xA0:x}"
    if key in data["widths"]["17-400"]:
        names[name] = [round(data["widths"][k][key] * EM) for k in FROM]
# Digits of one width: as wide as Apple's, which are a little narrower than its zero.
for name in font.getGlyphOrder():
    if name.endswith(".tf") or name.endswith(".tnum"):
        names.setdefault(name, [w + round(-0.0013 * EM) for w in names["zero"]] if name.split(".")[0] in ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine") else whole(name))

old = {n: whole(n) for n in font.getGlyphOrder()}
# Half of the change goes to each side, so that a letter stays in the middle of its place.
shift = {n: [(new - was) / 2 for new, was in zip(names[n], old[n])] if n in names else [0] * 6 for n in font.getGlyphOrder()}
for name, wide in names.items():
    g, move = glyf[name], shift[name]
    points, control = glyf._getCoordinatesAndControls(name, hmtx.metrics)
    ends, flags = control.endPts, control.flags
    if g.isComposite():
        for c in g.components:
            c.x += round(move[SMALL] - shift[c.glyphName][SMALL])
            c.flags &= ~0x0200
    elif g.numberOfContours > 0:
        g.coordinates.translate((round(move[SMALL]), 0))
    steps, sizes = parts(move), parts(wide)
    seen = {}
    for t in gvar.get(name, []):
        k = place(t.axes)
        seen[k] = t
        d = t.coordinates
        if None in d:
            d = iup_delta(d, points, ends) if not g.isComposite() and g.numberOfContours > 0 else [p or (0, 0) for p in d]
        body = d[:-4]
        if g.isComposite():
            body = [(p[0] + steps[k] - parts(shift[c.glyphName])[k], p[1]) for p, c in zip(body, g.components)]
        else:
            body = [(p[0] + steps[k], p[1]) for p in body]
        t.coordinates = [(round(x), round(y)) for x, y in body] + [(0, 0), (sizes[k], 0), (0, 0), (0, 0)]
    if name in gvar and len(seen) < 5 or name not in gvar:
        from fontTools.ttLib.tables.TupleVariation import TupleVariation
        axes = {LARGE: {"opsz": (0, 1, 1)}, THIN: {"wght": (-1, -1, 0)}, BLACK: {"wght": (0, 1, 1)}, LARGE_THIN: {"opsz": (0, 1, 1), "wght": (-1, -1, 0)}, LARGE_BLACK: {"opsz": (0, 1, 1), "wght": (0, 1, 1)}}
        for k in range(1, 6):
            if k not in seen:
                n = len(points) - 4
                body = [(round(steps[k] - (parts(shift[g.components[i].glyphName])[k] if g.isComposite() else 0)), 0) for i in range(n)]
                gvar.setdefault(name, []).append(TupleVariation(axes[k], body + [(0, 0), (sizes[k], 0), (0, 0), (0, 0)]))
    g.recalcBounds(glyf)
    hmtx[name] = (wide[SMALL], getattr(g, "xMin", 0) or 0)

# The widths stand in gvar now, and a browser finds them there when this table is missing.
del font["HVAR"]
# Where 500, 600 and so on lie between the drawn weights. Apple's letters grow in another way than Inter's.
ways = data["ways"]
font["avar"].segments["wght"] = {-1.0: -1.0, -2 / 3: -ways["200"], -1 / 3: -ways["300"], 0.0: 0.0, 0.2: ways["500"], 0.4: ways["600"], 0.6: ways["700"], 0.8: ways["800"], 1.0: 1.0}
glyph = {chr(u): n for u, n in cmap.items()}
pairs = "\n".join(f"  pos {glyph[p[0]]} {glyph[p[1]]} {round(k * EM)};" for p, k in data["kern"].items() if p[0] in glyph and p[1] in glyph)
if "GPOS" in font:
    del font["GPOS"]
addOpenTypeFeaturesFromString(font, "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\nlanguagesystem cyrl dflt;\nlanguagesystem grek dflt;\nfeature kern {\n" + pairs + "\n} kern;", tables=["GPOS"])
for n in font["name"].names:
    if n.nameID in (1, 4, 16):
        n.string = "Bone iPhone"
font.flavor = "woff2"
font.save(HERE / "inter.woff2")
print((HERE / "inter.woff2").stat().st_size, "bytes,", len(names), "letters")
