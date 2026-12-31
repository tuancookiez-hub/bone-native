"use strict";
// On the web site, where no `bone dev` runs: this answers what tools/browser.py answers on a developer's computer. tools/site.py puts it before the scripts
// of tools/live and writes `SITE` above it. The app is named in the address: index.html?tour
{
  const app = Object.hasOwn(SITE.apps, location.search.slice(1)) ? location.search.slice(1) : "hello";
  const real = window.fetch.bind(window), says = it => new Response(JSON.stringify(it), { headers: { "Content-Type": "application/json" } });
  window.fetch = (what, how) => {
    const name = String(what).split("?")[0];
    if (name === "app.wasm") return real(app + ".wasm");
    // There is one version of the code and never a newer one, so the second question stays open.
    if (name === "turn") return what === "turn?1" ? new Promise(() => {}) : Promise.resolve(says({ app: SITE.apps[app], turn: 1, ready: true, wrong: "" }));
    if (name === "http") return Promise.resolve(says({ ok: false, status: 0, body: "" }));
    if (name === "systems") return Promise.resolve(says(SITE.systems));
    if (name === "fits") return Promise.resolve(says({ wrong: "On this page only the screens are tried. On your computer the check also compiles the app for iPhone and Android" }));
    return real(what, how);
  };
  // The tour shows a picture of this repository. The site has that one itself, so nothing has to be fetched from elsewhere.
  const src = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "src");
  Object.defineProperty(HTMLImageElement.prototype, "src", { ...src, set(to) { src.set.call(this, String(to).replace(/^https:\/\/raw\.githubusercontent\.com\/tuancookiez-hub\/bone-native\/main\/docs\/assets\/(?=social\.png$)/, "../")); } });
  if (parent === window) addEventListener("DOMContentLoaded", () => {
    const back = document.createElement("a");
    back.href = `../examples/${app}.html`; back.textContent = "\u2190 Bone Native"; back.id = "home-link";
    document.querySelector("header")?.prepend(back);
    const net = document.getElementById("real"), text = net?.closest("label");
    if (text) { net.disabled = true; text.replaceChildren(net, " Off on this page. The app is told that there is no internet"); }
  });
}
