// Getting around. Everything after the front page is one bound register: the cloth spine stays where it is and holds the way back, the name,
// the index and the language; the page beside it turns. On a phone the spine lies along the top and the index along the bottom.
import { ask, halt, h, hush, icon, langButton, loginButton, logo, me, prime, toast } from "./lib.js";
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
const spot = () => "faisla.spot." + location.pathname;
addEventListener("pagehide", () => { try { sessionStorage.setItem(spot(), scrollY); } catch { /* private window */ } });
/** Once the page is drawn: back to where you were reading, or to the part of the page the link named. */
export function settle() {
  const kind = performance.getEntriesByType("navigation")[0]?.type, y = kind === "back_forward" && +sessionStorage.getItem(spot()), named = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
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
const PLACES = () => [["/#ward", t("Ward meeting")], ["/#real", t("Real recordings")], ["/#example", t("Example society")], ["/story", t("Sit in on a meeting")]];
/** Everything Faisla has, and every register and letter this person can open. */
async function openMenu() {
  const who = await me(), here = location.pathname, kept = who.groups || [], phone = (recall("registers") || []).filter((r) => !kept.some((g) => g.token === r.token));
  const row = (to, label, cls = "") => h("li", {}, h("a" + cls, { href: to, "aria-current": to === here ? "page" : null }, label));
  const mine = [...kept, ...phone].map((g) => row("/g/" + g.token, g.name, ".red")).concat((who.letters || []).map((l) => row("/m/" + l.token, `${l.name}, ${l.group_name}`, ".blue")));
  const d = ask(h("h2", {}, t("Menu")), mine.length ? [h("h3", {}, t("Your pages")), h("ul", {}, mine)] : null,
    h("ul", {}, row("/", t("Home")), row("/story", t("Sit in on a meeting")), h("li", {}, h("button", { type: "button", onclick: enter(null) }, t("Walk into the example society"))), row("/#ward", t("Ward meeting")), row("/#real", t("Real recordings"))),
    h("ul", {}, row("/new", t("Set up your group")), who.name ? null : row("/login", t("Log in"))));
  d.classList.add("menu");
  d.addEventListener("click", (e) => e.target.closest("a") && d.close());
}
const menuButton = () => h("button.menu-key", { type: "button", "aria-haspopup": "dialog", onclick: openMenu }, icon("menu"), h("span", {}, t("Menu")));
/** `site` lists the main places in the bar itself when there is room, for people who have only just arrived. */
export function bar({ site, account = true, language = langButton(), start } = {}) {
  const places = site && h("nav.places", { "aria-label": t("Menu") }, PLACES().map(([to, label]) => h("a", { href: to }, label)));
  const box = h("div.bar" + (site ? ".site" : ""), {}, logo(), places, start ? h("a.btn.gold.start", { href: "/new" }, t("Set up your group")) : null, h("div.row", {}, account ? loginButton() : null, language, menuButton()));
  if (site) new ResizeObserver(() => { box.classList.remove("full"); box.classList.toggle("full", places.scrollWidth > places.clientWidth + 1); }).observe(box); // longer words in some languages: then the menu takes over
  return box;
}

// ---------------------------------------------------------------- turning a page
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
/** Runs `change` and shows it as a leaf turning over the spine: "on" to a later page, "back" to an earlier one. Without support, or for people who asked for less movement, it just changes. */
export async function turn(change, way = "on") {
  const root = document.documentElement;
  if (!document.startViewTransition || calm() || document.hidden) return change();
  root.dataset.turn = way;
  const eye = () => { const page = document.querySelector(".page"); if (page) root.style.setProperty("--eye", innerHeight / 2 - page.getBoundingClientRect().top + "px"); }; // the leaf turns around the middle of the screen, however long it is
  eye();
  const move = document.startViewTransition(async () => { await change(); eye(); });
  move.finished.catch(() => {}).finally(() => { if (root.dataset.turn === way) delete root.dataset.turn; });
  move.ready.catch(() => {}); // the browser may skip the show, never the change
  await move.updateCallbackDone;
}

let current = null, last = {}; // the register that is open now, and the part it was open at, so that drawing it again does not close it
/** Opens one part of it, then runs `then`. */
export const openPart = (id, then) => current?.(id, then);
addEventListener("hashchange", () => { const id = location.hash.slice(1); if (id && id !== last.id) current?.(id); }); // an address typed or pasted while the register is open
/** The bound register. `back` is the way out, `label` the paper pasted on the cloth. `views` are its parts, {id, name, icon, body, count, key}: one is open at a time.
    `key` marks the one gold button. `over` lies above every part. With no views, `body` is the page. */
export function book({ back, label, views = [], over, body, foot, kind = "", account = true, language = langButton() } = {}) {
  views = views.filter((v) => v?.body);
  const page = h("main.page", {}, over || null), marker = h("i.marker", { "aria-hidden": "true" });
  for (const v of views) { v.box = h("section.view.of-" + v.id, { "data-view": v.id }, v.body); page.append(v.box); }
  const want = decodeURIComponent(location.hash.slice(1));
  let at = want && views.find((v) => v.id === want) || (last.path === location.pathname && views.find((v) => v.id === last.id)) || want && views.find((v) => v.box.querySelector("#" + CSS.escape(want))) || views.find((v) => v.first) || views[0];
  const put = (v) => {
    at = v;
    for (const x of views) { const on = x === v; x.box.classList.toggle("on", on); x.link.toggleAttribute("aria-current", on); if (on) { x.link.setAttribute("aria-current", "page"); x.link.prepend(marker); } }
    page.dataset.open = v.id;
    last = { path: location.pathname, id: v.id };
  };
  const go = async (id, then) => {
    const v = views.find((x) => x.id === id);
    if (!v) return;
    if (v !== at) {
      const way = views.indexOf(v) > views.indexOf(at) ? "on" : "back";
      await turn(() => { put(v); history.replaceState(history.state, "", "#" + id); scrollTo(0, 0); }, way);
      if (!then) { const head = v.box.querySelector("h1, h2"); if (head) { head.tabIndex = -1; head.focus({ preventScroll: true }); } }
    } else if (!then) scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" });
    then?.();
  };
  for (const v of views) v.link = h("a" + (v.key ? ".key-tab" : ""), { href: "#" + v.id, onclick: (e) => { if (plainClick(e)) { e.preventDefault(); go(v.id); } } }, icon(v.icon), h("span", {}, v.name), v.count ? h("b.count", {}, v.count) : null);
  if (foot) page.append(h("footer.page-foot.noprint", {}, foot));
  if (at) put(at);
  else page.lastChild?.matches?.(".page-foot") ? page.lastChild.before(...[body].flat(9).filter(Boolean)) : page.append(...[body].flat(9).filter(Boolean));
  current = at ? go : null;
  return h("div.book" + kind + (at ? "" : ".single"), {}, h("header.spine", {}, h("div.spine-head", {}, logo(), back), h("div.pasted", {}, label),
    at ? h("nav.index.noprint", { "aria-label": t("Parts of this page") }, views.map((v) => v.link)) : h("span.index"),
    h("div.spine-foot", {}, language, account ? loginButton() : null, menuButton())), page);
}

// ---------------------------------------------------------------- going from page to page without starting over
const NEEDS = (path, q) => { const [, kind, token, sub, id] = path.split("/"); return kind === "g" ? [`/g/${token}${q}`, ...(sub === "meeting" ? [`/g/${token}/meetings/${id}${q}`] : [])] : kind === "m" ? ["/m/" + token] : []; };
/** Fetches what a page needs before it is opened. */
export const gather = (path, q) => Promise.all(NEEDS(path, q).map(prime));
/** Links between our own pages fetch what the next page needs, then turn to it. Older browsers load the page, as before. The room of the story always loads by itself. */
export function travel(open, query) {
  steps?.addEventListener?.("navigate", (e) => {
    const to = new URL(e.destination.url);
    if (!e.canIntercept || e.hashChange || e.downloadRequest != null || e.formData || e.navigationType === "reload" || to.pathname === location.pathname || [to.pathname, location.pathname].some((p) => p.startsWith("/story"))) return;
    if (document.querySelector(".recorder[data-busy], form[data-busy] .heard")) { // an unsent recording: the browser asks first, or we hold the page
      if (e.navigationType === "traverse" && e.cancelable) { e.preventDefault(); toast(t("Finish or send what you have started here first.")); }
      return;
    }
    const way = e.navigationType === "traverse" && e.destination.index < steps.currentEntry.index ? "back" : "on";
    e.intercept({ handler: async () => {
      halt(); hush();
      document.querySelectorAll("dialog").forEach((d) => d.close());
      document.documentElement.classList.add("fetching");
      try { await gather(to.pathname, query()); } finally { document.documentElement.classList.remove("fetching"); }
      if (e.signal.aborted) return;
      await turn(async () => { await open(); try { e.scroll(); } catch { /* already scrolled */ } }, way);
    } });
  });
}
