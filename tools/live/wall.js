"use strict";
// Many phones side by side, the first page of `bone dev --browser`. Each phone is the page with one phone (browser.js) in a frame, with an app of its own.
// This page brings them the code, says which phone each of them is, and passes on what the person does on one to all others.

const at = id => document.getElementById(id);
const make = (kind, text, parent, look) => { const e = document.createElement(kind); if (text !== undefined) e.textContent = text; if (look) e.className = look; if (parent) parent.append(e); return e; };
const memory = (name, other) => { try { return JSON.parse(sessionStorage.getItem(name)) ?? other; } catch { return other; } };

const HOW = [["Compare phones", "phones"], ["Compare light and dark", "dark"], ["Compare text sizes", "letters"], ["Compare languages", "tongue"], ["Compare upright and turned", "turned"]];
const set = { how: "phones", phones: ["iphone-17", "iphone-17-pro-max", "iphone-13-mini", "iphone-se", "pixel-10", "galaxy-s25"], model: "iphone-17",
  dark: false, letters: 1, tongue: "", turned: false, keys: true, main: "iphone-17", together: true, ...memory("wall2", {}) };
let tongues = [["English", "en"]], frames = [], first = null, last = "", code = null, turn = 0, questions = [], waits = [];

let trials = [];
const of = w => frames.find(f => f.e.contentWindow === w) || trials.find(f => f.e.contentWindow === w);
const all = () => frames.filter(f => f.it);
const said = text => { at("said").textContent = text; };

/** What the frames ask of this page. */
window.wall = {
  zoom: w => of(w).k,
  settings: w => of(w).look,
  trial: w => trials.some(f => f.e.contentWindow === w),
  here(w, it) { const f = of(w); f.it = it; if (f.ready) f.ready(); else if (code) start(f); },
  lead(w) { first = frames.find(f => f.e.contentWindow === w) || first; },
  leads: w => first?.e.contentWindow === w,
  pass(w, m) { if (set.together) for (const f of all()) if (f !== first) f.it.hear(m); },
  real: () => at("real").checked,
  /** One request for all phones, or eight of them would order the same thing eight times. A phone that asks once more gets a new answer. */
  fetch(w, body) {
    if (this.trial(w)) return Promise.resolve({ ok: false, status: 0, body: "" });
    let q = questions.find(q => q.body === body && !q.who.has(w) && performance.now() - q.when < 15000);
    if (!q) { q = { body, who: new Set(), when: performance.now(), answer: fetch("http", { method: "POST", headers: { "X-Bone": "1" }, body }).then(r => r.json()) }; questions = [...questions.slice(-50), q]; }
    q.who.add(w);
    return q.answer;
  },
  note(w, module, method, args, how) {
    if (this.trial(w)) return;
    const f = of(w), old = [...at("asked").children].slice(0, 30).find(li => li.what === module + method + args && !li.who.has(f));
    if (old) { old.who.add(f); return; }
    const li = make("li", `${module}.${method} ${args.length > 300 ? args.slice(0, 300) + "..." : args}${how ? "  (" + how + ")" : ""}`);
    li.what = module + method + args; li.who = new Set([f]);
    at("asked").prepend(li);
    while (at("asked").children.length > 100) at("asked").lastChild.remove();
  },
  wait(w, token, module, method, args) {
    if (this.trial(w)) { const f = of(w); f.asked.add(module + "." + method); setTimeout(() => f.it?.reply(token, false, 0, ""), 30); return; }
    const f = of(w), name = module + "." + method;
    let one = waits.find(q => q.name === name && q.args === args && !q.who.has(f));
    if (!one) {
      const box = make("div", undefined, at("waits"), "wait");
      one = { name, args, who: new Map(), box }; waits.push(one);
      make("strong", name, box); make("code", args, box); make("span", "Only a phone can do this. Type what it would say. All phones hear it.", box);
      const body = make("textarea", undefined, box); body.setAttribute("aria-label", "Answer to " + name);
      const row = make("div", undefined, box), l1 = make("label", "Status ", row), status = make("input", undefined, l1), l2 = make("label", "", row), keep = make("input", undefined, l2);
      status.type = "number"; status.value = 200; keep.type = "checkbox"; l2.append(" always");
      const send = ok => {
        const it = { ok, status: ok ? +status.value || 200 : 0, body: body.value };
        if (keep.checked) { const kept = { ...memory("answers", {}), [name]: it }; sessionStorage.setItem("answers", JSON.stringify(kept)); for (const o of all()) o.it.answers(kept); }
        for (const [o, t] of [...one.who]) o.it?.reply(t, it.ok, it.status, it.body);
      };
      make("button", "Answer", row).onclick = () => send(true);
      make("button", "It failed", row).onclick = () => send(false);
    }
    one.who.set(f, token); waiting();
  },
  dropped(w, token) { const f = of(w); for (const q of waits) if (q.who.get(f) === token) q.who.delete(f); waiting(); },
};

function waiting() {
  waits = waits.filter(q => { if (!q.who.size) q.box.remove(); return q.who.size; });
  at("waits").querySelector(".none").hidden = waits.length > 0;
  at("calls").classList.toggle("asks", waits.length > 0);
  at("calls").textContent = waits.length ? `Phone calls, ${waits.length} waiting` : "Phone calls";
}

// ---------------------------------------------------------------- the phones

/** The phones to show: a name for each, what stands below it, and its settings. */
function wanted() {
  const same = { dark: set.dark, letters: set.letters, tongue: set.tongue, turned: set.turned, keys: set.keys, phone: set.model };
  const name = phoneOf(set.model).name;
  if (set.how === "dark") return [[name, "light", { ...same, dark: false }], [name, "dark", { ...same, dark: true }]];
  if (set.how === "letters") return LETTERS.map(([label, letters]) => [name, "text: " + label, { ...same, letters }]);
  if (set.how === "tongue") return tongues.map(([label, tongue]) => [name, label, { ...same, tongue }]);
  if (set.how === "turned") return [[name, "upright", { ...same, turned: false }], [name, "turned", { ...same, turned: true }]];
  return PHONES.filter(p => set.phones.includes(p.id)).map(p => [p.name, set.turned ? `${p.h} x ${p.w}` : `${p.w} x ${p.h}`, { ...same, phone: p.id }]);
}

const extent = look => { const p = phoneOf(look.phone); return look.turned ? [p.h, p.w] : [p.w, p.h]; };
const EDGE = 24, NAME = 40, GAP = 12, READ = 0.6;

/** Where each phone stands and how large it is. Phones: one large enough to read, the others small beside it. Else all are as large as fits, but never too
 *  small to read: then the page scrolls. */
function places(looks, main) {
  const wide = at("desk").clientWidth - 32, high = at("desk").clientHeight - 32, sizes = looks.map(extent), out = [];
  const rows = (list, k, from, room) => {
    let x = 0, y = 0, tall = 0;
    for (const i of list) {
      const w = sizes[i][0] * k + EDGE, h = sizes[i][1] * k + EDGE + NAME;
      if (x && x + w > room) { x = 0; y += tall + GAP; tall = 0; }
      out[i] = { x: from + x, y, k }; x += w + GAP; tall = Math.max(tall, h);
    }
    return y + tall;
  };
  const every = looks.map((_, i) => i), rest = every.filter(i => i !== main);
  const largest = (list, from, room, least) => { for (let k = 1; k > least; k -= 0.01) if (list.every(i => sizes[i][0] * k + EDGE <= room) && rows(list, k, from, room) <= high) return k; return least; };
  if (main < 0 || !rest.length) return { out, k: rows(every, largest(every, 0, wide, READ), 0, wide) };
  const [w, h] = sizes[main], k = Math.max(READ, Math.min(1, (high - EDGE - NAME) / h, (wide * 0.62 - EDGE) / w)), from = w * k + EDGE + 28;
  rows(rest, largest(rest, from, wide - from, 0.2), from, wide - from);
  out[main] = { x: 0, y: 0, k };
  return { out };
}

function show() {
  sessionStorage.setItem("wall2", JSON.stringify(set));
  // Another comparison may replace every phone. The new ones go on where the old ones were.
  last = (first?.begun ? first : frames.find(o => o.begun))?.it.packed() || last;
  const list = wanted(), old = frames, main = set.how === "phones" ? Math.max(0, list.findIndex(l => l[2].phone === set.main)) : -1, { out } = places(list.map(l => l[2]), main);
  frames = list.map(([name, below, look], i) => {
    const key = set.how + " " + (set.how === "phones" ? look.phone : below);
    let f = old.find(o => o.key === key);
    if (!f) {
      const box = make("figure"), top = make("figcaption", undefined, box), e = make("iframe", undefined, box), cover = make("button", undefined, box, "cover");
      f = { key, box, e, name: make("b", undefined, top), below: make("span", undefined, top), it: null, look };
      cover.onclick = () => { set.main = f.look.phone; first = f; show(); }; cover.setAttribute("aria-label", "Show " + name + " large"); cover.title = "Show large";
      e.title = name + ", " + below;
    }
    f.k = out[i].k; f.box.classList.toggle("small", main >= 0 && i !== main);
    Object.assign(f.box.style, { left: out[i].x + "px", top: out[i].y + "px" });
    const changed = JSON.stringify(f.look) !== JSON.stringify(look);
    f.look = look; f.name.textContent = name; f.below.textContent = below;
    const [w, h] = extent(look); f.e.style.width = w * f.k + EDGE + "px"; f.e.style.height = h * f.k + EDGE + "px";
    if (f.it) { if (changed) f.it.wear(look); else f.it.frame(); }
    return f;
  });
  for (const o of old) if (!frames.includes(o)) { o.box.remove(); for (const q of waits) q.who.delete(o); }
  if (main >= 0) first = frames[main]; else if (!frames.includes(first)) first = null;
  const right = Math.max(...frames.map((f, i) => out[i].x + extent(f.look)[0] * f.k + EDGE)), low = Math.max(...frames.map((f, i) => out[i].y + extent(f.look)[1] * f.k + EDGE + NAME));
  at("phones").style.width = right + "px"; at("phones").style.height = low + "px";
  waiting();
  // A frame that is moved in the page loads anew, so only new ones are put in, each at its place.
  frames.forEach((f, i) => { if (!f.box.isConnected) { const next = frames.slice(i + 1).find(o => o.box.isConnected); at("phones").insertBefore(f.box, next ? next.box : null); f.e.src = "one#inside"; } });
  at("picked").textContent = `${set.phones.length} phones`;
  at("pick").hidden = set.how !== "phones"; at("model").hidden = set.how === "phones";
}

/** The new code, or the first one. A phone that comes later begins where the others are. */
async function start(f, fresh, state) {
  const other = f.begun || fresh ? "" : (first?.begun ? first : frames.find(o => o.begun))?.it.packed() || last;
  f.begun = true;
  await f.it.load(!!fresh, code, state || other || "");
  const known = f.it.tongues();
  if (JSON.stringify(known) === JSON.stringify(tongues)) return;
  tongues = known;
  if (!tongues.some(t => t[1] === set.tongue)) set.tongue = tongues[0][1];
  choices("tongue", tongues, set.tongue);
  show();
}

// ---------------------------------------------------------------- the check: can the app work on these phones?

let checking = false;
const WAYS = [["usual", {}, 70, 30], ["largest text", { letters: 2 }, 40, 20], ["turned", { turned: true }, 40, 20]];
const SIGN = { stop: ["\u2715", "Does not work"], no: ["\u2715", "Cannot do everything"], bad: ["!", "Works, with faults"], fix: ["\u2715", "Has a fault"], some: ["!", "Depends on its system"], small: ["\u2713", "Works, with hints"], good: ["\u2713", "Works"] };
const WORST = ["stop", "fix", "no", "bad", "some", "small", "good"];

const some = names => names.slice(0, 3).join(", ") + (names.length > 3 ? ` and ${names.length - 3} more` : "");

/** One hidden phone, with an app of its own that can do no harm. */
async function trial(p, more, most, seconds, system) {
  const look = { dark: false, letters: 1, tongue: set.tongue, turned: false, keys: true, phone: p.id, system, ...more }, [w, h] = extent(look);
  const e = make("iframe", undefined, document.body, "trial"), f = { e, look, k: 1, it: null, asked: new Set() };
  e.style.width = w + EDGE + "px"; e.style.height = h + EDGE + "px"; e.tabIndex = -1; e.setAttribute("aria-hidden", "true");
  trials.push(f);
  try {
    const here = new Promise(done => { f.ready = done; });
    e.src = "one#inside"; await here;
    await f.it.load(true, code);
    return { ...await f.it.tryOut(code, most, seconds), asked: [...f.asked] };
  } finally { trials = trials.filter(o => o !== f); e.remove(); }
}

async function check() {
  if (!code) return said("There is no app to check yet");
  checking = true; at("check").disabled = true;
  const out = at("checked"), list = PHONES.filter(p => set.phones.includes(p.id)), found = new Map(list.map(p => [p.id, { faults: [], pressed: 0, asked: new Set(), pages: new Set(), left: WAYS.length, cut: false }]));
  out.replaceChildren();
  make("h2", "Can it work on these phones?", out);
  const sum = make("p", "Starting", out, "sum"), built = make("div", undefined, out), all = make("div", undefined, out);
  const line = (box, level, text, why) => { const r = make("div", undefined, box, "line " + level); make("i", SIGN[level][0], r); const d = make("div", undefined, r); make("b", text, d); if (why) make("span", why, d); return r; };
  let fits = null, fails = "";
  const draw = () => {
    const done = [...found.values()].filter(f => !f.left).length;
    built.replaceChildren(); make("h3", "The code", built);
    if (fits) for (const [what, good, text] of fits.built) line(built, good ? "good" : "stop", what, good ? "" : text.slice(0, 700));
    else line(built, fails ? "some" : "small", fails || "Building it for iPhone and Android. This takes about half a minute", "");
    // What is the same on every phone is said once, and below each phone only what is special about it.
    const of = new Map(list.map(p => {
      const f = found.get(p.id), same = new Map();
      for (const x of [...(fits?.phones[p.id] || []), ...f.faults]) {
        // Faults of one kind stand together, or a long list would say the same thing a hundred times.
        const key = x.level + (x.kind && x.kind !== "stop" ? x.kind : x.what);
        if (!same.has(key)) same.set(key, { ...x, names: new Set(), ways: new Set() });
        same.get(key).names.add(x.what); if (x.way) same.get(key).ways.add(x.way);
      }
      return [p.id, same];
    }));
    const every = done === list.length && list.length > 1 ? [...of.get(list[0].id).keys()].filter(key => list.every(p => of.get(p.id).has(key))) : [];
    const tell = (box, faults) => {
      for (const x of faults.sort((a, b) => WORST.indexOf(a.level) - WORST.indexOf(b.level)).slice(0, 30))
        line(box, x.level, some([...x.names]), x.why + (x.page && x.names.size === 1 ? `. On the page "${x.page}"` : "") + (x.ways.size && x.ways.size < WAYS.length ? ` (${[...x.ways].join(", ")})` : ""));
    };
    all.replaceChildren();
    if (every.length) { make("h3", "On all of them", all); tell(all, every.map(key => ({ ...of.get(list[0].id).get(key), names: new Set(list.flatMap(p => [...of.get(p.id).get(key).names])) }))); }
    make("h3", "The phones", all);
    let works = 0;
    for (const p of list) {
      const f = found.get(p.id), same = of.get(p.id), own = [...same].filter(([key]) => !every.includes(key)).map(([, x]) => x), worst = WORST.find(l => [...same.values()].some(x => x.level === l)) || "good";
      const box = make("details", undefined, all, "phone"), top = make("summary", undefined, box);
      box.open = open.has(p.id); top.onclick = () => { if (box.open) open.delete(p.id); else open.add(p.id); };
      make("i", f.left ? "\u2026" : SIGN[worst][0], top, f.left ? "" : worst); make("b", p.name, top); make("span", f.left ? "running" : SIGN[worst][1] + (own.length ? ` (${own.length})` : ""), top);
      if (!f.left && !["stop", "fix"].includes(worst)) works++;
      if (every.length && !own.length) make("p", "Nothing besides what is the same on all.", box, "note");
      tell(box, own);
      if (!f.left) make("p", `${f.pressed} presses on ${f.pages.size} pages, in three ways: usual, largest text, turned.${f.cut ? " There was more than the check had time for." : ""}`, box, "note");
      if (f.asked.size) make("p", "Answered with no, because only a phone can do it: " + [...f.asked].join(", "), box, "note");
    }
    const broken = fits?.built.some(b => !b[1]);
    sum.textContent = done < list.length ? `${done} of ${list.length} phones done` : broken ? "The code does not build for a phone yet, see below." : !fits && !fails ? "All phones done, still building the code" : `Works on ${works} of ${list.length} phones, as far as this check can see.`;
  };
  const open = new Set();
  draw();
  const other = fetch("fits").then(async r => { const it = await r.json(); if (it.wrong) fails = it.wrong; else fits = it; }).catch(() => { fails = "The code could not be built for the phones here"; }).then(draw);
  // Which system the oldest of these phones may have, since that one is the hardest.
  const systems = await fetch("systems").then(r => r.json()).catch(() => ({}));
  const jobs = WAYS.flatMap(([way, more, most, seconds]) => list.map(p => async () => {
    const f = found.get(p.id);
    try {
      const it = await trial(p, more, most, seconds, systems[p.id]);
      for (const x of it.faults) f.faults.push({ ...x, way });
      f.pressed += it.pressed; it.asked.forEach(x => f.asked.add(x)); it.pages.forEach(x => f.pages.add(x)); f.cut ||= !it.whole;
    } catch (error) { f.faults.push({ level: "stop", what: "The check", why: "it could not run: " + error.message, way }); }
    f.left--; draw();
  }));
  await Promise.all([1, 2, 3, 4].map(async () => { while (jobs.length) await jobs.shift()(); }));
  await other; draw();
  make("p", "Not tried: speed, sound, camera, Bluetooth, purchases, and what only Apple's and Google's own system does. For that, run it on a simulator or a phone.", out, "note");
  at("check").textContent = "Check again"; at("check").disabled = false; checking = false;
}

// ---------------------------------------------------------------- the bar above

function choices(id, list, now) { const e = at(id); e.replaceChildren(...list.map(([label, value]) => new Option(label, value))); e.value = now; }

choices("how", HOW, set.how); choices("model", PHONES.map(p => [p.name, p.id]), set.model); choices("letters", LETTERS, set.letters); choices("tongue", tongues, "en");
for (const id of ["how", "model", "tongue"]) at(id).onchange = () => { set[id] = at(id).value; show(); };
at("letters").onchange = () => { set.letters = +at("letters").value; show(); };
for (const id of ["dark", "turned", "keys", "together"]) { at(id).checked = set[id]; at(id).onchange = () => { set[id] = at(id).checked; show(); }; }
for (const p of PHONES) {
  const l = make("label", undefined, at("models")), c = make("input", undefined, l);
  c.type = "checkbox"; c.checked = set.phones.includes(p.id); l.append(" " + p.name); make("i", `${p.w} x ${p.h}`, l);
  c.onchange = () => { set.phones = c.checked ? [...set.phones, p.id] : set.phones.filter(x => x !== p.id); show(); };
}
for (const id of ["pick", "more"]) { addEventListener("pointerdown", e => { if (!at(id).contains(e.target)) at(id).open = false; }); addEventListener("blur", () => { at(id).open = false; }); }
at("back").onclick = () => { for (const f of all()) f.it.back(); };
at("fresh").onclick = () => { for (const f of all()) start(f, true); };
at("gather").onclick = () => { const f = first || all()[0], state = f?.it?.packed(); if (state) for (const o of all()) if (o !== f) start(o, false, state); };
/** Beside the phones: the calls of the phone, or what the check has found. */
function beside(what) {
  const open = !at("side").hidden && at(what).hidden === false, s = at("side");
  s.hidden = open; for (const id of ["asks", "checked"]) at(id).hidden = open || id !== what;
  at("calls").setAttribute("aria-expanded", !open && what === "asks"); document.body.classList.toggle("sided", !open); show();
}
at("calls").onclick = () => beside("asks");
at("check").onclick = () => { if (at("side").hidden || at("checked").hidden) beside("checked"); if (!checking) check(); };
at("away").onchange = () => { for (const f of all()) f.it.away(at("away").checked); };
at("news").onsubmit = e => { e.preventDefault(); const text = at("newsText").value; if (text) for (const f of all()) f.it.news(text); };
addEventListener("resize", show);

function wrong(text) { at("wrong").textContent = text; at("wrong").hidden = !text; }

/** Asks the tool what is new, once for all phones. */
async function watch() {
  for (;;) {
    try {
      const it = await (await fetch("turn?" + turn)).json();
      at("app").textContent = it.app; document.title = it.app + ", preview";
      if (it.turn !== turn) {
        turn = it.turn;
        wrong(it.wrong);
        if (!it.wrong && it.ready) {
          const old = code;
          code = await WebAssembly.compile(await (await fetch("app.wasm")).arrayBuffer());
          await Promise.all(all().map(f => start(f)));
          said(old ? "New code, same state" : "");
        }
      }
      if (!it.ready && !it.wrong) said("building");
    } catch (error) { said("bone dev has ended"); await new Promise(done => setTimeout(done, 2000)); }
  }
}
show();
watch();
