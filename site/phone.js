"use strict";
// One phone in a page of the site. The phone is the page with one phone of `bone dev --browser` (tools/live/browser.js) in a frame, and this file takes the
// place of tools/live/wall.js around it: it says which phone it is, brings the code, and hears what the app asks of the phone.

const EDGE = 24;                                 // what that page leaves free around the phone, 12 on each side
let stand = null;
const quiet = matchMedia("(prefers-color-scheme: dark)");
const dark = () => (document.documentElement.dataset.look || (quiet.matches ? "dark" : "light")) === "dark";
const ASKED = { haptics: "a small knock in the hand", blip: "a small sound", sound: "sound", share: "the sheet for sharing", clipboard: "to copy a text", linking: "to open a link", notify: "a notification", alarm: "an alarm", http: "something from the internet, which is off here", screen: "to change the screen", storage: "" };

// tools/site.py compares these names with what browser.js calls.
window.wall = {
  zoom: () => stand.k,
  settings: () => stand.look,
  trial: () => false,
  here(w, it) { stand.it = it; paint(); stand.code.then(code => it.load(true, code)).then(() => stand.box.classList.add("on")).catch(error => it.tellWrong("The app does not load: " + error.message)); },
  lead() {},
  leads: () => true,
  pass() {},
  real: () => true,
  fetch: () => Promise.resolve({ ok: false, status: 0, body: "" }),
  note(w, module, method) {
    const what = ASKED[module] ?? (["alert", "menu", "moves", "statusbar", "console", "reader", "pic", "hold"].includes(module) ? "" : `${module}.${method}`);
    if (what) stand.asks.textContent = "The app asked the phone for " + what.replace(/^to /, "a way to ") + ".";
  },
  // What only a phone can do is answered with no.
  wait(w, token) { setTimeout(() => stand.it.reply(token, false, 0, ""), 30); },
  dropped() {},
};

/** The frame takes the look of the page, or the browser would put a white sheet behind it. */
function paint() {
  const page = stand.frame.contentDocument?.documentElement, look = dark() ? "dark" : "light";
  if (page) page.style.colorScheme = look;
  stand.frame.style.colorScheme = look;
}

/** As large as the page allows. On a small screen something is left at the sides, where a finger can move the page itself. */
function fit() {
  const p = phoneOf(stand.look.phone), wide = stand.glass.clientWidth, high = innerHeight * (innerWidth < 760 ? 0.74 : 0.8);
  stand.k = Math.max(0.42, Math.min(1, (wide - EDGE) / p.w, (high - EDGE) / p.h, innerWidth < 760 ? (wide - 72) / p.w : 1));
  stand.frame.style.width = p.w * stand.k + EDGE + "px"; stand.frame.style.height = p.h * stand.k + EDGE + "px";
}

function wear(more) { Object.assign(stand.look, more); fit(); paint(); stand.it?.wear({ ...stand.look }); }

function begin(box) {
  const glass = box.querySelector(".glass"), frame = document.createElement("iframe"), app = box.dataset.app;
  stand = { box, glass, frame, asks: box.querySelector(".asks"), it: null, k: 1, look: { phone: "iphone-17", dark: dark(), letters: 1, tongue: "", turned: false, keys: true } };
  const file = fetch(new URL(app + ".wasm", new URL(box.dataset.src, location.href)));
  // Some servers do not say that the file is a module. Then it is compiled after it has come.
  stand.code = file.then(r => { if (!r.ok) throw new Error("the server says " + r.status); return r.arrayBuffer(); }).then(b => WebAssembly.compile(b));
  stand.code.catch(() => {});
  frame.title = box.getAttribute("aria-label");
  frame.src = box.dataset.src + "#inside";
  fit();
  glass.replaceChildren(frame);
  const keys = box.querySelector(".keys");
  keys.hidden = false;
  const press = (e, on) => e.setAttribute("aria-pressed", on);
  for (const b of keys.querySelectorAll("[data-phone]")) b.onclick = () => { for (const o of keys.querySelectorAll("[data-phone]")) press(o, o === b); wear({ phone: b.dataset.phone }); };
  const large = keys.querySelector("[data-large]");
  large.onclick = () => { const on = stand.look.letters === 1; press(large, on); wear({ letters: on ? 1.6 : 1 }); };
  keys.querySelector("[data-fresh]").onclick = () => { stand.asks.textContent = ""; stand.code.then(code => stand.it?.load(true, code)); };
  let wide = innerWidth;
  // A phone's browser says "resize" whenever its bar comes and goes, and then nothing should jump.
  addEventListener("resize", () => { if (innerWidth === wide && innerWidth < 760) return; wide = innerWidth; fit(); stand.it?.frame(); });
  addEventListener("look", () => wear({ dark: dark() }));
  quiet.addEventListener("change", () => wear({ dark: dark() }));
}

const box = document.querySelector(".phone");
if (box) begin(box);
