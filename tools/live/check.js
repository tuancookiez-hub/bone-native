"use strict";
// The check of `bone dev --browser`, inside each of its hidden phones: presses, types and scrolls through the app like somebody who does not know it, and looks at
// every page on the way. It uses what browser.js has. wall.js starts it, and shows what it found.

const rest = ms => new Promise(done => setTimeout(done, ms));

/** `code` is the module, for beginning anew after a stop. Returns {faults, pressed, pages, asked, whole}. */
async function tryOut(code, most, seconds) {
  const faults = new Map(), seen = new Set(), often = new Map(), pages = new Set(), end = performance.now() + seconds * 1000, way = [];
  let pressed = 0, stops = 0, whole = true;
  const p = phone(), least = p.android ? 48 : 44;
  const words = v => (v.el.getAttribute?.("aria-label") || v.el.innerText || v.el.placeholder || "").trim().replace(/\s+/g, " ").slice(0, 40);
  /** What a person would call this page: its largest words, or the upper ones of them. */
  function title() {
    let best = null;
    for (const v of views) {
      if (!v || v.kind !== N.V_TEXT || !v.f || !v.el.innerText.trim() || !shows(v)) continue;
      const b = box(v.el);
      if (b.y < 0 || b.y > p.height * 0.6 || !sees(v, b)) continue;
      const size = val(v, N.K_FONT_SIZE, 14) + (WEIGHT[val(v, N.K_FONT_WEIGHT)] >= 600 ? 1 : 0);
      if (!best || size > best[0] || size === best[0] && b.y < best[1]) best = [size, b.y, words(v)];
    }
    return best ? best[2] : "";
  }
  const fault = (level, kind, what, why) => { const key = kind + " " + what; if (!faults.has(key)) faults.set(key, { level, kind, what, why, page: name }); };
  const box = e => { const r = e.getBoundingClientRect(), o = at("root").getBoundingClientRect(), k = zoom(); return { x: (r.left - o.left) / k, y: (r.top - o.top) / k, w: r.width / k, h: r.height / k }; };
  const inside = (v, look) => { for (let e = v.el.parentNode; e && e !== at("root"); e = e.parentNode) if (e.classList?.contains("scroll") && (!look || e.classList.contains(look))) return e; return null; };
  // Something that the app has moved or turned may be on its way in or out.
  const shifted = v => { for (let e = v.el; e && e !== at("root"); e = e.parentNode) if (e.bone && (has(e.bone, N.K_TRANSFORM) || has(e.bone, N.K_TURN))) return true; return false; };
  /** How high the words are at this width. The browser's own scrollHeight counts the air of large letters too. */
  const needed = v => { const s = v.el.style, before = s.height; s.height = "auto"; const high = v.el.offsetHeight; s.height = before; return high; };
  const shows = v => { const e = v.el; return e.isConnected && e.checkVisibility?.({ opacityProperty: true, visibilityProperty: true }) !== false; };
  const hit = (v, b) => { const o = at("root").getBoundingClientRect(), k = zoom(), e = document.elementFromPoint(o.left + (b.x + b.w / 2) * k, o.top + (b.y + b.h / 2) * k); return e && v.el.contains(e) ? nearest(e) : null; };

  /** Whether these words are what one sees at their place, and not covered by another page or a sheet. */
  const sees = (v, b) => {
    const o = at("root").getBoundingClientRect(), k = zoom(), x = (Math.max(0, b.x) + Math.min(p.width, b.x + b.w)) / 2, y = b.y + b.h / 2, e = document.elementFromPoint(o.left + x * k, o.top + y * k);
    return !!e && (v.el.contains(e) || e.contains(v.el));
  };

  /** Scrolls to a view as a finger can. The browser's scrollIntoView would also push what does not scroll on a phone. */
  function bring(v) {
    for (let e = v.el.parentNode; e && e !== at("root"); e = e.parentNode) {
      if (!e.classList?.contains("scroll") || e.style.overflow === "hidden") continue;
      const r = v.el.getBoundingClientRect(), o = e.getBoundingClientRect(), k = zoom();
      if (e.classList.contains("across")) e.scrollLeft += (r.left + r.width / 2 - o.left - o.width / 2) / k; else e.scrollTop += (r.top + r.height / 2 - o.top - o.height / 2) / k;
    }
  }

  /** What can be used on this page now. What lies under a sheet, or beside the screen, cannot. */
  function usable() {
    const out = [], raw = app.call(N.BROWSER_PRESSES);
    for (let i = 0; i + 2 < raw.length; i += 3) { const v = views[raw[i]]; if (v?.el?.getBoundingClientRect) out.push([v, raw[i + 1] + " " + raw[i + 2]]); }
    for (const v of views) if (v && (FIELD.has(v.kind) || SWITCH.has(v.kind) || v.kind === N.V_SLIDER)) out.push([v, [...app.call(N.BROWSER_NAME, new Words().word(v.slot))].join(" ")]);
    return out.filter(([v]) => shows(v));
  }

  /** Waits until nothing slides any more, or a page on its way out would count as one that is outside the screen. */
  async function calm() {
    let before = "", same = 0;
    for (let n = 0; n < 16 && same < 2 && app; n++) {
      let sum = 0;
      for (const v of views) if (v?.kind === N.V_TEXT && v.f) { const r = v.el.getBoundingClientRect(); sum += r.left * 3 + r.top; }
      same = String(sum) === before ? same + 1 : 0; before = String(sum);
      await rest(60);
    }
  }

  let name = "";
  async function look() {
    await calm();
    if (!app) return;
    name = title(); pages.add(name);
    for (const v of views) {
      if (!v || v.kind !== N.V_TEXT || !v.f || !shows(v) || !v.el.innerText.trim()) continue;
      const b = box(v.el);
      if (b.w < 1 || b.h < 1 || b.y > p.height || b.y + b.h < 0 || b.x >= p.width || b.x + b.w <= 0 || !sees(v, b)) continue;
      const free = !inside(v, "across") && !shifted(v);
      if (free && (b.x < -2 || b.x + b.w > p.width + 2)) fault("bad", "outside", words(v), "a part of these words is outside the screen");
      else if (!(val(v, N.K_NUMBER_OF_LINES, 0) > 0) && needed(v) > v.f[3] + Math.max(3, lineHigh(v) * 0.25)) fault("bad", "cut", words(v), "the words do not fit into their box and are cut off");
    }
    for (const [v] of usable()) {
      const b = box(v.el), slop = val(v, N.K_HIT_SLOP, 0), over = hit(v, b);
      if (!over) continue;
      if (!inside(v)) {
        const y = b.y + b.h / 2;
        if (y < p.top - 4 && b.h < p.height / 2) fault("bad", "top", words(v) || "a button without words", "it lies below the clock or the camera, where it is hard to press");
        else if (p.bottom && y > p.height - p.bottom + 4 && b.h < p.height / 2) fault("bad", "bottom", words(v) || "a button without words", "it lies on the line at the bottom, where a finger closes the app");
      }
      const [w, h] = [b.w + 2 * slop, b.h + 2 * slop];
      if (!SWITCH.has(v.kind) && v.kind !== N.V_SLIDER && (w < 28 || h < 28)) fault("small", "small", words(v) || "a button without words", `too small for a finger. ${p.android ? "Google" : "Apple"} asks for ${least} x ${least}`);
      if (!FIELD.has(v.kind) && !words(v) && !v.el.querySelector("[aria-label]") && !v.el.parentNode.closest?.("[aria-label]") && b.h < p.height / 2) fault("small", "silent", `${SWITCH.has(v.kind) ? "a switch" : v.kind === N.V_SLIDER ? "a slider" : "a button"} at ${Math.round(b.x)}, ${Math.round(b.y)}`, "it has neither words nor a label, so a screen reader cannot say what it does");
    }
  }

  async function use(v) {
    if (FIELD.has(v.kind)) { v.el.onfocus?.(); await rest(60); if (app && views[v.slot] === v) { v.el.value = "Ada 12"; says(v, "Ada 12"); } await rest(60); if (app && views[v.slot] === v) v.el.onblur?.(); return; }
    if (SWITCH.has(v.kind)) return v.el.click();
    if (v.kind === N.V_SLIDER) { for (const x of [0, 1, 0.5]) if (app && views[v.slot] === v) { v.el.value = x; count(v, x); } return; }
    const b = box(v.el), on = hit(v, b), x = b.x + b.w / 2, y = b.y + b.h / 2;
    if (!on) return;
    moved(on, N.E_TOUCH_START, 1, 1, x, y); await rest(40);
    if (app && views[on.slot] === on) moved(on, N.E_TOUCH_END, 0, 1, x, y);
  }

  async function mend() {
    // The app has stopped. That is what the check is for, so it says after what, and goes on without that.
    const said = at("wrong").textContent.replace(/^The app stopped: /, "").split("\n")[0].replace(/^unreachable$/, "a mistake for which Blood ends a program, such as a place outside a list or a division by zero");
    fault("stop", "stop", way.length ? "after: " + way.slice(-3).join(", then ") : "at the start", "the app stopped: " + said);
    way.length = 0;
    if (++stops > 5) return false;
    await load(true, code); await rest(250);
    return !!app;
  }

  await rest(300);
  if (!app && !await mend()) return result();
  await look();
  for (;;) {
    if (performance.now() > end || pressed >= most) { whole = false; break; }
    if (!app && !await mend()) break;
    const veil = at("over").querySelector(".veil:last-child");
    if (veil) {
      const rows = [...veil.querySelectorAll("button:not(:disabled)")], next = rows.find(b => !seen.has("ask " + b.textContent)) || rows.at(-1);
      if (next) { seen.add("ask " + next.textContent); way.push(next.textContent); next.click(); pressed++; } else veil.remove();
      await rest(60); if (app) await look();
      continue;
    }
    // At most some of each list: its hundredth row does what the first one does.
    let next = null;
    const here = title();
    for (const [v, name] of usable()) {
      const about = v.el.parentNode, group = here + " " + (inside(v) ? inside(v).childNodes[0]?.bone?.slot : about?.bone?.slot);
      if (seen.has(name) || (often.get(group) || 0) >= 25) continue;
      if (!hit(v, box(v.el)) && inside(v)) bring(v);
      if (!hit(v, box(v.el))) continue;
      next = [v, name, group]; break;
    }
    if (next) {
      const [v, name, group] = next;
      seen.add(name); often.set(group, (often.get(group) || 0) + 1); way.push(words(v) || "a button without words"); pressed++;
      try { await use(v); } catch (error) { stopped(error); }
      await rest(60); if (app) await look();
    } else if (canBack) { way.push("Back"); goBack(); await rest(60); if (app) await look(); }
    else break;
  }
  return result();

  function result() { return { faults: [...faults.values()], pressed, pages: [...pages], whole }; }
}
