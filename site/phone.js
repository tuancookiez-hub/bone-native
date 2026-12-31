"use strict";
// The phones in a page of the site, one or more. Each is the page with one phone of `bone dev --browser` (tools/live/browser.js) in a frame, and this file takes the
// place of tools/live/wall.js around it: it says which phone it is, brings the code, and hears what the app asks of the phone.

const EDGE = 24;                                 // what that page leaves free around the phone, 12 on each side
const stands = [], of = w => stands.find(s => s.frame.contentWindow === w);
const quiet = matchMedia("(prefers-color-scheme: dark)");
const dark = () => (document.documentElement.dataset.look || (quiet.matches ? "dark" : "light")) === "dark";
const ASKED = { haptics: "a small knock in the hand", blip: "a small sound", sound: "sound", share: "the sheet for sharing", clipboard: "to copy a text", linking: "to open a link", notify: "a notification", alarm: "an alarm", http: "something from the internet, which is off here", screen: "to change the screen", storage: "" };

// tools/site.py compares these names with what browser.js calls.
window.wall = {
  zoom: w => of(w).k,
  settings: w => of(w).look,
  trial: () => false,
  here(w, it) {
    const s = of(w);
    s.it = it; paint(s);
    s.code.then(code => it.load(true, code)).then(() => s.box.classList.add("on")).catch(error => { it.tellWrong("The app does not load: " + error.message); s.box.classList.add("on"); });
  },
  lead() {},
  leads: () => true,
  pass() {},
  real: () => true,
  fetch: () => Promise.resolve({ ok: false, status: 0, body: "" }),
  note(w, module, method) {
    const what = ASKED[module] ?? (["alert", "menu", "moves", "statusbar", "console", "reader", "pic", "hold"].includes(module) ? "" : `${module}.${method}`);
    if (what) of(w).asks.textContent = "The app asked the phone " + (what.startsWith("to ") ? what : "for " + what) + ".";
  },
  // What only a phone can do is answered with no.
  wait(w, token) { setTimeout(() => of(w)?.it.reply(token, false, 0, ""), 30); },
  dropped() {},
};

/** The frame takes the look of the page, or the browser would put a white sheet behind it. */
function paint(s) {
  const page = s.frame.contentDocument?.documentElement, look = dark() ? "dark" : "light";
  if (page) page.style.colorScheme = look;
  s.frame.style.colorScheme = look;
}

/** As large as the page allows. On a small screen something is left at the sides, where a finger can move the page itself. */
function fit(s) {
  const p = phoneOf(s.look.phone), small = innerWidth < 760, wide = s.glass.clientWidth, high = innerHeight * (small ? 0.74 : 0.8);
  s.k = Math.max(0.42, Math.min(+s.box.dataset.most || 1, (wide - (small ? 72 : EDGE)) / p.w, (high - EDGE) / p.h));
  s.frame.style.width = p.w * s.k + EDGE + "px"; s.frame.style.height = p.h * s.k + EDGE + "px";
}

function wear(s, more) { Object.assign(s.look, more); fit(s); paint(s); s.it?.wear({ ...s.look }); }

function begin(box) {
  const glass = box.querySelector(".glass"), frame = document.createElement("iframe"), app = box.dataset.app, asks = box.querySelector(".asks"), hint = asks.textContent;
  const s = { box, glass, frame, asks, it: null, k: 1, look: { phone: "iphone-17", dark: dark(), letters: 1, tongue: "", turned: false, keys: true } };
  stands.push(s);
  s.code = fetch(new URL(app + ".wasm", new URL(box.dataset.src, location.href))).then(r => { if (!r.ok) throw new Error("the server says " + r.status); return r.arrayBuffer(); }).then(b => WebAssembly.compile(b));
  s.code.catch(() => {});
  frame.title = box.getAttribute("aria-label");
  frame.src = box.dataset.src + "#inside";
  fit(s);
  glass.replaceChildren(frame);
  const keys = box.querySelector(".keys"), press = (e, on) => e.setAttribute("aria-pressed", on);
  keys.hidden = false;
  for (const b of keys.querySelectorAll("[data-phone]")) b.onclick = () => { for (const o of keys.querySelectorAll("[data-phone]")) press(o, o === b); wear(s, { phone: b.dataset.phone }); };
  const large = keys.querySelector("[data-large]");
  large.onclick = () => { const on = s.look.letters === 1; press(large, on); wear(s, { letters: on ? 1.6 : 1 }); };
  keys.querySelector("[data-fresh]").onclick = () => { asks.textContent = hint; s.code.then(code => s.it?.load(true, code)); };
}

let width = innerWidth;
// A phone's browser says "resize" whenever its bar comes and goes, and then nothing should jump.
addEventListener("resize", () => { if (innerWidth === width && innerWidth < 760) return; width = innerWidth; for (const s of stands) { fit(s); s.it?.frame(); } });
const turn = () => { for (const s of stands) wear(s, { dark: dark() }); };
addEventListener("look", turn);
quiet.addEventListener("change", turn);

// A phone further down waits until somebody comes near it.
const near = new IntersectionObserver(seen => { for (const e of seen) if (e.isIntersecting) { near.unobserve(e.target); begin(e.target); } }, { rootMargin: "500px" });
for (const box of document.querySelectorAll(".phone")) near.observe(box);
