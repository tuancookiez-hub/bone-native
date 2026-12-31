"use strict";
// The page of `bone dev --browser`, see tools/browser.py. It takes the place of the phone: the app itself, its drawing and its layout run in the
// module that is made from tools/live/browser.blood, and send changes in the words of bone/wire.blood. `N` has the numbers of the framework.

const at = id => document.getElementById(id);
const make = (kind, text, parent, look) => { const e = document.createElement(kind); if (text !== undefined) e.textContent = text; if (look) e.className = look; if (parent) parent.append(e); return e; };
const SVG = "http://www.w3.org/2000/svg";
const NONE = 0xFFFFFFFF;
const bits = new DataView(new ArrayBuffer(4));
const float = w => { bits.setUint32(0, w); return bits.getFloat32(0); };
const word = f => { bits.setFloat32(0, f); return bits.getUint32(0); };
const utf8 = new TextEncoder(), text8 = new TextDecoder();
const list = text => { try { const all = JSON.parse(text); return Array.isArray(all) ? all : []; } catch { return []; } };

// ---------------------------------------------------------------- phones

// On the page with many phones (wall.js) each of them is this page in a frame. Then that one says which phone it is, brings the code and hears the calls.
const WALL = location.hash === "#inside" && parent !== window ? parent.wall : null;
const set = { phone: "iphone-17", turned: false, dark: false, letters: 1, tongue: "", keys: true, zoom: 0, ...(WALL ? WALL.settings(window) : JSON.parse(sessionStorage.getItem("set") || "{}")) };
// `typing` is the field that has the keyboard.
let bare = false, typing = null;
if (WALL) document.body.classList.add("inside");

function phone() {
  const p = phoneOf(set.phone), wide = set.turned, flat = wide && !p.android && p.w < 700, ears = flat && p.cut;
  return { android: p.android, scale: p.scale, width: wide ? p.h : p.w, height: wide ? p.w : p.h, top: flat ? 0 : p.top, bottom: ears ? 20 : p.bottom, side: ears ? p.top : 0,
    round: p.round, cut: p.cut, wide, keyboard: typing && set.keys ? boardHigh(p, wide) : 0 };
}

// ---------------------------------------------------------------- the module

let app = null, turn = 0;

class Words {
  constructor() { this.all = []; }
  word(...w) { this.all.push(...w.map(x => x >>> 0)); return this; }
  num(...n) { this.all.push(...n.map(word)); return this; }
  str(text) {
    const b = utf8.encode(text), n = this.all.push(b.length);
    for (let i = 0; i < b.length; i++) this.all[n + (i >> 2)] = ((this.all[n + (i >> 2)] || 0) | b[i] << (i & 3) * 8) >>> 0;
    return this;
  }
  now() { const t = Date.now(); return this.word(t % 4294967296, Math.floor(t / 4294967296), -new Date().getTimezoneOffset()); }
}

class Module {
  constructor(it) {
    this.e = it.exports;
    this.e.__wasm_call_ctors?.();
    this.it = this.e.bone_browser_open();
  }
  call(what, words) {
    const n = words ? words.all.length * 4 : 0, p = this.e.blood_alloc(n || 4, 16) >>> 0;
    if (!p) throw new Error("no memory left");
    if (n) new Uint32Array(this.e.memory.buffer, p, n / 4).set(words.all);
    const many = this.e.bone_browser_call(this.it, what, p, n) >>> 0;
    this.e.blood_free(p, n || 4);
    if (!many) return new Uint32Array(0);
    const q = this.e.blood_alloc(many * 4, 16) >>> 0;
    if (!q) throw new Error("no memory left");
    this.e.bone_browser_take(this.it, q, many);
    // A copy, because the memory may move with the next call.
    const out = new Uint32Array(this.e.memory.buffer, q, many).slice();
    this.e.blood_free(q, many * 4);
    return out;
  }
  text(what, words) { return new Read(this.call(what, words)).str(); }
}

class Read {
  constructor(w) { this.w = w; this.at = 0; }
  get more() { return this.at < this.w.length; }
  word() { return this.w[this.at++] ?? 0; }
  num() { return float(this.word()); }
  str() {
    const n = this.word(), from = this.at;
    this.at += (n + 3) >> 2;
    return text8.decode(new Uint8Array(this.w.buffer, this.w.byteOffset + from * 4, n));
  }
  list() { return Array.from({ length: this.word() }, () => this.word()); }
}

// News wait here while the app is at work: a change of the page may make the browser say something in the middle.
let news = new Words(), busy = false, again = false;

function tell(write) {
  write(news);
  if (!busy) work();
}

function work() {
  if (busy || !app) return;
  busy = true;
  try {
    for (let n = 0; (news.all.length || again) && n < 200; n++) {
      if (again) { again = false; begin(); }
      const heard = news;
      news = new Words();
      const w = new Words().now();
      w.all = w.all.concat(heard.all);
      apply(app.call(N.BROWSER_STEP, w));
      place();
    }
  } catch (error) { stopped(error); } finally { busy = false; }
}

/** The phone says how it is, at the start and after each change of it. */
function begin() {
  const p = phone();
  const w = new Words().now().word(p.android ? 1 : 0).num(p.width, p.height, p.scale, set.letters, p.top, p.side, p.bottom, p.side, p.keyboard)
    .word(set.system || (p.android ? 36 : 26), (set.dark ? 1 : 0) | (matchMedia("(prefers-reduced-motion: reduce)").matches ? 2 : 0) | (/^(ar|he|fa|ur)/.test(set.tongue) ? 8 : 0)).str(set.tongue || "en");
  frame(p);
  apply(app.call(N.BROWSER_ENV, w));
  for (const v of views) if (v) dress(v);
  place();
}

function stopped(error) {
  app = null;
  tellWrong("The app stopped: " + error.message + "\n\nThis is a mistake in the app, or something that the preview cannot do. Save a change, or press Begin anew.");
}

function tellWrong(text) { at("wrong").textContent = text; at("wrong").hidden = !text; }

// ---------------------------------------------------------------- views

let views = [], fonts = [], timers = new Map(), slide = null, framing = 0, lastFrame = 0, canBack = false, ours = false, follows = [];

const FIELD = new Set([N.V_INPUT, N.V_INPUT_ANDROID]), SWITCH = new Set([N.V_SWITCH, N.V_SWITCH_ANDROID]), SPIN = new Set([N.V_SPINNER, N.V_SPINNER_ANDROID]);
const SCROLL = new Set([N.V_SCROLL, N.V_HSCROLL_ANDROID]), PULL = new Set([N.V_REFRESH, N.V_REFRESH_ANDROID]), WHEEL = new Set([N.V_WHEEL, N.V_LENGTH]);
const DRAWING = new Set([N.V_SVG, N.V_SVG_ANDROID]), SHAPE = { [N.V_SVG_GROUP]: "g", [N.V_SVG_PATH]: "path", [N.V_SVG_CIRCLE]: "circle", [N.V_SVG_RECT]: "rect", [N.V_SVG_LINE]: "line" };
const STAND = { [N.V_VIDEO]: "A film. It plays on a phone.", [N.V_MAP]: "A map. It needs a phone.", [N.V_WEB]: "A page of the web. It needs a phone.", [N.V_OWN]: "A view of an add-on. It needs a phone." };

function born(slot, kind) {
  const v = { slot, kind, p: new Map(), el: null, count: 0, first: true };
  const box = (tag, look) => { v.el = document.createElement(tag); v.el.className = "v " + (look || ""); };
  if (kind === N.V_RAW_TEXT) v.el = document.createTextNode("");
  else if (kind === N.V_SPAN) v.el = document.createElement("span");
  else if (SHAPE[kind]) v.el = document.createElementNS(SVG, SHAPE[kind]);
  else if (DRAWING.has(kind)) { v.el = document.createElementNS(SVG, "svg"); v.el.setAttribute("class", "v"); }
  else if (kind === N.V_TEXT) box("div", "text");
  else if (kind === N.V_IMAGE) {
    box("img");
    v.el.alt = ""; v.el.draggable = false;
    v.el.onload = () => { if (yes(v, N.K_TELLS)) loaded(v, 1); };
    v.el.onerror = () => { const other = v.p.get(N.K_FAILED); if (other && v.el.src !== asset(other[1])) v.el.src = asset(other[1]); if (yes(v, N.K_TELLS)) loaded(v, 0); };
  } else if (SCROLL.has(kind)) { box("div", "scroll"); v.el.addEventListener("scroll", () => { rolls(v); scrolled(v, N.E_SCROLL); follow(v); }); }
  else if (SWITCH.has(kind)) {
    box("button", "switch"); v.el.type = "button"; v.el.setAttribute("role", "switch");
    v.el.onclick = () => { const on = v.el.getAttribute("aria-checked") !== "true"; v.el.setAttribute("aria-checked", on); count(v, on ? 1 : 0); };
  } else if (kind === N.V_SLIDER) {
    box("input", "slider"); Object.assign(v.el, { type: "range", min: 0, max: 1, step: "any" });
    v.el.oninput = () => { v.el.style.setProperty("--part", v.el.value); count(v, +v.el.value); };
  } else if (WHEEL.has(kind)) {
    box("div", "own");
  } else if (kind === N.V_DATE) {
    box("div", "own date");
  } else if (SPIN.has(kind)) box("div", "spinner");
  else if (PULL.has(kind)) box("div", kind === N.V_REFRESH ? "pull" : "pull around");
  else if (STAND[kind]) { box("div", "stand"); v.el.textContent = STAND[kind]; }
  else box("div");
  v.el.bone = v;
  return v;
}

/** A field is made when its properties are known, because a long one is another thing. */
function field(v) {
  const many = yes(v, N.K_MULTILINE);
  v.el = document.createElement(many ? "textarea" : "input");
  v.el.className = "v field"; v.el.bone = v;
  v.el.value = str(v, N.K_TEXT);
  v.el.oninput = () => says(v, v.el.value);
  v.el.onfocus = () => { typing = v; again = true; did(v, N.E_FOCUS); };
  v.el.onblur = () => { typing = null; again = true; did(v, N.E_BLUR); };
  v.el.onselect = v.el.onkeyup = () => { if (yes(v, N.K_MARKS)) moved(v, N.E_MARKED, v.el.selectionStart, v.el.selectionEnd); };
  v.el.onkeydown = e => { if (e.key === "Enter" && !many && !e.isComposing) { did(v, N.E_SUBMIT_EDITING); } };
}

const has = (v, k) => v.p.has(k);
const yes = (v, k) => v.p.get(k)?.[0] === N.T_TRUE;
const no = (v, k) => v.p.get(k)?.[0] === N.T_FALSE;
const val = (v, k, other) => v.p.get(k)?.[1] ?? other;
const str = (v, k) => String(val(v, k, ""));
const css = c => c === undefined ? "" : `rgb(${c >>> 16 & 255} ${c >>> 8 & 255} ${c & 255} / ${(c >>> 24) / 255})`;
const asset = name => "asset/" + name.split("/").map(encodeURIComponent).join("/");
const side = (v, one, axis, all, other = 0) => val(v, one, val(v, axis, val(v, all, other)));

// ---- many phones that move together: only the one that the person uses passes on what happens there
const leads = () => WALL && WALL.leads(window);
/** In a phone of the check nothing leaves the page: no request, no saved value, nothing on the clipboard. */
const TRIAL = !!WALL?.trial(window);
const pass = (v, kind, more) => { if (!leads()) return; const name = v && app ? [...app.call(N.BROWSER_NAME, new Words().word(v.slot))] : []; if (!v || name.length) WALL.pass(window, { kind, name, ...more }); };

/** What the person did on another phone. */
function hear(m) {
  if (!app) return;
  if (m.kind === "back") return goBack();
  if (m.kind === "pick") return void at("over").querySelector(`.veil:last-child [data-row="${m.row}"]`)?.click();
  if (m.kind === "away") return void at("over").querySelector(".veil:last-child")?.click();
  const v = views[app.call(N.BROWSER_FIND, new Words().word(...m.name))[0] ?? NONE];
  if (!v) return;
  if (m.kind === "touch") {
    const r = v.el.getBoundingClientRect?.(), o = at("root").getBoundingClientRect(), k = zoom();
    if (!r) return;
    if (m.event === N.E_TOUCH_START) { cancelAnimationFrame(rolling); ours = false; hear.x = (r.left - o.left + m.part[0] * r.width) / k; hear.y = (r.top - o.top + m.part[1] * r.height) / k; }
    moved(v, m.event, m.down, 1, hear.x + m.way[0] * phone().width, hear.y + m.way[1] * phone().width);
  } else if (m.kind === "did") {
    if (m.event === N.E_FOCUS || m.event === N.E_BLUR) { typing = m.event === N.E_FOCUS ? v : null; again = true; }
    did(v, m.event);
  } else if (m.kind === "count") {
    if (SWITCH.has(v.kind)) v.el.setAttribute("aria-checked", m.x === 1); else if (v.kind === N.V_SLIDER) v.el.value = m.x;
    count(v, m.x);
  } else if (m.kind === "says") { if (FIELD.has(v.kind)) v.el.value = m.text; says(v, m.text); }
  else if (m.kind === "scroll") {
    const e = v.el, far = [e.scrollWidth - e.clientWidth, e.scrollHeight - e.clientHeight];
    e.scrollTo({ left: m.end[0] ? far[0] : m.at[0], top: m.end[1] ? far[1] : m.at[1], behavior: "instant" });
  }
}

const did = (v, event) => { pass(v, "did", { event }); tell(w => w.word(N.EV_NATIVE, event, v.slot, 0)); };
const loaded = (v, x) => tell(w => w.word(N.EV_NATIVE, N.E_CHANGE, v.slot, 2, 0, 1).num(x));
const moved = (v, event, ...n) => tell(w => { w.word(N.EV_NATIVE, event, v.slot, n.length); for (const x of n) w.word(1).num(x); });
const count = (v, x) => { pass(v, "count", { x }); tell(w => w.word(N.EV_NATIVE, N.E_CHANGE, v.slot, 2, 0, 1).num(x)); };
const says = (v, text) => { pass(v, "says", { text }); tell(w => w.word(N.EV_NATIVE, N.E_CHANGE, v.slot, 2, 1).num(++v.count).word(2).str(text)); };

function props(r, v) {
  for (let n = r.word(); n > 0; n--) {
    const head = r.word(), key = head & 0xFFFF, kind = head >>> 16;
    let x = true;
    if (kind === N.T_NULL) { v.p.delete(key); continue; }
    if (kind === N.T_NUM || kind === N.T_PCT) x = r.num();
    else if (kind === N.T_STR || kind === N.T_JSON || kind === N.T_ASSET) x = r.str();
    else if (kind === N.T_TRANSFORM) x = [r.num(), r.num(), r.num(), r.num()];
    else if (kind === N.T_SHADOW) x = [r.num(), r.num(), r.word()];
    else if (kind === N.T_GRADIENT) x = [r.word(), r.word(), r.num()];
    else if (kind === N.T_NAME_LIST) x = r.list();
    else if (kind === N.T_NAME || kind === N.T_COLOR || kind === N.T_COLORS || kind === N.T_BRUSH) x = r.word();
    v.p.set(key, [kind, x]);
  }
}

/** Puts the views inside into their order, and moves as few as possible: a view that is moved forgets where it was scrolled to. */
function adopt(v, kids) {
  const want = kids.map(s => views[s]?.el).filter(Boolean), keep = new Set(want);
  for (const e of [...v.el.childNodes]) if (e.bone && !keep.has(e)) e.remove();
  let next = null;
  for (const e of want.reverse()) {
    if (e.parentNode !== v.el || e.nextSibling !== next) { if (e.isConnected && v.el.moveBefore) v.el.moveBefore(e, next); else v.el.insertBefore(e, next); }
    next = e;
  }
}

function apply(w) {
  const r = new Read(w);
  while (r.more) {
    const head = r.word(), op = head & 255;
    if (op === N.OP_CREATE) {
      const slot = r.word(), v = born(slot, r.word());
      props(r, v);
      if (FIELD.has(v.kind)) field(v);
      views[slot] = v;
      dress(v);
      adopt(v, r.list());
    } else if (op === N.OP_PROPS || op === N.OP_BOTH || op === N.OP_CHILDREN) {
      const v = views[r.word()];
      if (op !== N.OP_CHILDREN) { props(r, v); dress(v); }
      if (op !== N.OP_PROPS) { const kids = r.list(); if (head & N.REORDER) adopt(v, kids); }
    } else if (op === N.OP_ROOT) {
      const e = views[r.word()].el;
      if (e.parentNode !== at("root")) at("root").replaceChildren(e);
    } else if (op === N.OP_DROP) {
      const slot = r.word();
      views[slot]?.el.remove(); views[slot] = undefined;
    } else if (op === N.OP_NAMES) { const from = r.word(); r.str().split("\n").forEach((name, i) => { fonts[from + i] = name; }); }
    else if (op === N.OP_LISTEN) { r.word(); r.str(); }
    else if (op === N.OP_COMMAND) { const slot = r.word(), name = r.word(), args = r.str(); later.push(() => command(views[slot], name, list(args))); }
    else if (op === N.OP_TIMER) {
      const token = r.word(), ms = r.num();
      timers.set(token, setTimeout(() => { timers.delete(token); tell(w => w.word(N.EV_TIMER, token)); }, Math.min(ms, 2147483647)));
    } else if (op === N.OP_CLEAR_TIMER) { const token = r.word(); clearTimeout(timers.get(token)); timers.delete(token); }
    else if (op === N.OP_FRAME) { if (!framing) framing = requestAnimationFrame(tick); }
    else if (op === N.OP_ANIMATE) { slide = { ms: r.num(), bouncy: (r.word() & N.A_BOUNCY) !== 0 }; }
    else if (op === N.OP_CALL) { const token = r.word(), module = r.str(), method = r.str(), args = r.str(); call(token, module, method, args); }
    else if (op === N.OP_CANCEL) drop(r.word());
    else if (op === N.OP_MEASURE) measured(views[r.word()]);
    else if (op === N.OP_BACK) { canBack = r.word() !== 0; at("back").disabled = !canBack; }
    else throw new Error("an order that this page does not know: " + op);
  }
}

// What needs the new places of the views first.
let later = [];

function tick(time) {
  framing = 0;
  const ms = lastFrame && time - lastFrame < 100 ? time - lastFrame : 16;
  lastFrame = time;
  tell(w => w.word(N.EV_FRAME).num(ms));
}

/** Asks the framework where everything is, and measures what it wants to know for that. */
function place() {
  for (let n = 0; n < 40; n++) {
    const w = app.call(N.BROWSER_LAYOUT);
    if (!w.length) break;
    const r = new Read(w), asks = r.word();
    if (asks) { sizes(r, asks); continue; }
    const redraw = r.word();
    while (r.more) {
      const v = views[r.word()], f = [r.num(), r.num(), r.num(), r.num()];
      if (!v || v.kind === N.V_RAW_TEXT || v.kind === N.V_SPAN || SHAPE[v.kind]) continue;
      if (v.f && f.every((x, i) => x === v.f[i])) { v.first = false; continue; }
      const s = v.el.style;
      s.transition = slide && !v.first ? ["left", "top", "width", "height"].map(k => `${k} ${slide.ms}ms ${slide.bouncy ? "cubic-bezier(.3,1.5,.6,1)" : "ease"}`).join() : "";
      [s.left, s.top, s.width, s.height] = f.map(x => x + "px");
      v.f = f; v.first = false;
      if (v.kind === N.V_DATE) { v.drawn = ""; datePicker(v); }
    }
    if (redraw) news.word(N.EV_REDRAW);
    break;
  }
  slide = null;
  follows = [];
  if (views.some(v => v && has(v, N.K_CONTENT_OFFSET))) {
    const r = new Read(app.call(N.BROWSER_FOLLOWS));
    while (r.more) follows.push([views[r.word()], views[r.word()]]);
    follow(null);
  }
  for (const run of later.splice(0)) run();
}

/** Up to the next whole dot of this phone. */
const up = x => Math.ceil(x * phone().scale - 0.01) / phone().scale;

function sizes(r, asks) {
  const all = new Map();
  for (let i = 0; i < asks; i++) { const slot = r.word(), room = r.num(); all.set(slot + " " + room, [views[slot], slot, room]); }
  // One room after the other for a view, but all views at once, so that the browser lays out only once for each round.
  const rounds = [];
  for (const one of all.values()) { let n = 0; while (rounds[n]?.has(one[1])) n++; (rounds[n] ||= new Map()).set(one[1], one); }
  const w = new Words();
  for (const round of rounds) {
    const jobs = [...round.values()];
    for (const job of jobs) {
      const v = job[0];
      if (v?.kind !== N.V_TEXT) continue;
      if (phone().android) { v.gap = gap(v); letters(v, v.el.style); }
      job[3] = v.el.style.cssText;
      v.el.style.cssText += `;padding:0;transition:none;transform:none;width:max-content;height:auto;max-width:${Math.max(0, Math.min(job[2], 100000))}px`;
    }
    for (const job of jobs) {
      const [v, , room] = job;
      job[4] = v ? natural(v, room) : [0, 0];
    }
    for (const [v, slot, room, before, [wide, high]] of jobs) {
      if (before !== undefined) v.el.style.cssText = before;
      w.word(slot).num(room, Math.min(up(wide), room), up(high));
    }
  }
  app.call(N.BROWSER_SIZES, w);
}

function natural(v, room) {
  const android = phone().android;
  if (v.kind === N.V_TEXT) {
    const s = getComputedStyle(v.el), wide = parseFloat(s.width) || 0, high = parseFloat(s.height) || 0;
    if (android || wide < room - 0.5 || !v.el.firstChild) return [wide, high];
    // An iPhone makes a text of several lines only as wide as the longest of them.
    const r = document.createRange(), k = zoom(); r.selectNodeContents(v.el);
    let from = Infinity, to = -Infinity;
    for (const b of r.getClientRects()) { from = Math.min(from, b.left); to = Math.max(to, b.right); }
    const beside = side(v, N.K_PADDING_LEFT, N.K_PADDING_HORIZONTAL, N.K_PADDING) + side(v, N.K_PADDING_RIGHT, N.K_PADDING_HORIZONTAL, N.K_PADDING);
    return [to > from ? Math.min(wide, (to - from) / k + beside) : wide, high];
  }
  if (SWITCH.has(v.kind)) return android ? [46.48, 27.05] : (set.system || 26) >= 26 ? [63, 28] : [51, 31];
  if (SPIN.has(v.kind)) return [20, 20];
  if (v.kind === N.V_SLIDER) return [Math.min(room, 160), android ? 17.9 : 34];
  if (WHEEL.has(v.kind)) return [Math.min(room, 320), android ? 180 : 216];
  if (FIELD.has(v.kind)) return [Math.min(room, 160), (Math.ceil(lineHigh(v)) + (android ? 0 : 1)) * (yes(v, N.K_MULTILINE) ? Math.max(1, v.el.value.split("\n").length) : 1)];
  return [Math.min(room, 100), 40];
}

function measured(v) {
  if (!v) return;
  const r = v.el.getBoundingClientRect(), o = at("root").getBoundingClientRect(), k = zoom();
  news.word(N.EV_RECT, v.slot).num((r.left - o.left) / k, (r.top - o.top) / k, r.width / k, r.height / k);
}

// ---------------------------------------------------------------- how a view looks

const WEIGHT = { [N.S_W300]: 300, [N.S_W400]: 400, [N.S_W500]: 500, [N.S_W600]: 600, [N.S_W700]: 700, [N.S_W800]: 800, [N.S_W900]: 900 };
const FONT = { [N.S_UI_MONOSPACE]: "ui-monospace, Consolas, monospace", [N.S_MONOSPACE]: "ui-monospace, Consolas, monospace", [N.S_UI_SERIF]: "ui-serif, Georgia, serif", [N.S_SERIF]: "ui-serif, Georgia, serif",
  [N.S_UI_ROUNDED]: "ui-rounded, 'SF Pro Rounded', system-ui", [N.S_SYSTEM_CONDENSED]: "'Arial Narrow', 'Roboto Condensed', sans-serif", [N.S_SANS_SERIF_CONDENSED]: "'Bone Android Narrow', 'Roboto Condensed', sans-serif" };
const SIDE = { [N.S_LEFT]: "left", [N.S_CENTER]: "center", [N.S_RIGHT]: "right" };
const FIT = { [N.S_COVER]: "cover", [N.S_CONTAIN]: "contain", [N.S_STRETCH]: "fill", [N.S_CENTER]: "none" };
const KEYBOARD = { [N.S_EMAIL_ADDRESS]: "email", [N.S_URL]: "url", [N.S_NUMBER_PAD]: "numeric", [N.S_DECIMAL_PAD]: "decimal", [N.S_PHONE_PAD]: "tel", [N.S_WEB_SEARCH]: "search" };
const ROLE = { [N.S_BUTTON]: "button", [N.S_LINK]: "link", [N.S_HEADER]: "heading", [N.S_IMAGE]: "img", [N.S_SWITCH]: "switch", [N.S_CHECKBOX]: "checkbox", [N.S_PROGRESS]: "progressbar", [N.S_TAB]: "tab", [N.S_SLIDER]: "slider", [N.S_SEARCH]: "search", [N.S_ALERT]: "alert" };

const lineHigh = v => {
  const size = val(v, N.K_FONT_SIZE, 14), d = phone().scale;
  // Android rounds what is above and below the line, each for itself.
  return val(v, N.K_LINE_HEIGHT, phone().android ? (Math.round(size * d * 0.927734) + Math.round(size * d * 0.244141)) / d : size * 1.19336);
};

function flow(text) {
  const n = list(text), stops = [];
  for (let i = 4; i + 1 < n.length; i += 2) stops.push(`${css(n[i])} ${n[i + 1] * 100}%`);
  return n[0] === 1 ? `radial-gradient(circle ${n[3]}px at ${n[1] * 100}% ${n[2] * 100}%, ${stops})` : `linear-gradient(${n[1]}deg, ${stops})`;
}

/** Apple's letters change with their size: up to 17 points one drawing, from 28 on another one, a blend between them, and at each size some room more or less
 *  between the letters. Size, the part of the way to the large drawing, and that room, as measured on iOS 26.5, see tools/live/fonts/fit.py. */
const ROOM = [[9,0,0.04441],[10,0,0.03757],[11,0,0.03171],[12,0,0.02585],[13,0,0.01999],[14,0,0.01511],[15,0,0.01023],[16,0,0.00632],[17,0,0.00046],[18,0,-0.00112],[19,0.04,-0.00202],[20,0.18,-0.00687],[21,0.34,-0.00699],[22,0.48,-0.00744],[23,0.64,-0.0056],[24,0.78,-0.0041],[26,0.88,-0.00216],[28,1,0.00013],[30,1,-0.00036],[32,1,-0.00085],[34,1,-0.00231],[36,1,-0.00329],[40,1,-0.00427],[44,1,-0.00524],[48,1,-0.00622],[56,1,-0.00817],[64,1,-0.01013],[72,1,-0.01208],[96,1,-0.01354]];
function apple(size) {
  const i = ROOM.findIndex(r => r[0] >= size), b = ROOM[i < 0 ? ROOM.length - 1 : i], a = ROOM[Math.max(0, i < 0 ? ROOM.length - 1 : i - 1)], k = b[0] === a[0] ? 0 : (size - a[0]) / (b[0] - a[0]);
  return [a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
}

/** Android draws its letters in whole dots: the size is cut to one, and each letter is as wide as so many. Small text comes out a little narrower for that.
 *  Seen on Android 15: eleven texts, all but one right to a dot or two. Returns what to add behind each letter. */
const dots = new Map(), pen = document.createElement("canvas").getContext("2d");
function gap(v) {
  const d = phone().scale, size = Math.trunc(val(v, N.K_FONT_SIZE, 14) * d), weight = WEIGHT[val(v, N.K_FONT_WEIGHT)] || 400, font = `${weight} ${size}px "Bone Android"`, text = [...v.el.textContent];
  let wide = dots.get(font);
  if (!wide) dots.set(font, wide = new Map());
  let off = 0;
  for (const c of text) {
    if (!wide.has(c)) { pen.font = font; const w = pen.measureText(c).width; wide.set(c, Math.round(w) - w); }
    off += wide.get(c);
  }
  return text.length ? off / text.length / d : 0;
}

function letters(v, s) {
  // The framework has made them as large as the person wants already, as on the phones.
  const size = v.p.get(N.K_FONT_SIZE);
  if (size || v.kind !== N.V_SPAN) s.fontSize = val(v, N.K_FONT_SIZE, 14) + "px";
  if (has(v, N.K_LINE_HEIGHT)) s.lineHeight = val(v, N.K_LINE_HEIGHT) + "px";
  else if (v.kind !== N.V_SPAN && !(val(v, N.K_FONT_FAMILY) >= N.NAME_COUNT)) s.lineHeight = lineHigh(v) + "px";
  if (has(v, N.K_FONT_WEIGHT)) s.fontWeight = WEIGHT[val(v, N.K_FONT_WEIGHT)] || "";
  const face = val(v, N.K_FONT_FAMILY);
  if (face !== undefined) s.fontFamily = face >= N.NAME_COUNT ? JSON.stringify(fonts[face] || "") + ", system-ui" : FONT[face] || "";
  // The room between the letters belongs to the phone's own font only.
  const high = val(v, N.K_FONT_SIZE, 14), own = !phone().android && (face === undefined || !(face in FONT) && face < N.NAME_COUNT);
  if (own && (size || v.kind !== N.V_SPAN)) { const [way, room] = apple(high); s.fontVariationSettings = `"opsz" ${14 + 18 * way}`; s.letterSpacing = val(v, N.K_LETTER_SPACING, 0) + room * high + "px"; }
  else if (phone().android && v.kind === N.V_TEXT && (face === undefined || !(face in FONT) && face < N.NAME_COUNT)) {
    const d = phone().scale; s.fontSize = Math.trunc(high * d) / d + "px"; s.letterSpacing = val(v, N.K_LETTER_SPACING, 0) + (v.gap || 0) + "px";
  } else if (has(v, N.K_LETTER_SPACING)) s.letterSpacing = val(v, N.K_LETTER_SPACING) + "px";
  if ((face === N.S_UI_MONOSPACE || face === N.S_MONOSPACE) && v.kind !== N.V_SPAN) { pen.font = `${high}px ${FONT[face]}`; s.letterSpacing = val(v, N.K_LETTER_SPACING, 0) + high * (phone().android ? 0.583 : 0.618) - pen.measureText("0").width + "px"; }
  // The same for letters with feet: Apple's New York and Android's Noto Serif are not here, so another one is spaced like them.
  if ((face === N.S_UI_SERIF || face === N.S_SERIF) && v.kind !== N.V_SPAN) { const some = "A serif for a change"; pen.font = `${high}px ${FONT[face]}`; s.letterSpacing = val(v, N.K_LETTER_SPACING, 0) + high * (phone().android ? 0.4572 : 0.4451) - pen.measureText(some).width / some.length + "px"; }
  if (has(v, N.K_FONT_STYLE)) s.fontStyle = "italic";
  if (has(v, N.K_FONT_VARIANT)) s.fontVariantNumeric = "tabular-nums";
  const line = val(v, N.K_TEXT_DECORATION_LINE);
  if (line !== undefined) s.textDecoration = line === N.S_UNDERLINE ? "underline" : "line-through";
  if (has(v, N.K_COLOR)) s.color = css(val(v, N.K_COLOR));
  if (has(v, N.K_COLOR_TO)) { s.backgroundImage = `linear-gradient(${val(v, N.K_COLOR_ANGLE, 0)}deg, ${css(val(v, N.K_COLOR))}, ${css(val(v, N.K_COLOR_TO))})`; s.backgroundClip = "text"; s.webkitTextFillColor = "transparent"; }
  if (val(v, N.K_OUTLINE, 0) > 0) { s.webkitTextStroke = `${val(v, N.K_OUTLINE)}px ${css(val(v, N.K_OUTLINE_COLOR))}`; s.paintOrder = "stroke fill"; }
  if (val(v, N.K_GLOW, 0) > 0) s.textShadow = `0 0 ${val(v, N.K_GLOW)}px ${css(val(v, N.K_GLOW_COLOR))}`;
}

function shape(v) {
  const e = v.el, put = (name, x) => x === undefined ? e.removeAttribute(name) : e.setAttribute(name, x);
  const brush = k => { const p = v.p.get(k); return !p ? undefined : p[0] === N.T_BRUSH_NONE ? "none" : p[0] === N.T_BRUSH_CURRENT ? "currentColor" : css(p[1]); };
  put("fill", brush(N.K_FILL)); put("stroke", brush(N.K_STROKE));
  for (const [name, k] of [["fill-opacity", N.K_FILL_OPACITY], ["stroke-opacity", N.K_STROKE_OPACITY], ["stroke-width", N.K_STROKE_WIDTH], ["stroke-miterlimit", N.K_STROKE_MITERLIMIT], ["opacity", N.K_OPACITY], ["d", N.K_D],
    ["cx", N.K_CX], ["cy", N.K_CY], ["r", N.K_R], ["x", N.K_X], ["y", N.K_Y], ["width", N.K_WIDTH], ["height", N.K_HEIGHT], ["rx", N.K_RX], ["ry", N.K_RY], ["x1", N.K_X1], ["y1", N.K_Y1], ["x2", N.K_X2], ["y2", N.K_Y2]]) put(name, val(v, k));
  put("fill-rule", [undefined, "evenodd", "nonzero"][1 + val(v, N.K_FILL_RULE, -1)]);
  put("stroke-linecap", ["butt", "round", "square"][val(v, N.K_STROKE_LINECAP, -1)]);
  put("stroke-linejoin", ["miter", "round", "bevel"][val(v, N.K_STROKE_LINEJOIN, -1)]);
}

function transform([x, y, scale, turn], more = "") { return `translate(${x}px, ${y}px) rotate(${turn}deg) scale(${scale})` + more; }

function dress(v) {
  const e = v.el;
  if (v.kind === N.V_RAW_TEXT) { const text = str(v, N.K_TEXT); if (e.data !== text) e.data = text; return; }
  if (SHAPE[v.kind]) return shape(v);
  if (v.kind === N.V_SPAN) { e.style.cssText = ""; letters(v, e.style); if (has(v, N.K_BACKGROUND_COLOR)) e.style.backgroundColor = css(val(v, N.K_BACKGROUND_COLOR)); return; }
  const s = e.style, f = v.f;
  s.cssText = f ? `left:${f[0]}px;top:${f[1]}px;width:${f[2]}px;height:${f[3]}px` : "";

  // The box.
  if (has(v, N.K_BACKGROUND_COLOR)) s.backgroundColor = css(val(v, N.K_BACKGROUND_COLOR));
  if (has(v, N.K_EXPERIMENTAL_BACKGROUND_IMAGE)) { const [from, to, angle] = val(v, N.K_EXPERIMENTAL_BACKGROUND_IMAGE); s.backgroundColor = ""; s.backgroundImage = `linear-gradient(${angle}deg, ${css(from)}, ${css(to)})`; }
  if (has(v, N.K_PAINT)) s.backgroundImage = flow(str(v, N.K_PAINT));
  if (has(v, N.K_MASK)) s.maskImage = flow(str(v, N.K_MASK));
  const round = val(v, N.K_BORDER_RADIUS, 0);
  const corners = [N.K_BORDER_RADIUS, N.K_BORDER_TOP_LEFT_RADIUS, N.K_BORDER_TOP_RIGHT_RADIUS, N.K_BORDER_BOTTOM_RIGHT_RADIUS, N.K_BORDER_BOTTOM_LEFT_RADIUS].some(k => has(v, k));
  if (corners) s.borderRadius = [N.K_BORDER_TOP_LEFT_RADIUS, N.K_BORDER_TOP_RIGHT_RADIUS, N.K_BORDER_BOTTOM_RIGHT_RADIUS, N.K_BORDER_BOTTOM_LEFT_RADIUS].map(k => val(v, k, round) + "px").join(" ");
  const edge = val(v, N.K_BORDER_WIDTH, 0), color = css(val(v, N.K_BORDER_COLOR)), shadows = [];
  const [bt, br, bb, bl] = [N.K_BORDER_TOP_WIDTH, N.K_BORDER_RIGHT_WIDTH, N.K_BORDER_BOTTOM_WIDTH, N.K_BORDER_LEFT_WIDTH].map(k => val(v, k, edge));
  if ([bt, br, bb, bl].every(x => x === edge)) {
    // Neither takes room from what is inside, as on the phones, where the layout has counted it already.
    if (edge > 0 && color) { s.outline = `${edge}px ${["solid", "dashed", "dotted"][val(v, N.K_DASH, 0)]} ${color}`; s.outlineOffset = -edge + "px"; }
  } else shadows.push(`inset 0 ${bt}px ${color}`, `inset ${-br}px 0 ${color}`, `inset 0 ${-bb}px ${color}`, `inset ${bl}px 0 ${color}`);
  if (has(v, N.K_BOX_SHADOW)) { const [y, blur, c] = val(v, N.K_BOX_SHADOW); shadows.push(`0 ${y}px ${blur}px ${css(c)}`); }
  if (has(v, N.K_SHADOWS)) { const n = list(str(v, N.K_SHADOWS)); for (let i = 0; i + 5 < n.length; i += 6) shadows.push(`${n[i + 5] === 1 ? "inset " : ""}${n[i]}px ${n[i + 1]}px ${n[i + 2]}px ${n[i + 3]}px ${css(n[i + 4])}`); }
  if (shadows.length) s.boxShadow = shadows.join();
  if (has(v, N.K_OPACITY)) s.opacity = val(v, N.K_OPACITY);
  if (has(v, N.K_Z_INDEX)) s.zIndex = val(v, N.K_Z_INDEX);
  if (has(v, N.K_MIX)) s.mixBlendMode = ["", "multiply", "screen", "overlay", "darken", "lighten"][val(v, N.K_MIX)];
  if (has(v, N.K_GLASS)) s.backdropFilter = "blur(20px) saturate(1.6)";
  const move = val(v, N.K_TRANSFORM), depth = has(v, N.K_TURN) ? list(str(v, N.K_TURN)) : null;
  if (depth) { s.transformOrigin = `${depth[5] * 100}% ${depth[6] * 100}%`; s.transform = `perspective(${depth[2]}px) ` + transform(move || [0, 0, 1, 0], ` rotateX(${depth[0]}deg) rotateY(${depth[1]}deg) skew(${depth[3]}deg, ${depth[4]}deg)`); }
  else if (move) s.transform = transform(move);
  if (val(v, N.K_DISPLAY) === N.S_NONE) s.display = "none";
  if (yes(v, N.K_HIDDEN)) s.visibility = "hidden";
  if ([N.S_HIDDEN, N.S_SCROLL].includes(val(v, N.K_OVERFLOW)) && !SCROLL.has(v.kind)) s.overflow = "hidden";
  const touch = val(v, N.K_POINTER_EVENTS), slop = val(v, N.K_HIT_SLOP, 0);
  e.classList.toggle("dead", touch === N.S_NONE); e.classList.toggle("through", touch === N.S_BOX_NONE); e.classList.toggle("only", touch === N.S_BOX_ONLY);
  e.classList.toggle("slop", slop > 0); if (slop > 0) s.setProperty("--slop", -slop + "px");

  // For a screen reader and for tools that look for names.
  const label = val(v, N.K_ACCESSIBILITY_LABEL), role = ROLE[val(v, N.K_ACCESSIBILITY_ROLE)];
  if (label === undefined) e.removeAttribute("aria-label"); else e.setAttribute("aria-label", label);
  if (role && !SWITCH.has(v.kind)) e.setAttribute("role", role);
  if (has(v, N.K_CHECKED)) e.setAttribute("aria-checked", yes(v, N.K_CHECKED));
  if (has(v, N.K_SELECTED)) e.setAttribute("aria-selected", yes(v, N.K_SELECTED));

  // What is special about this kind.
  const on = css(val(v, N.K_ON_TINT_COLOR, val(v, N.K_TRACK_COLOR_FOR_TRUE, val(v, N.K_TINT_COLOR, val(v, N.K_COLORS)))));
  if (on) s.setProperty("--on", on);
  if (v.kind === N.V_TEXT || FIELD.has(v.kind)) {
    letters(v, s);
    s.textAlign = SIDE[val(v, N.K_TEXT_ALIGN)] || "";
    s.padding = [side(v, N.K_PADDING_TOP, N.K_PADDING_VERTICAL, N.K_PADDING) + bt, side(v, N.K_PADDING_RIGHT, N.K_PADDING_HORIZONTAL, N.K_PADDING) + br,
      side(v, N.K_PADDING_BOTTOM, N.K_PADDING_VERTICAL, N.K_PADDING) + bb, side(v, N.K_PADDING_LEFT, N.K_PADDING_HORIZONTAL, N.K_PADDING) + bl].map(x => x + "px").join(" ");
  }
  if (v.kind === N.V_TEXT) {
    const most = val(v, N.K_NUMBER_OF_LINES, 0);
    e.classList.toggle("few", most > 0); if (most > 0) s.webkitLineClamp = most;
    e.classList.toggle("marks", yes(v, N.K_SELECTABLE));
  } else if (FIELD.has(v.kind)) {
    e.placeholder = str(v, N.K_PLACEHOLDER); s.setProperty("--hint", css(val(v, N.K_PLACEHOLDER_TEXT_COLOR)) || "#8888");
    e.readOnly = no(v, N.K_EDITABLE); if (e.tagName === "INPUT") e.type = yes(v, N.K_SECURE_TEXT_ENTRY) ? "password" : "text";
    e.inputMode = KEYBOARD[val(v, N.K_KEYBOARD_TYPE)] || "text"; e.spellcheck = false; e.autocomplete = "off";
    if (val(v, N.K_MAX_LENGTH, 0) > 0) e.maxLength = val(v, N.K_MAX_LENGTH);
    if (has(v, N.K_SELECTION_COLOR)) s.caretColor = css(val(v, N.K_SELECTION_COLOR));
    if (v.first && yes(v, N.K_AUTO_FOCUS)) later.push(() => v.el.focus());
  } else if (v.kind === N.V_IMAGE) picture(v, s);
  else if (SCROLL.has(v.kind)) {
    const across = v.kind === N.V_HSCROLL_ANDROID || yes(v, N.K_HORIZONTAL);
    e.classList.toggle("across", across); e.classList.toggle("down", !across);
    if (no(v, N.K_SCROLL_ENABLED)) s.overflow = "hidden";
  } else if (SWITCH.has(v.kind)) { e.setAttribute("aria-checked", yes(v, N.K_VALUE) || yes(v, N.K_ON)); e.disabled = no(v, N.K_ENABLED); }
  else if (v.kind === N.V_SLIDER) { if (Math.abs(e.value - val(v, N.K_VALUE, 0)) > 0.0005) e.value = val(v, N.K_VALUE, 0); s.setProperty("--part", e.value); e.disabled = no(v, N.K_ENABLED); }
  else if (WHEEL.has(v.kind)) {
    const m = Math.round(val(v, N.K_VALUE, 0)), key = [m, spoken(), phone().android].join();
    e.classList.toggle("off", no(v, N.K_ENABLED));
    if (v.drawn !== key) { v.drawn = key; e.replaceChildren(); timeWheels(e, m, v.kind === N.V_LENGTH, x => { v.drawn = [x, spoken(), phone().android].join(); count(v, x); }); }
  } else if (v.kind === N.V_DATE) {
    if (on) s.setProperty("--tint", on);
    datePicker(v);
  } else if (SPIN.has(v.kind)) s.color = css(val(v, N.K_COLOR)) || "#888";
  else if (PULL.has(v.kind)) e.classList.toggle("busy", yes(v, N.K_REFRESHING));
  else if (DRAWING.has(v.kind)) {
    e.setAttribute("viewBox", [N.K_MIN_X, N.K_MIN_Y, N.K_VB_WIDTH, N.K_VB_HEIGHT].map(k => val(v, k, 0)).join(" "));
    e.setAttribute("preserveAspectRatio", val(v, N.K_MEET_OR_SLICE) === 2 ? "none" : `${str(v, N.K_ALIGN) || "xMidYMid"} ${val(v, N.K_MEET_OR_SLICE) === 1 ? "slice" : "meet"}`);
    if (has(v, N.K_COLOR)) s.color = css(val(v, N.K_COLOR));
  }
}

function picture(v, s) {
  const p = v.p.get(N.K_SOURCE), url = !p ? "" : p[0] === N.T_ASSET ? asset(p[1]) : list(p[1])[0]?.uri || "";
  // "file:" is a picture that the person picked. There is none here.
  const real = /^(https?:|data:image\/|asset\/)/.test(url) ? url : "";
  if (v.url !== real) { v.url = real; if (real) v.el.src = real; else v.el.removeAttribute("src"); }
  s.objectFit = FIT[val(v, N.K_RESIZE_MODE)] || "cover";
  const change = has(v, N.K_FILTER) ? list(str(v, N.K_FILTER)) : [1, 1, 1];
  s.filter = [has(v, N.K_BLUR) && `blur(${val(v, N.K_BLUR)}px)`, has(v, N.K_FILTER) && `saturate(${change[0]}) contrast(${change[1]})`].filter(Boolean).join(" ");
  if (has(v, N.K_TINT_COLOR) && real) {
    // The color, seen through the shape of the picture.
    s.maskImage = `url(${JSON.stringify(real)})`; s.maskSize = s.objectFit === "fill" ? "100% 100%" : s.objectFit; s.maskRepeat = "no-repeat"; s.maskPosition = "center";
    s.backgroundColor = css(val(v, N.K_TINT_COLOR)); s.objectPosition = "-10000px 0";
  }
}

/** Views that follow a page move with it at once, without asking the app. */
function follow(page) {
  for (const [v, over] of follows) {
    if (!v || !over || page && page !== over) continue;
    const n = list(str(v, N.K_CONTENT_OFFSET)), across = over.kind === N.V_HSCROLL_ANDROID || yes(over, N.K_HORIZONTAL), y = across ? over.el.scrollLeft : over.el.scrollTop;
    const move = [...val(v, N.K_TRANSFORM, [0, 0, 1, 0])];
    for (let i = 2; i + 5 <= n.length; i += 5) {
      const [from, to, start, end] = n.slice(i + 1, i + 5).map(float), part = to > from ? Math.min(1, Math.max(0, (y - from) / (to - from))) : y < from ? 0 : 1, x = start + (end - start) * part;
      if (n[i] === 0) v.el.style.opacity = x; else move[[0, 0, 1, 2, 3][n[i]]] = x;
    }
    v.el.style.transform = transform(move);
  }
}

function command(v, name, n) {
  if (!v) return;
  if (name === N.C_SCROLL_TO && n.length >= 3) v.el[n[3] === true || n[3] === 1 ? "scrollBy" : "scrollTo"]({ left: n[0], top: n[1], behavior: n[2] === true || n[2] === 1 ? "smooth" : "instant" });
  else if (name === N.C_FOCUS) v.el.focus();
  else if (name === N.C_BLUR) v.el.blur();
  else if (name === N.C_SET_TEXT_AND_SELECTION) { const texts = n.filter(x => typeof x === "string"); if (texts.length === 1 && v.el.value !== texts[0]) v.el.value = texts[0]; }
  else if (name === N.C_SET_VALUE) v.el.setAttribute("aria-checked", n[0] === true || n[0] === 1);
  else if (name === N.C_MARK && n.length === 2) v.el.setSelectionRange?.(n[0], Math.min(n[1], v.el.value.length));
}

// ---------------------------------------------------------------- fingers

let hand = null;
const zoom = () => at("root").getBoundingClientRect().width / phone().width || 1;
const own = e => e.closest?.(".field, .switch, .slider, .own, input");
function spot(e) { const r = at("root").getBoundingClientRect(), k = zoom(); return [(e.clientX - r.left) / k, (e.clientY - r.top) / k]; }
function nearest(e) { while (e && e !== at("root")) { if (e.bone && e.bone.kind !== N.V_RAW_TEXT) return e.bone; e = e.parentNode; } return null; }
const numbers = v => [v.el.scrollLeft, v.el.scrollTop, v.el.clientWidth, v.el.clientHeight, v.el.scrollHeight, v.el.scrollWidth];
const scrolled = (v, event) => { if (views[v.slot] === v) moved(v, event, ...numbers(v)); };
const rolls = v => { if (!leads()) return; const e = v.el; pass(v, "scroll", { at: [e.scrollLeft, e.scrollTop], end: [e.scrollLeft > 0 && e.scrollLeft + e.clientWidth >= e.scrollWidth - 1, e.scrollTop > 0 && e.scrollTop + e.clientHeight >= e.scrollHeight - 1] }); };
/** A touch, for the app on this phone and for the others: where it began within its view, and how far it has come since, in widths of the screen. */
function touch(h, event, down, x, y) {
  if (event === N.E_TOUCH_START) { const r = h.v.el.getBoundingClientRect(), o = at("root").getBoundingClientRect(), k = zoom(); h.part = [(x * k + o.left - r.left) / (r.width || 1), (y * k + o.top - r.top) / (r.height || 1)]; }
  pass(h.v, "touch", { event, down, part: h.part, way: [(x - h.x) / phone().width, (y - h.y) / phone().width] });
  moved(h.v, event, down, 1, x, y);
}
const refresher = v => [...v.el.children].find(e => e.bone?.kind === N.V_REFRESH)?.bone || (v.el.parentNode?.bone?.kind === N.V_REFRESH_ANDROID ? v.el.parentNode.bone : null);

at("root").addEventListener("pointerdown", e => {
  if (hand || e.button) return;
  const v = nearest(e.target);
  if (!v || own(e.target)) return;
  // The keyboard stays when something else is touched, as on a phone.
  e.preventDefault();
  cancelAnimationFrame(rolling);
  const [x, y] = spot(e);
  hand = { id: e.pointerId, v, x, y, lx: x, ly: y, page: null, speed: 0, at: e.timeStamp, edge: !phone().android && x < 22 };
  try { at("root").setPointerCapture(e.pointerId); } catch { /* It is gone already. */ }
  ours = false;
  touch(hand, N.E_TOUCH_START, 1, x, y);
});

at("root").addEventListener("pointermove", e => {
  if (!hand || hand.id !== e.pointerId) return;
  const [x, y] = spot(e), h = hand;
  if (!h.page) {
    if (views[h.v.slot] === h.v) touch(h, N.E_TOUCH_MOVE, 1, x, y);
    const dx = x - h.x, dy = y - h.y;
    if (!ours && !h.still && Math.hypot(dx, dy) > 10) {
      if (h.edge && canBack && dx > Math.abs(dy)) { h.still = true; h.back = true; cancelTouch(); }
      else {
        const across = Math.abs(dx) > Math.abs(dy);
        for (let p = h.v.el; p && p !== at("root"); p = p.parentNode) {
          if (!p.classList?.contains("scroll") || p.classList.contains("across") !== across || p.style.overflow === "hidden") continue;
          if (!(across ? p.scrollWidth > p.clientWidth : p.scrollHeight > p.clientHeight || refresher(p.bone))) continue;
          h.page = p.bone; h.across = across; h.pull = 0;
          cancelTouch();
          scrolled(h.page, N.E_SCROLL_BEGIN_DRAG);
          if (has(h.page, N.K_KEYBOARD_DISMISS_MODE)) document.activeElement?.blur();
          break;
        }
        if (!h.page) h.still = Math.hypot(dx, dy) > 60;
      }
    }
  } else {
    const d = h.across ? h.lx - x : h.ly - y, p = h.page.el;
    if (!h.across && p.scrollTop <= 0 && (d < 0 || h.pull > 0)) h.pull = Math.max(0, h.pull - d);
    else p[h.across ? "scrollLeft" : "scrollTop"] += d;
    const ms = Math.max(1, e.timeStamp - h.at);
    h.speed = h.speed * 0.6 + d / ms * 0.4;
  }
  h.lx = x; h.ly = y; h.at = e.timeStamp;
});

const cancelTouch = () => { if (views[hand.v.slot] === hand.v) touch(hand, N.E_TOUCH_CANCEL, 0, hand.lx, hand.ly); };
let rolling = 0;

function lift(e) {
  if (!hand || hand.id !== e.pointerId) return;
  const h = hand, [x, y] = spot(e);
  if (e.type === "pointercancel") { if (!h.page && !h.back) cancelTouch(); hand = null; return; }
  hand = null;
  if (h.back) { if (x - h.x > 80) goBack(); return; }
  if (!h.page) { if (views[h.v.slot] === h.v) touch(h, N.E_TOUCH_END, 0, x, y); return; }
  const pull = refresher(h.page);
  if (h.pull > 70 && pull) { did(pull, N.E_REFRESH); return; }
  roll(h.page, h.across, e.timeStamp - h.at > 60 ? 0 : h.speed);
}
at("root").addEventListener("pointerup", lift);
at("root").addEventListener("pointercancel", lift);

/** The page rolls on for a while, or to the next place where it may stop. */
function roll(v, across, speed) {
  const key = across ? "scrollLeft" : "scrollTop", e = v.el, step = yes(v, N.K_PAGING_ENABLED) ? (across ? e.clientWidth : e.clientHeight) : val(v, N.K_SNAP_TO_INTERVAL, 0);
  if (step > 0) { const to = Math.round((e[key] + speed * 150) / step) * step; e.scrollTo({ [across ? "left" : "top"]: to, behavior: "smooth" }); return; }
  let last = performance.now(), place = e[key];
  const go = now => {
    const ms = Math.min(50, now - last); last = now;
    place += speed * ms; speed *= 0.998 ** ms; e[key] = place;
    if (Math.abs(speed) > 0.02 && Math.abs(e[key] - place) < 2 && e.isConnected) rolling = requestAnimationFrame(go);
  };
  if (Math.abs(speed) > 0.05) rolling = requestAnimationFrame(go);
}

const goBack = () => { if (!canBack) return; pass(null, "back"); tell(w => w.word(N.EV_BACK)); };

// ---------------------------------------------------------------- what the app asks of the phone

let waits = new Map();
const answers = JSON.parse(sessionStorage.getItem("answers") || "{}"), store = TRIAL ? {} : JSON.parse(sessionStorage.getItem("store") || "{}");
const QUIET = new Set(["moves", "statusbar", "hold", "haptics", "reader", "pic", "console"]);
const HERE = { haptics: "a knock that one feels", screen: "the screen", share: "would open the sheet for sharing", sound: "sound needs a phone", blip: "sound needs a phone", notify: "would show a notification", alarm: "would set an alarm", reader: "a screen reader says this" };
// What the parts tell their app when they cannot do it, and one thing that they say when they can.
const NEWS = { place: ["place denied", "place 1.3521 103.8198 10 - - - " + Date.now()], pick: ["pick closed", "pick denied"], unlock: ["unlock missing"], alarm: ["alarm set", "alarm denied"], notify: [] };

const reply = (token, ok, status, body) => { drop(token); if (token) tell(w => w.word(N.EV_REPLY, token, ok ? 1 : 0, status).str(body)); };
function drop(token) { const w = waits.get(token); if (!w) return; waits.delete(token); w.box?.remove(); w.stop?.abort(); const none = at("waits").querySelector(".none"); if (none) none.hidden = [...waits.values()].some(x => x.box); }

function note(module, method, args, how) {
  if (WALL) return WALL.note(window, module, method, args, how);
  const li = make("li", `${module}.${method} ${args.length > 300 ? args.slice(0, 300) + "..." : args}${how ? "  (" + how + ")" : ""}`);
  at("calls").prepend(li);
  while (at("calls").children.length > 100) at("calls").lastChild.remove();
}

function call(token, module, method, args) {
  const t = list(args), name = module + "." + method;
  if (module === "moves") { ours = t[1] === N.TELL_OURS; return; }
  if (module === "statusbar") { at("bar").style.color = { light: "#fff", dark: "#000" }[t[0]] || ""; return; }
  if (module === "hold") { bare = t[0] === true || t[0] === 1; at("bar").hidden = bare; return; }
  if (module === "console") console.log("app:", ...t);
  if (module === "alert") return ask(token, t, method === "sheet");
  if (module === "menu") return menu(token, t);
  if (module === "storage") {
    if (method === "set") { store[t[0]] = t[1]; if (!TRIAL) sessionStorage.setItem("store", JSON.stringify(store)); }
    note(module, method, args, "kept until this page is closed");
    const there = method === "set" || Object.hasOwn(store, t[0]);
    return void queueMicrotask(() => reply(token, there, there ? 200 : 0, method === "set" ? "" : store[t[0]] ?? ""));
  }
  if (module === "http" && method === "fetch" && (WALL ? WALL.real() : at("real").checked)) { note(module, method, args); return fetchFor(token, t); }
  if (module === "clipboard" && !TRIAL) navigator.clipboard?.writeText(String(t[0])).catch(() => {});
  if (module === "linking") { note(module, method, args, "opens nothing here"); return void queueMicrotask(() => reply(token, true, 200, "")); }
  const known = TRIAL ? undefined : answers[name];
  note(module, method, args, known ? "answered as before" : HERE[module] || (module === "clipboard" ? "copied" : "needs a phone"));
  const hints = NEWS[module];
  if (hints && !known) for (const text of hints) if (![...at("newsList").options].some(o => o.value === text)) at("newsList").append(new Option(text));
  if (known && token) return void queueMicrotask(() => reply(token, known.ok, known.status, known.body));
  if (!token) return;
  if (QUIET.has(module) || module === "screen" || module === "clipboard" || module === "share") return void queueMicrotask(() => reply(token, true, 200, ""));
  wait(token, module, method, args);
}

/** Nobody here knows the answer, so the person types it. */
function wait(token, module, method, args) {
  if (WALL) { waits.set(token, { stop: { abort: () => WALL.dropped(window, token) } }); return WALL.wait(window, token, module, method, args); }
  const name = module + "." + method, box = make("div", undefined, at("waits"), "wait");
  waits.set(token, { box });
  at("waits").querySelector(".none").hidden = true;
  make("strong", name, box); make("code", args, box);
  make("span", "Only a phone can do this. Type what it would say.", box);
  const body = make("textarea", undefined, box); body.setAttribute("aria-label", "Answer to " + name);
  const row = make("div", undefined, box), status = make("input"), keep = make("input");
  const l1 = make("label", "Status ", row); status.type = "number"; status.value = 200; l1.append(status);
  const l2 = make("label", "", row); keep.type = "checkbox"; l2.append(keep, " always");
  const send = ok => {
    const said = { ok, status: ok ? +status.value || 200 : 0, body: body.value };
    if (keep.checked) { answers[name] = said; showKept(); }
    reply(token, said.ok, said.status, said.body);
  };
  make("button", "Answer", row).onclick = () => send(true);
  make("button", "It failed", row).onclick = () => send(false);
}

function showKept() {
  sessionStorage.setItem("answers", JSON.stringify(answers));
  const all = at("kept"); all.replaceChildren();
  if (!Object.keys(answers).length) make("p", "None.", all, "none");
  for (const name of Object.keys(answers)) { const row = make("div", `${name}: ${answers[name].ok ? answers[name].body || "yes" : "failed"} `, all); make("button", "Forget", row).onclick = () => { delete answers[name]; showKept(); }; }
}

async function fetchFor(token, t) {
  const how = t[1] || {}, stop = new AbortController();
  waits.set(token, { stop });
  try {
    const body = JSON.stringify({ url: t[0], method: how.method || "GET", body: how.body || "", headers: how.headers || {}, timeout: +how.timeout || 0 });
    const said = WALL ? await WALL.fetch(window, body) : await (await fetch("http", { method: "POST", headers: { "X-Bone": "1" }, signal: stop.signal, body })).json();
    if (waits.has(token)) reply(token, said.ok, said.status, said.body);
  } catch { if (waits.has(token)) reply(token, false, 0, ""); }
}

/** A question over the app. `rows` are label, look, what it answers, and whether it can be chosen. `look` is alert, sheet or menu. */
function over(token, title, message, rows, look, away) {
  const p = phone(), veil = make("div", undefined, at("over"), "veil " + look), box = make("div", undefined, veil, "ask " + look);
  waits.set(token, { stop: { abort: () => veil.remove() } });
  box.setAttribute("role", look === "menu" ? "menu" : "alertdialog");
  if (title) make("b", title, box);
  if (message) make("p", message, box);
  const list = make("div", undefined, box, "rows");
  rows.forEach(([label, kind, pick, can]) => { if (kind === "gone") return; const b = make("button", label, list, kind); b.disabled = can === false; b.onclick = () => { pass(null, "pick", { row: pick }); reply(token, true, pick, ""); }; b.dataset.row = pick; });
  // Two short answers stand side by side on an iPhone, and three do not.
  if (look === "alert" && !p.android) list.classList.toggle("two", rows.length === 2 && [...list.children].every(b => b.scrollWidth <= b.clientWidth && b.textContent.length < 14));
  veil.onclick = e => { if (e.target === veil && away) { pass(null, "away"); away(); } };
  if (!WALL || leads()) box.querySelector("button:not(:disabled)")?.focus({ focusVisible: false });
  return box;
}

function ask(token, t, low) {
  const p = phone(), rows = (t[2] || []).map(([label, kind], i) => [label, kind === "cancel" ? "cancel" : kind === "destructive" ? "danger" : "", i]), cancel = rows.find(r => r[1] === "cancel");
  // iOS puts Cancel first of two and last of more. Since iOS 26 a choice from below has no Cancel, because a press beside it does the same.
  if (!p.android && !low && cancel) { rows.splice(rows.indexOf(cancel), 1); if (rows.length === 1) rows.unshift(cancel); else rows.push(cancel); }
  if (low && cancel && !p.android) cancel[1] = "gone";
  over(token, t[0], t[1], rows, low ? "sheet" : "alert", low && cancel ? () => reply(token, true, cancel[2], "") : null);
}

function menu(token, t) {
  // The slot of its view, the title, then three texts for each line: "DEEP PICK LETTERS", the label and the drawing.
  const rows = [], v = views[+t[0]];
  for (let i = 2; i + 2 < t.length; i += 3) {
    const [deep, pick, look = ""] = t[i].split(" ");
    rows.push(["\u2003".repeat(+deep) + (look.includes("c") ? "\u2713 " : "") + t[i + 1], look.includes("r") ? "danger" : "", +pick, !look.includes("o") && !look.includes("s")]);
  }
  const box = over(token, t[1], "", rows, "menu", () => drop(token));
  if (v?.el.getBoundingClientRect) { const r = v.el.getBoundingClientRect(), o = at("root").getBoundingClientRect(), k = zoom(); beside(box, { x: (r.left - o.left) / k, y: (r.top - o.top) / k, w: r.width / k, h: r.height / k }, phone()); }
}

// ---------------------------------------------------------------- the frame around it, and new code

function frame(p) {
  const s = at("screen"), room = at("desk").clientHeight - 60;
  const k = WALL ? WALL.zoom(window) : set.zoom || Math.min(1, Math.max(0.4, room / p.height));
  s.style.width = p.width + "px"; s.style.height = p.height + "px"; s.style.transform = `scale(${k})`; s.style.borderRadius = p.round + "px";
  at("case").style.width = p.width * k + "px"; at("case").style.height = p.height * k + "px";
  s.classList.toggle("dark", set.dark); s.classList.toggle("android", p.android);
  at("bar").style.height = Math.max(20, p.top) + "px"; at("bar").hidden = bare || p.top === 0;
  // The clock and the signs stand in the middle of what is left beside the hole for the camera, as on the phone.
  const cut = at("cut"), [kind, w, h, from] = p.cut || [""];
  at("bar").className = kind || "plain";
  if (kind === "island" || kind === "notch") at("bar").style.setProperty("--ear", (p.width - w) / 2 + "px");
  cut.className = kind; cut.hidden = !kind;
  if (kind) Object.assign(cut.style, p.wide ? { width: h + "px", height: w + "px", left: from + "px", top: (p.height - w) / 2 + "px" } : { width: w + "px", height: h + "px", left: (p.width - w) / 2 + "px", top: from + "px" });
  cut.classList.toggle("turned", p.wide);
  at("home").hidden = p.bottom === 0 || p.keyboard > 0;
  at("board").hidden = !p.keyboard; at("board").style.height = p.keyboard + "px"; if (p.keyboard) keyboard(p); else { large = true; layer = "abc"; }
  at("clock").textContent = new Date().toLocaleTimeString("en", { hour: "numeric", minute: "2-digit" }).replace(/ .*/, "").replace("\u202fAM", "").replace("\u202fPM", "");
}

function changed() { if (!WALL) sessionStorage.setItem("set", JSON.stringify(set)); again = true; work(); }

function choices(id, all, now, use) {
  const e = at(id); e.replaceChildren(...all.map(([label, value]) => new Option(label, value)));
  e.value = now; e.onchange = () => { use(e.value); changed(); };
}

choices("size", PHONES.map(p => [p.name, p.id]), set.phone, v => { set.phone = v; });
choices("letters", LETTERS, set.letters, v => { set.letters = +v; });
choices("zoom", [["fits", 0], ["50 %", 0.5], ["75 %", 0.75], ["100 %", 1], ["125 %", 1.25]], set.zoom, v => { set.zoom = +v; });
for (const id of ["dark", "keys"]) { at(id).checked = set[id]; at(id).onchange = () => { set[id] = at(id).checked; changed(); }; }
at("turn").onclick = () => { set.turned = !set.turned; changed(); };
at("back").onclick = goBack;
at("board").addEventListener("pointerdown", e => e.preventDefault());
at("fresh").onclick = () => load(true);
at("away").onchange = () => tell(w => w.word(N.EV_SIGHT, at("away").checked ? 1 : 0));
at("news").onsubmit = e => { e.preventDefault(); const text = at("newsText").value; if (text) tell(w => w.word(N.EV_NEWS).str(text)); };
addEventListener("resize", () => { if (app) frame(phone()); });

/** Takes the newest code. The state, the running timers and the open questions of the code before go over to it, unless all shall begin anew. */
/** The letters have to be here before the first text is measured, or lines break at the wrong place. One that is missing must not hurry the others. */
const lettersHere = Promise.allSettled(["400 17px 'Bone iPhone'", "700 17px 'Bone iPhone'", "400 17px 'Bone Android'", "400 17px 'Bone Android Narrow'"].map(f => document.fonts.load(f)));

async function load(fresh, code, given) {
  await lettersHere;
  const first = !app && at("root").childNodes.length === 0;
  let next;
  try { next = new Module(await WebAssembly.instantiate(code || await WebAssembly.compile(await (await fetch("app.wasm")).arrayBuffer()), {})); } catch (error) { tellWrong("The app does not load: " + error.message); return; }
  let state = given || "";
  if (!state && app && !fresh) try { state = app.text(N.BROWSER_PACK); } catch { /* It begins anew then. */ }
  const typed = document.activeElement?.bone ? [...document.querySelectorAll("#root .field")].indexOf(document.activeElement) : -1;
  if (!state || given) { for (const t of timers.values()) clearTimeout(t); timers.clear(); for (const token of [...waits.keys()]) drop(token); }
  cancelAnimationFrame(framing); framing = 0;
  views = []; fonts = []; later = []; follows = []; news = new Words(); hand = null; typing = null; canBack = false; at("back").disabled = true;
  app = null; at("root").replaceChildren(); app = next;
  tellWrong("");
  try {
    if (state) {
      const lost = app.text(N.BROWSER_WEAR, new Words().word(given ? 0 : 1).str(state));
      say(lost ? "New code. These fields of State began anew: " + lost : "New code, same state");
    } else say(first ? "" : "Begun anew");
    const tongues = app.text(N.BROWSER_TONGUES).split("\n").filter(Boolean).map(l => l.split("\t")).map(([tag, name]) => [name || tag, tag]);
    const all = tongues.length ? tongues : [["English", "en"], ["Arabic (from the right)", "ar"]];
    if (!all.some(t => t[1] === set.tongue)) set.tongue = all[0][1];
    choices("tongue", all, set.tongue, v => { set.tongue = v; });
  } catch (error) { return stopped(error); }
  again = true; work();
  if (typed >= 0) document.querySelectorAll("#root .field")[typed]?.focus();
}

const say = text => { at("said").textContent = text; };

/** Asks the tool what is new. It answers when there is something, or after a while. */
async function watch() {
  for (;;) {
    try {
      const it = await (await fetch("turn?" + turn)).json();
      at("app").textContent = it.app; document.title = it.app + ", preview";
      if (it.turn !== turn) {
        turn = it.turn;
        if (it.wrong) tellWrong(it.wrong); else if (it.ready) { const old = app ? "" : sessionStorage.getItem("carry"); sessionStorage.removeItem("carry"); await load(!app, null, old); }
      }
      if (!it.ready && !it.wrong) say("building");
    } catch { say("bone dev has ended"); await new Promise(done => setTimeout(done, 2000)); }
  }
}
/** The state as a text, for another phone or for the page with one phone. */
const packed = () => { try { return app ? app.text(N.BROWSER_PACK) : ""; } catch { return ""; } };
if (WALL) {
  for (const kind of ["pointerdown", "wheel", "keydown"]) addEventListener(kind, () => WALL.lead(window), { capture: true, passive: true });
  WALL.here(window, { load, hear, packed, tryOut: (...a) => tryOut(...a), reply, tellWrong, frame: () => frame(phone()), wear(more) { Object.assign(set, more); changed(); frame(phone()); },
    news: text => tell(w => w.word(N.EV_NEWS).str(text)), away: on => tell(w => w.word(N.EV_SIGHT, on ? 1 : 0)), back: goBack, tongues: () => [...at("tongue").options].map(o => [o.text, o.value]),
    answers: all => { for (const k of Object.keys(answers)) delete answers[k]; Object.assign(answers, all); } });
} else { showKept(); watch(); }
frame(phone());
