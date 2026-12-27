// Everything about finding your own pages again: an optional login, the desk it opens, and the example society's name board,
// where anyone can walk in as one of its people. Nobody needs a login for anything. The private links work without one.
import { CONFIG, act, api, glyph, h, me, onLang, show, sure } from "./lib.js";
import { book, whereFrom } from "./nav.js";
import { inTheirs, recall, remember, t, w } from "./i18n.js";

const button = (cls, label, onclick) => h("button" + cls, { type: "button", onclick }, label);
const post = (path, json) => api(path, { method: "POST", json });
const pending = { // a page to keep once the person has logged in. It stays in this tab only.
  set: (x) => { try { sessionStorage.setItem("faisla.keep", JSON.stringify(x)); } catch { /* private window */ } },
  take: () => { try { const x = JSON.parse(sessionStorage.getItem("faisla.keep")); sessionStorage.removeItem("faisla.keep"); return x; } catch { return null; } },
};

// ---------------------------------------------------------------- the example society, seen through each person's eyes
const PLATES = [[null, "201", "Meena", w("Runs the group")], [3, "304", "Raman", w("Gets letters in Tamil")], [1, "G", "Suresh", w("Gets letters in Kannada")], [2, "402", "Farida", w("Gets letters in English")]];
/** Opens the example as one of its people. The same copy is used each time, so what Raman answers shows up on Meena's page. */
export const enter = (n, part = "", which = "society") => act(async () => {
  const kept = which === "ward" ? "ward" : "example";
  let x = recall(kept);
  if (!x?.people || x.at < Date.now() - 2 * 864e5 || !(await api("/g/" + x.token).then(() => true, () => false))) remember(kept, (x = { ...(await api("/example?which=" + which, { method: "POST" })), at: Date.now() }));
  location.href = n == null ? "/g/" + x.token + (x.meeting ? "/meeting/" + x.meeting : "") : "/m/" + x.people[n].token + part;
});
export const nameBoard = () => h("section.names", { id: "example" }, h("div.beside", {}, h("h2", {}, t("Walk into the example society")), h("p", {}, t("Nobody has to log in. See the same meeting as the person who runs the group, then as someone who got a letter from it."))),
  h("div.plates", {}, PLATES.map(([n, flat, name, what]) => h("button.plate", { type: "button", onclick: enter(n) }, h("b", { "aria-hidden": "true" }, flat), h("span", {}, h("strong", {}, name), h("span", {}, t(what)))))));
/** On the example's own pages: whose page this is, and a door to everyone else's. It speaks to the visitor, not to the person whose page it is on. */
export function castBar(cast, here) {
  const aside = (e) => { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); location.replace(e.currentTarget.href); }; // a step to the side: going back still leaves the example
  const title = h("span", {}, t("Look at the example as")), first = h("a", { href: "/g/" + cast.organiser, "aria-current": here === cast.organiser ? "page" : null, onclick: aside }, t("The organiser"));
  const bar = h("nav.cast.noprint", { "aria-label": title.textContent }, h("div", {}, title, first,
    cast.people.map((p) => h("a", { href: "/m/" + p.token, "aria-current": here === p.token ? "page" : null, onclick: aside }, glyph(p.lang), p.name.split(" ")[0]))));
  inTheirs(CONFIG.langs.map((l) => l.code), w("Look at the example as"), w("The organiser")).then(({ code, words }) => {
    bar.lang = code.split("-")[0]; bar.dir = code === "ur-IN" ? "rtl" : "ltr";
    bar.ariaLabel = title.textContent = words[0]; first.textContent = words[1];
  });
  setTimeout(() => { const on = bar.querySelector("[aria-current]"), row = bar.firstChild; if (on) row.scrollLeft = on.offsetLeft - row.offsetLeft + on.offsetWidth + 24 - row.clientWidth; }); // on a phone the row is longer than the screen
  return bar;
}

// ---------------------------------------------------------------- keeping a page
export function keepLink(token, as_member = false) {
  const box = h("div.row");
  const draw = (x) => {
    const kept = x.name && (as_member ? x.letters : x.groups).some((y) => y.token === token);
    const set = (path) => act(async () => { await post(path, { token, as_member }); draw(await me(true)); });
    box.replaceChildren(...(!x.name ? [button("", t("Keep this page in a login"), () => { pending.set({ token, as_member, back: location.pathname }); location.href = "/login"; })]
      : kept ? [h("p.small", {}, t("This page is kept in your login, {name}.", { name: x.name })), button(".plain", t("Take it out"), set("/me/drop"))] : [button("", t("Keep this page in my login"), set("/me/keep"))]));
  };
  me().then(draw);
  return box;
}

/** A shelf of red registers and blue letters. */
export function desk(x, phone) {
  const out = act(async () => { await api("/logout", { method: "POST" }); location.reload(); });
  const known = new Set((x.groups || []).map((g) => g.token)), loose = phone.filter((r) => !known.has(r.token));
  const forget = (r) => button(".plain", t("Forget"), () => { remember("registers", phone.filter((y) => y.token !== r.token)); location.reload(); });
  const cover = (g, ...more) => h("li", {}, h("a.red-book", { href: "/g/" + g.token }, h("span", {}, h("strong", {}, g.name), g.pending != null ? h("span", {}, g.waiting ? t("A meeting needs you") : g.pending ? t("Jobs still to do: {n}", { n: g.pending }) : t("No jobs pending")) : null)), more);
  const link = h("input", { inputmode: "url", autocomplete: "off", placeholder: location.origin + "/m/…" });
  const add = act(async () => {
    const [, kind, token] = link.value.trim().match(/\/(g|m)\/([\w-]{10,60})/) || [];
    if (!kind) throw new Error(t("Paste the whole link you were sent."));
    await post("/me/keep", { token, as_member: kind === "m" });
    location.reload();
  });
  return h("section.desk", {}, h("div", {},
    h("div.head", {}, h("h1", {}, x.name ? t("Your pages, {name}", { name: x.name }) : t("Your registers on this phone")), x.name ? button("", t("Log out"), out) : null),
    h("ul.shelf", {}, (x.groups || []).map((g) => cover(g)), loose.map((r) => cover(r, h("div.row", {}, x.name ? button(".plain", t("Keep it in my login"), act(async () => { await post("/me/keep", { token: r.token }); location.reload(); })) : null, forget(r)))),
      (x.letters || []).map((l) => h("li", {}, h("a.post", { href: "/m/" + l.token }, glyph(l.lang), h("span", {}, h("strong", {}, l.name), h("span", {}, l.group_name), l.jobs ? h("span", {}, t("Jobs to do: {n}", { n: l.jobs })) : null))))),
    x.name && !x.groups.length && !x.letters.length && !loose.length ? h("p", {}, t("Nothing here yet. Set up a group, or add a page from a link you were sent.")) : null,
    x.name ? [h("form.inline", { onsubmit: add }, h("label", {}, t("Add a page from its link"), link), h("button", {}, t("Add it"))),
      h("div.row", {}, h("a.btn.main", { href: "/new" }, t("Set up your group")), button(".plain.danger", t("Delete this login"), () => sure(t("Delete this login?"), t("Only the login and this list go. The registers and letters stay, and their links still open them."), t("Delete it"), async () => { await api("/me", { method: "DELETE" }); location.href = "/"; })))] : null));
}

// ---------------------------------------------------------------- the login page
export function loginPage(fresh = false) {
  document.title = t("Log in") + ", Faisla";
  onLang(() => loginPage(fresh));
  const phone = recall("registers") || [];
  const name = h("input", { name: "username", required: true, maxlength: 40, autocomplete: "username", autocapitalize: "none", spellcheck: "false" });
  const pass = h("input", { name: "password", type: "password", required: true, maxlength: 200, minlength: fresh ? 8 : null, autocomplete: fresh ? "new-password" : "current-password" });
  const see = h("input", { type: "checkbox", onchange: () => (pass.type = see.checked ? "text" : "password") }), also = h("input", { type: "checkbox", checked: true });
  const go = act(async () => {
    await post(fresh ? "/login/new" : "/login", { name: name.value, password: pass.value });
    if (fresh && also.checked) for (const r of phone) await post("/me/keep", { token: r.token }).catch(() => {}); // a deleted group is simply left out
    const next = pending.take();
    if (next) await post("/me/keep", { token: next.token, as_member: next.as_member }).catch(() => {});
    location.replace(next?.back || "/"); // so that going back does not land on the login again
  });
  const pick = (yes, words) => h("button", { type: "button", "aria-pressed": String(fresh === yes), onclick: () => fresh !== yes && loginPage(yes) }, words);
  show(book({ kind: ".cover-open", account: false, back: whereFrom(), label: [h("h1", {}, fresh ? t("Make a login") : t("Log in")), h("p", {}, t("All your registers and letters in one place"))], body: [
    h("form", { onsubmit: go }, h("div.choice", { role: "group" }, pick(false, t("I have a login")), pick(true, t("First time here"))),
      h("label", {}, t("Name"), name), h("label", {}, t("Password"), pass), h("label.check", {}, see, t("Show the password")),
      fresh ? h("p.small", {}, t("Use 8 letters or numbers, or more. There is no email behind this, so nobody can bring back a forgotten password. Your links will still open your pages.")) : null,
      fresh && phone.length ? h("label.check", {}, also, t("Add the registers from this phone to the login: {names}", { names: phone.map((r) => r.name).join(", ") })) : null,
      h("div.row", {}, h("button.main", {}, fresh ? t("Make the login") : t("Log in")))),
    h("p.gap.noneed", {}, t("You do not need a login. It only keeps your links together, so that you can find them on any phone.")), nameBoard()] }));
}
