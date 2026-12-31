"use strict";
// Many phones side by side, the first page of `bone dev --browser`. Each phone is the page with one phone (browser.js) in a frame, with an app of its own.
// This page brings them the code, says which phone each of them is, and passes on what the person does on one to all others.

const at = id => document.getElementById(id);
const make = (kind, text, parent, look) => { const e = document.createElement(kind); if (text !== undefined) e.textContent = text; if (look) e.className = look; if (parent) parent.append(e); return e; };
const memory = (name, other) => { try { return JSON.parse(sessionStorage.getItem(name)) ?? other; } catch { return other; } };

const HOW = [["Phones", "phones"], ["Light and dark", "dark"], ["Text sizes", "letters"], ["Languages", "tongue"], ["Upright and turned", "turned"]];
const set = { how: "phones", phones: ["iphone-17-pro-max", "iphone-17", "iphone-15", "iphone-14", "iphone-13-mini", "iphone-se", "pixel-10", "galaxy-s25"], model: "iphone-17",
  dark: false, letters: 1, tongue: "", turned: false, keys: true, large: 0, together: true, ...memory("wall", {}) };
let tongues = [["English", "en"]], frames = [], first = null, last = "", code = null, turn = 0, questions = [], waits = [];

const of = w => frames.find(f => f.e.contentWindow === w);
const all = () => frames.filter(f => f.it);
const said = text => { at("said").textContent = text; };

/** What the frames ask of this page. */
window.wall = {
  zoom: 0.5,
  settings: w => of(w).look,
  here(w, it) { const f = of(w); f.it = it; if (code) start(f); },
  lead(w) { const f = of(w); if (!f || first === f) return; first = f; for (const o of frames) o.box.classList.toggle("first", o === f); },
  leads: w => first?.e.contentWindow === w,
  pass(w, m) { if (set.together) for (const f of all()) if (f !== first) f.it.hear(m); },
  real: () => at("real").checked,
  /** One request for all phones, or eight of them would order the same thing eight times. A phone that asks once more gets a new answer. */
  fetch(w, body) {
    let q = questions.find(q => q.body === body && !q.who.has(w) && performance.now() - q.when < 15000);
    if (!q) { q = { body, who: new Set(), when: performance.now(), answer: fetch("http", { method: "POST", headers: { "X-Bone": "1" }, body }).then(r => r.json()) }; questions = [...questions.slice(-50), q]; }
    q.who.add(w);
    return q.answer;
  },
  note(w, module, method, args, how) {
    const f = of(w), old = [...at("asked").children].slice(0, 30).find(li => li.what === module + method + args && !li.who.has(f));
    if (old) { old.who.add(f); return; }
    const li = make("li", `${module}.${method} ${args.length > 300 ? args.slice(0, 300) + "..." : args}${how ? "  (" + how + ")" : ""}`);
    li.what = module + method + args; li.who = new Set([f]);
    at("asked").prepend(li);
    while (at("asked").children.length > 100) at("asked").lastChild.remove();
  },
  wait(w, token, module, method, args) {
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
const EDGE = 24, NAME = 40, GAP = 12;

/** The largest size at which all phones can be seen at once. */
function fitting(looks) {
  const wide = at("desk").clientWidth - 32, high = at("desk").clientHeight - 32;
  for (let k = 1; k > 0.2; k -= 0.01) {
    let x = 0, y = 0, row = 0;
    for (const look of looks) {
      const [w, h] = extent(look).map(n => n * k + EDGE);
      if (x && x + w > wide) { y += row + GAP; x = 0; row = 0; }
      x += w + GAP; row = Math.max(row, h + NAME);
    }
    if (y + row <= high && looks.every(l => extent(l)[0] * k + EDGE <= wide)) return k;
  }
  return 0.2;
}

function show() {
  sessionStorage.setItem("wall", JSON.stringify(set));
  // Another comparison may replace every phone. The new ones go on where the old ones were.
  last = (first?.begun ? first : frames.find(o => o.begun))?.it.packed() || last;
  const list = wanted(), old = frames, k = set.large || fitting(list.map(l => l[2]));
  window.wall.zoom = k; at("large").value = k;
  frames = list.map(([name, below, look], i) => {
    const key = set.how + " " + (set.how === "phones" ? look.phone : below);
    let f = old.find(o => o.key === key);
    if (!f) {
      const box = make("figure"), top = make("figcaption", undefined, box), e = make("iframe", undefined, box);
      const alone = make("button", undefined, top, "alone"); alone.title = "This phone alone, with the app as it is now";
      f = { key, box, e, name: make("b", undefined, alone), below: make("span", undefined, alone), it: null, look };
      alone.onclick = () => only(f);
      e.title = name + ", " + below;
    }
    const changed = JSON.stringify(f.look) !== JSON.stringify(look);
    f.look = look; f.name.textContent = name; f.below.textContent = below;
    const [w, h] = extent(look); f.e.style.width = w * k + EDGE + "px"; f.e.style.height = h * k + EDGE + "px";
    if (f.it) { if (changed) f.it.wear(look); else f.it.frame(); }
    return f;
  });
  for (const o of old) if (!frames.includes(o)) { o.box.remove(); for (const q of waits) q.who.delete(o); }
  if (!frames.includes(first)) first = null;
  waiting();
  // A frame that is moved in the page loads anew, so only new ones are put in, each at its place.
  frames.forEach((f, i) => { if (!f.box.isConnected) { const next = frames.slice(i + 1).find(o => o.box.isConnected); at("phones").insertBefore(f.box, next ? next.box : null); f.e.src = "one#inside"; } });
  at("picked").textContent = `${set.phones.length} phones`;
  at("pick").hidden = set.how !== "phones"; at("onlyOne").hidden = set.how === "phones";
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

function only(f) {
  const state = f.it?.packed();
  if (state) sessionStorage.setItem("carry", state);
  sessionStorage.setItem("set", JSON.stringify({ ...memory("set", {}), ...f.look }));
  location.href = "one";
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
addEventListener("pointerdown", e => { if (!at("pick").contains(e.target)) at("pick").open = false; });
at("large").oninput = () => { set.large = +at("large").value; show(); };
at("fit").onclick = () => { set.large = 0; show(); };
at("back").onclick = () => { for (const f of all()) f.it.back(); };
at("fresh").onclick = () => { for (const f of all()) start(f, true); };
at("gather").onclick = () => { const f = first || all()[0], state = f?.it?.packed(); if (state) for (const o of all()) if (o !== f) start(o, false, state); };
at("calls").onclick = () => { const s = at("side"); s.hidden = !s.hidden; at("calls").setAttribute("aria-expanded", !s.hidden); document.body.classList.toggle("sided", !s.hidden); show(); };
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
