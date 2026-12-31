"use strict";
// Light and dark, copying code, and the search. Everything else on the site works without this file.
{
  const page = document.documentElement, system = matchMedia("(prefers-color-scheme: dark)"), button = document.getElementById("look");
  const make = (kind, text, parent) => { const e = document.createElement(kind); if (text) e.textContent = text; parent?.append(e); return e; };

  const now = () => page.dataset.look || (system.matches ? "dark" : "light");
  const label = () => { button.textContent = now() === "dark" ? "Light" : "Dark"; button.setAttribute("aria-label", `Show the page ${now() === "dark" ? "light" : "dark"}`); };
  button.hidden = false; label();
  button.onclick = () => { page.dataset.look = now() === "dark" ? "light" : "dark"; try { localStorage.setItem("bone-look", page.dataset.look); } catch { /* Only for this page then. */ } label(); dispatchEvent(new Event("look")); };
  system.addEventListener("change", label);

  for (const pre of document.querySelectorAll("pre.code")) {
    const around = make("div"), copy = make("button", "Copy");
    around.className = "copy"; pre.replaceWith(around); around.append(pre, copy);
    copy.onclick = () => navigator.clipboard?.writeText(pre.textContent).then(() => { copy.textContent = "Copied"; setTimeout(() => { copy.textContent = "Copy"; }, 1500); }, () => { copy.textContent = "Not allowed"; });
  }

  // ---------------------------------------------------------------- the search
  const open = document.getElementById("find"), up = open.dataset.up;
  let known = null, box = null, field, list, note, picked = 0;
  window.FOUND = all => { known = all.map(([to, page, head, text]) => ({ to, page, head, text, low: text.toLowerCase(), title: (page + " " + head).toLowerCase() })); show(); };

  function build() {
    box = make("dialog", "", document.body); box.id = "search"; box.setAttribute("aria-label", "Search the guide");
    field = make("input", "", box); field.type = "search"; field.placeholder = "Search the guide"; field.setAttribute("aria-label", "Search the guide"); field.autocomplete = "off"; field.spellcheck = false;
    note = make("p", "", box); note.setAttribute("role", "status");
    list = make("ul", "", box);
    field.oninput = () => { picked = 0; show(); };
    field.onkeydown = e => {
      const all = list.children;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); picked = Math.max(0, Math.min(all.length - 1, picked + (e.key === "ArrowDown" ? 1 : -1))); light(); all[picked]?.scrollIntoView({ block: "nearest" }); }
      if (e.key === "Enter") { e.preventDefault(); all[picked]?.firstChild.click(); }
    };
    box.onclick = e => { if (e.target === box || e.target.closest("a")) box.close(); };
    make("script", "", document.head).src = up + "search.js";
  }

  const light = () => [...list.children].forEach((li, i) => li.classList.toggle("on", i === picked));

  /** Every word has to be there. One in a heading counts more than one in the text, and a whole word more than a part of one. */
  function weigh(it, words) {
    let sum = 0;
    for (const w of words) {
      const head = it.title.indexOf(w), text = it.low.indexOf(w);
      if (head < 0 && text < 0) return 0;
      const edge = (s, at) => at >= 0 && !/\w/.test(s[at - 1] || " ") ? 1 : 0;
      sum += (head >= 0 ? 12 + 8 * edge(it.title, head) + (it.head ? 0 : 6) : 0) + (text >= 0 ? 2 + 2 * edge(it.low, text) + Math.min(4, it.low.split(w).length - 2) : 0);
    }
    return sum;
  }

  function show() {
    if (!box) return;
    const words = field.value.toLowerCase().split(/\s+/).filter(Boolean);
    list.replaceChildren();
    if (!words.length) { note.textContent = known ? "" : "Loading"; return; }
    if (!known) { note.textContent = "Loading"; return; }
    const hits = known.map(it => [weigh(it, words), it]).filter(h => h[0]).sort((a, b) => b[0] - a[0]);
    note.textContent = hits.length ? hits.length > 20 ? `The best 20 of ${hits.length}` : "" : "Nothing found. Try a shorter word.";
    for (const [, it] of hits.slice(0, 20)) {
      const a = make("a", "", make("li", "", list)); a.href = up + it.to;
      make("b", it.head || it.page, a); if (it.head) make("small", it.page, a);
      const at = Math.max(0, words.map(w => it.low.indexOf(w)).find(n => n >= 0) ?? 0), from = at < 50 ? 0 : it.text.indexOf(" ", at - 45) + 1, piece = it.text.slice(from, from + 130);
      const line = make("span", from ? "... " : "", a);
      for (const part of piece.split(new RegExp(`(${words.map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "i"))) if (words.includes(part.toLowerCase())) make("mark", part, line); else line.append(part);
    }
    light();
  }

  const search = () => { if (!box) build(); if (!box.open) box.showModal(); field.focus(); field.select(); };
  open.hidden = false; open.onclick = search;
  addEventListener("keydown", e => { if ((e.key === "/" || e.key === "k" && (e.ctrlKey || e.metaKey)) && !e.target.closest?.("input, textarea, select")) { e.preventDefault(); search(); } });
}
