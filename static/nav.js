// Getting around. Every page has the same things in the same places: the bar with the name, the language and the menu; under it one way
// back, named after where it goes; and, on a long page, a strip with its parts, which stays at the top while you read.
import { ask, cloth, h, icon, langButton, loginButton, logo, me } from "./lib.js";
import { enter } from "./desk.js";
import { recall, t } from "./i18n.js";

// Going back really goes back, to the same spot on the page before, instead of opening that page afresh and piling up steps in the browser.
// The browser hides addresses from us here (private links must not leak), so each page writes its own down for the next one to read.
const steps = window.navigation, note = () => { try { if (!steps.currentEntry.getState()) steps.updateCurrentEntry({ state: { at: location.pathname } }); } catch { /* an older browser: the links still work */ } };
note();
steps?.addEventListener?.("currententrychange", note);
const before = () => { try { return steps.entries()[steps.currentEntry.index - 1]?.getState()?.at; } catch { return null; } };
/** Leaves for the page you came from, or for `to` when this page was opened by itself. */
export const leave = (to = "/") => { before() ? history.back() : location.assign(to); };
/** After something was deleted: up to the page that held it. */
export const up = (to) => { before() === to ? history.back() : location.replace(to); };
const plainClick = (e) => !(e.metaKey || e.ctrlKey || e.shiftKey || e.button);
export const wayBack = (to, label) => h("a.back", { href: to, onclick: (e) => { if (plainClick(e) && before() === to) { e.preventDefault(); history.back(); } } }, icon("left"), h("span", {}, label));
/** For pages that can be opened from anywhere, like the login. */
export const whereFrom = () => { const from = before(); return from && from !== "/" && from !== location.pathname ? wayBack(from, t("Back")) : wayBack("/", t("Home")); };

// The browser puts you back where you were by itself only if the page is still in memory. These pages are drawn after they load, so we help.
const spot = "faisla.spot." + location.pathname;
addEventListener("pagehide", () => { try { sessionStorage.setItem(spot, scrollY); } catch { /* private window */ } });
/** Once the page is drawn: back to where you were reading, or to the part of the page the link named. */
export function settle() {
  const kind = performance.getEntriesByType("navigation")[0]?.type, y = kind === "back_forward" && +sessionStorage.getItem(spot), named = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
  if (!y && !named) return;
  const until = Date.now() + 2500, stop = new AbortController();
  for (const e of ["wheel", "touchstart", "keydown", "pointerdown"]) addEventListener(e, () => stop.abort(), { signal: stop.signal, passive: true });
  (function put() { // parts of the page are still being filled in, so hold the spot until they are
    if (stop.signal.aborted || Date.now() > until) return stop.abort();
    y ? scrollTo({ top: y, behavior: "instant" }) : named.scrollIntoView({ block: "start", behavior: "instant" });
    setTimeout(put, 120);
  })();
}

// ---------------------------------------------------------------- the bar, and the menu behind it
const PLACES = () => [["/#real", t("Real recordings")], ["/#example", t("Example society")], ["/story", t("Sit in on a meeting")]];
/** Everything Faisla has, and every register and letter this person can open. */
async function openMenu() {
  const who = await me(), here = location.pathname, kept = who.groups || [], phone = (recall("registers") || []).filter((r) => !kept.some((g) => g.token === r.token));
  const row = (to, label, cls = "") => h("li", {}, h("a" + cls, { href: to, "aria-current": to === here ? "page" : null }, label));
  const mine = [...kept, ...phone].map((g) => row("/g/" + g.token, g.name, ".red")).concat((who.letters || []).map((l) => row("/m/" + l.token, `${l.name}, ${l.group_name}`, ".blue")));
  const d = ask(h("h2", {}, t("Menu")), mine.length ? [h("h3", {}, t("Your pages")), h("ul", {}, mine)] : null,
    h("ul", {}, row("/", t("Home")), row("/story", t("Sit in on a meeting")), h("li", {}, h("button", { type: "button", onclick: enter(null) }, t("Walk into the example society"))), row("/#real", t("Real recordings"))),
    h("ul", {}, row("/new", t("Set up your group")), who.name ? null : row("/login", t("Log in"))));
  d.classList.add("menu");
  d.addEventListener("click", (e) => e.target.closest("a") && d.close());
}
const menuButton = () => h("button.menu-key", { type: "button", "aria-haspopup": "dialog", onclick: openMenu }, icon("menu"), h("span", {}, t("Menu")));
/** `site` lists the main places in the bar itself when there is room, for people who have only just arrived. */
export function bar({ site, account = true, language = langButton() } = {}) {
  const places = site && h("nav.places", { "aria-label": t("Menu") }, PLACES().map(([to, label]) => h("a", { href: to }, label)));
  const box = h("div.bar" + (site ? ".site" : ""), {}, logo(), places, h("div.row", {}, account ? loginButton() : null, language, menuButton()));
  if (site) new ResizeObserver(() => { box.classList.remove("full"); box.classList.toggle("full", places.scrollWidth > places.clientWidth + 1); }).observe(box); // longer words in some languages: then the menu takes over
  return box;
}
/** The red cloth cover every page is bound in. `back` is the way out and `right` the one gold button; `label` is the paper label pasted on it, `title` is written on the cloth itself, `edge` a meeting's own border. */
export const cover = ({ back, right, label, title, edge, slim, ...rest } = {}) => h("header.cover.cloth" + (edge ? ".edged" : "") + (slim ? ".slim" : ""), {}, bar(rest),
  back || right ? h("div.way", {}, back || h("span"), right) : null, label ? h("div.label", {}, label) : null, title ? h("div.cover-title", {}, title) : null, edge ? h("div.band", {}, cloth(edge)) : null);

// ---------------------------------------------------------------- the parts of a long page
/** Each part is [element, name]. The strip marks the part you are reading. */
export function parts(...all) {
  all = all.filter((p) => p?.[0]);
  if (all.length < 2) return null;
  let picked = null; // what was tapped stays marked until the reader moves on, even if the page is too short to bring it to the top
  const keys = all.map(([el, name]) => h("button", { type: "button", onclick: () => {
    picked = el;
    el.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    const head = el.querySelector("h1, h2, summary") || el;
    if (head.tabIndex < 0) head.tabIndex = -1;
    head.focus({ preventScroll: true });
    head.classList.remove("found"); void head.offsetWidth; head.classList.add("found");
    mark();
  } }, name));
  const row = h("div", {}, keys), strip = h("nav.parts.noprint", { "aria-label": t("Parts of this page") }, row), gone = new AbortController();
  let last;
  function mark() {
    if (last && !strip.isConnected) return gone.abort();
    const line = strip.getBoundingClientRect().bottom + innerHeight * 0.3;
    let best = 0, top = -Infinity;
    all.forEach(([el], i) => { const y = el.getBoundingClientRect().top; if (y <= line && y > top + 8) [best, top] = [i, y]; });
    const now = picked ? all.findIndex((p) => p[0] === picked) : best;
    if (last === keys[now]) return;
    last = keys[now];
    keys.forEach((k) => (k === last ? k.setAttribute("aria-current", "true") : k.removeAttribute("aria-current")));
    const a = last.getBoundingClientRect(), b = row.getBoundingClientRect();
    row.scrollLeft += a.left + a.width / 2 - b.left - b.width / 2;
  }
  addEventListener("scroll", mark, { passive: true, signal: gone.signal });
  for (const e of ["wheel", "touchmove"]) addEventListener(e, () => { picked = null; }, { passive: true, signal: gone.signal });
  requestAnimationFrame(mark);
  return strip;
}
