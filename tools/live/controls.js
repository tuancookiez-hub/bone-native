"use strict";
// The phone's own controls, drawn for the preview: date fields, calendar, wheels, questions, menus and the keyboard. browser.js uses them.
// Sizes and colors of the iPhone were measured on Apple's simulator with iOS 26.5 on 1 January 2027. Nothing here is a picture or a file of Apple or Google.

const two = x => String(x).padStart(2, "0");
const spoken = () => set.tongue || "en";
const dated = (y, m, d) => new Date(Date.UTC(y, m - 1, d));
const said = (day, how) => new Intl.DateTimeFormat(spoken(), { ...how, timeZone: "UTC" }).format(day);
const clocked = minute => new Intl.DateTimeFormat(spoken(), { hour: "numeric", minute: "2-digit", timeZone: "UTC" }).format(new Date(minute * 60000));
const halves = () => new Intl.DateTimeFormat(spoken(), { hour: "numeric", timeZone: "UTC" }).resolvedOptions().hour12;
const bit = (look, parent, text, kind = "div") => { const e = make(kind, text, parent, look); if (kind === "button") { e.type = "button"; e.tabIndex = -1; } return e; };

/** A wheel: rows on a cylinder. `rows` are the texts, `at` the chosen one. `done` hears the new place when it stands still. */
function wheel(parent, rows, at, look, done) {
  const e = bit("drum " + look, parent), high = phone().android ? 60 : 32, items = rows.map(t => bit("tooth", e, t));
  let place = at, drag = null, stopping = 0;
  const show = () => items.forEach((o, i) => {
    const far = i - place, turn = far * 20;
    o.style.display = Math.abs(far) > (phone().android ? 1.6 : 4.2) ? "none" : "";
    o.style.transform = phone().android ? `translateY(${far * high}px)` : `translateY(${Math.sin(turn * Math.PI / 180) * 91}px) scaleY(${Math.cos(turn * Math.PI / 180)}) scale(${Math.abs(far) < 0.5 ? 1 : 0.86})`;
    o.classList.toggle("now", Math.abs(far) < 0.5);
    o.style.opacity = Math.abs(far) < 0.5 ? 1 : phone().android ? 0.55 : Math.max(0.05, 0.42 - Math.abs(far) * 0.07);
  });
  const settle = to => { place = Math.max(0, Math.min(rows.length - 1, Math.round(to))); show(); done(place); };
  e.onpointerdown = x => { drag = [x.clientY, place, false]; e.setPointerCapture(x.pointerId); };
  e.onpointermove = x => { if (!drag) return; const by = (drag[0] - x.clientY) / zoom() / high; if (Math.abs(by) > 0.15) drag[2] = true; place = Math.max(0, Math.min(rows.length - 1, drag[1] + by)); show(); };
  e.onpointerup = x => { if (!drag) return; const r = e.getBoundingClientRect(), to = drag[2] ? place : place + (x.clientY - r.top - r.height / 2) / zoom() / high; drag = null; settle(to); };
  e.onpointercancel = () => { drag = null; settle(place); };
  e.onwheel = x => { x.preventDefault(); x.stopPropagation(); place = Math.max(0, Math.min(rows.length - 1, place + x.deltaY / 100)); show(); clearTimeout(stopping); stopping = setTimeout(() => settle(place), 160); };
  show();
}

/** The wheels for a time, or for how long something takes. */
function timeWheels(e, minute, length, change) {
  const half = !length && halves(), box = bit(half && !phone().android ? "wheels clock" : "wheels", e), hour = Math.floor(minute / 60);
  bit("band", box);
  let h = half ? (hour + 11) % 12 : hour, m = minute % 60, pm = hour > 11 ? 1 : 0;
  const tell = () => change((half ? (h + 1) % 12 + 12 * pm : h) * 60 + m);
  wheel(box, Array.from({ length: half ? 12 : 24 }, (_, i) => half ? String(i + 1) : length ? String(i) : two(i)), h, "hours", i => { h = i; tell(); });
  if (length && !phone().android) bit("unit", box, h === 1 ? "hour" : "hours");
  wheel(box, Array.from({ length: 60 }, (_, i) => length && !phone().android ? String(i) : two(i)), m, "minutes", i => { m = i; tell(); });
  if (length && !phone().android) bit("unit", box, "min");
  if (half) wheel(box, ["AM", "PM"], pm, "half", i => { pm = i; tell(); });
}

/** A month to choose a day from. */
function month(e, day, least, most, choose) {
  const [y, m] = e.month || day, box = bit("month", e), top = bit("top", box), first = dated(y, m, 1), days = new Date(Date.UTC(y, m, 0)).getUTCDate();
  bit("name", top, said(first, { month: "long", year: "numeric" }));
  const go = by => { const d = dated(y, m + by, 1); e.month = [d.getUTCFullYear(), d.getUTCMonth() + 1]; box.remove(); month(e, day, least, most, choose); e.prepend(e.querySelector(".month")); };
  bit("before", top, "", "button").onclick = () => go(-1); bit("after", top, "", "button").onclick = () => go(1);
  let from = 0; try { const l = new Intl.Locale(spoken()); from = (l.getWeekInfo?.() ?? l.weekInfo).firstDay % 7; } catch { /* Sunday then. */ }
  // The month keeps its height: six weeks stand closer together than five.
  const grid = bit("grid", box), before = (first.getUTCDay() - from + 7) % 7, weeks = Math.ceil((before + days) / 7);
  grid.style.setProperty("--week", (phone().android ? 40 : ((e.bone?.f?.[3] || 324) - (e.querySelector(".clockrow") || val(e.bone || { p: new Map() }, N.K_MODE_MORE, 0) >= 4 ? 50 : 0) - 97) / weeks) + "px");
  for (let i = 0; i < 7; i++) bit("week", grid, said(dated(2027, 3, 7 + (from + i) % 7), { weekday: phone().android ? "narrow" : "short" }));
  for (let i = before; i > 0; i--) bit("none", grid);
  const number = (a, b, c) => a * 10000 + b * 100 + c;
  for (let d = 1; d <= days; d++) {
    const n = number(y, m, d), b = bit(n === number(...day) ? "day chosen" : "day", grid, String(d), "button");
    b.disabled = !!least && n < number(...least) || !!most && n > number(...most);
    b.onclick = () => { e.month = null; choose([y, m, d]); };
  }
}

/** The date picker in the look that the app chose: 0 a field, 1 wheels, 2 a month. */
function datePicker(v) {
  const e = v.el, more = val(v, N.K_MODE_MORE, 0), look = more & 3, timed = more >= 4, parts = t => { const n = (t.match(/\d+/g) || []).map(Number); return n.length < 3 ? null : n; };
  const now = parts(str(v, N.K_VALUE)) || [2027, 1, 1], day = now.slice(0, 3), minute = (now[3] || 0) * 60 + (now[4] || 0), least = parts(str(v, N.K_LEAST)), most = parts(str(v, N.K_MOST));
  const key = [str(v, N.K_VALUE), str(v, N.K_LEAST), str(v, N.K_MOST), more, spoken(), phone().android].join();
  if (v.drawn === key) return;
  v.drawn = key; e.replaceChildren(); e.className = "v own date look" + look;
  const send = (d, min) => {
    // As the phone does: never before the first day or after the last one.
    let t = `${String(d[0]).padStart(4, "0")}-${two(d[1])}-${two(d[2])}` + (timed ? ` ${two(Math.floor(min / 60))}:${two(min % 60)}` : ""), low = str(v, N.K_LEAST).slice(0, t.length), high = str(v, N.K_MOST).slice(0, t.length);
    if (low && t < low) t = low; if (high && t > high) t = high;
    says(v, t);
  };
  if (look === 2) {
    month(e, day, least, most, d => send(d, minute));
    if (timed) { const row = bit("clockrow", e); bit("name", row, "Time"); bit("pill", row, clocked(minute), "button").onclick = () => popup(v, box => timeWheels(box, minute, false, m => send(day, m))); }
  } else if (look === 1) {
    const box = bit("wheels", e); bit("band", box);
    if (timed) {
      const all = Array.from({ length: 121 }, (_, i) => dated(day[0], day[1], day[2] + i - 60));
      wheel(box, all.map((d, i) => said(d, { weekday: "short", month: "short", day: "numeric" }).replace(",", "")), 60, "long", i => send([all[i].getUTCFullYear(), all[i].getUTCMonth() + 1, all[i].getUTCDate()], minute));
      const h = Math.floor(minute / 60), half = halves();
      wheel(box, Array.from({ length: half ? 12 : 24 }, (_, i) => String(half ? i + 1 : i)), half ? (h + 11) % 12 : h, "hours", i => send(day, (half ? (i + 1) % 12 + (h > 11 ? 12 : 0) : i) * 60 + minute % 60));
      wheel(box, Array.from({ length: 60 }, (_, i) => two(i)), minute % 60, "minutes", i => send(day, h * 60 + i));
      if (half) wheel(box, ["AM", "PM"], h > 11 ? 1 : 0, "half", i => send(day, h % 12 * 60 + i * 720 + minute % 60));
    } else {
      const last = (y, m) => new Date(Date.UTC(y, m, 0)).getUTCDate(), kept = (y, m, d) => [y, m, Math.min(d, last(y, m))];
      wheel(box, Array.from({ length: 12 }, (_, i) => said(dated(2027, i + 1, 1), { month: "long" })), day[1] - 1, "long", i => send(kept(day[0], i + 1, day[2]), minute));
      wheel(box, Array.from({ length: last(day[0], day[1]) }, (_, i) => String(i + 1)), day[2] - 1, "minutes", i => send([day[0], day[1], i + 1], minute));
      wheel(box, Array.from({ length: 201 }, (_, i) => String(day[0] - 100 + i)), 100, "year", i => send(kept(day[0] - 100 + i, day[1], day[2]), minute));
    }
  } else {
    const row = bit("pills", e);
    if (phone().android && timed) {
      // One field for both: first the day, then the time.
      bit("pill", row, said(dated(...day), { dateStyle: "medium" }) + ", " + clocked(minute), "button").onclick = () => popup(v, box => month(box, day, least, most, d => { box.shut(); send(d, minute); popup(v, two => timeWheels(two, minute, false, m => send(d, m))); }));
      return;
    }
    bit("pill", row, said(dated(...day), { dateStyle: "medium" }), "button").onclick = () => popup(v, box => month(box, day, least, most, d => { box.shut(); send(d, minute); }));
    if (timed) bit("pill", row, clocked(minute), "button").onclick = () => popup(v, box => timeWheels(box, minute, false, m => send(day, m)));
  }
}

/** A small window beside a view, as the date field opens one. A press beside it shuts it. */
function popup(v, fill) {
  const veil = bit("veil bare", at("over")), box = bit("ask float", veil), r = v.el.getBoundingClientRect(), o = at("root").getBoundingClientRect(), k = zoom(), p = phone();
  box.shut = () => veil.remove();
  veil.onclick = e => { if (e.target === veil) box.shut(); };
  if (WALL && !leads()) { veil.remove(); return; }
  fill(box);
  beside(box, { x: (r.left - o.left) / k, y: (r.top - o.top) / k, w: r.width / k, h: r.height / k }, p);
}

/** Puts a window below a view, or above it when there is no room. */
function beside(box, r, p) {
  const w = box.offsetWidth, h = box.offsetHeight, low = r.y + r.h + 8, y = low + h < p.height - p.bottom - 8 ? low : Math.max(p.top + 8, r.y - h - 8);
  Object.assign(box.style, { position: "absolute", left: Math.max(12, Math.min(p.width - w - 12, r.x + r.w / 2 - w / 2)) + "px", top: Math.min(y, p.height - p.bottom - h - 8) + "px", margin: 0 });
}

// ---------------------------------------------------------------- the keyboard

const ROWS = { abc: ["qwertyuiop", "asdfghjkl", "zxcvbnm"], "123": ["1234567890", "-/:;()$&@\"", ".,?!'"], pad: ["123", "456", "789"] };
const LETTERS_BELOW = ["", "ABC", "DEF", "GHI", "JKL", "MNO", "PQRS", "TUV", "WXYZ"];
let layer = "abc", large = true;

/** How high the keyboard is. iPhone with iOS 26: 335 with letters and 308 with numbers on a 402 wide one. */
function boardHigh(p, wide) {
  const pad = typing && [N.S_NUMBER_PAD, N.S_DECIMAL_PAD, N.S_PHONE_PAD].includes(val(typing, N.K_KEYBOARD_TYPE));
  if (p.android) return Math.round(wide ? p.w * 0.55 : 268 + p.bottom);
  if (wide) return Math.round(p.w * 0.53);
  if (p.w > 700) return 400;
  return (pad ? 308 : 335) - 34 + p.bottom + (p.w > 410 ? 11 : 0) - (p.bottom ? 0 : 41);
}

function keyboard(p) {
  const e = at("board"), kind = typing ? val(typing, N.K_KEYBOARD_TYPE) : 0, pad = [N.S_NUMBER_PAD, N.S_DECIMAL_PAD, N.S_PHONE_PAD].includes(kind), key = [layer, large, kind, p.android, p.width, p.keyboard].join();
  if (e.key === key) return;
  e.key = key; e.replaceChildren(); e.className = pad ? "pad" : "";
  const press = (text, act) => () => {
    const f = typing?.el; if (!f || f.readOnly) return;
    let [a, b] = [f.selectionStart ?? f.value.length, f.selectionEnd ?? f.value.length], put = text;
    if (act === "back") { if (a === b && a > 0) a -= [...f.value.slice(0, a)].at(-1).length; put = ""; }
    if (act === "return") { if (f.tagName !== "TEXTAREA") { did(typing, N.E_SUBMIT_EDITING); return; } put = "\n"; }
    if (f.maxLength > 0 && f.value.length - (b - a) + put.length > f.maxLength) return;
    f.setRangeText(put, a, b, "end"); says(typing, f.value);
    if (large && layer === "abc") { large = false; keyboard(phone()); }
  };
  const one = (row, label, look = "", act) => { const b = bit("key " + look, row, label, "button"); b.onclick = press(label, act); return b; };
  if (pad) {
    ROWS.pad.forEach((r, i) => { const row = bit("keys", e); [...r].forEach((c, j) => { const b = one(row, c); if (LETTERS_BELOW[i * 3 + j]) bit("sub", b, LETTERS_BELOW[i * 3 + j], "small"); }); });
    const row = bit("keys", e); if (kind === N.S_DECIMAL_PAD) one(row, "."); else bit("key none", row); one(row, "0"); one(row, "", "erase plain", "back");
    return;
  }
  if (!p.android || !p.wide) bit("words", e).innerHTML = "<i></i><i></i><i></i>";
  ROWS[layer].forEach((r, i) => {
    const row = bit("keys row" + i, e);
    if (i === 2) { const s = bit("key shift" + (large && layer === "abc" ? " on" : ""), row, layer === "abc" ? "" : "#+=", "button"); s.onclick = () => { large = !large; keyboard(phone()); }; }
    for (const c of r) one(row, layer === "abc" && large ? c.toUpperCase() : c);
    if (i === 2) one(row, "", "erase", "back");
  });
  const row = bit("keys last", e), mail = kind === N.S_EMAIL_ADDRESS || kind === N.S_URL;
  bit("key turn", row, layer === "abc" ? (p.android ? "?123" : "123") : "ABC", "button").onclick = () => { layer = layer === "abc" ? "123" : "abc"; keyboard(phone()); };
  if (p.android) one(row, ","); one(row, " ", "space").setAttribute("aria-label", "Space"); if (mail && !p.android) one(row, kind === N.S_URL ? "/" : "@", "less"); if (mail || p.android) one(row, ".", "less"); one(row, "", "enter", "return");
  if (!p.android && p.bottom) bit("under", e).innerHTML = "<i></i><i></i>";
}
