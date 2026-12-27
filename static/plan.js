// The next meeting. A Sarvam agent reads the register by itself and puts what is still open in order: what to ask, why it is not settled, and
// what has to be ready first. The organiser sees where each line comes from, leaves out what they like, and sends the rest.
import { api, copy, day, h, mini, playButton, today } from "./lib.js";
import { t, ui, w } from "./i18n.js";

const DOING = { open_matters: w("Listing what is still open"), unfinished_jobs: w("Checking the jobs that are not done"), read_matter: w("Reading what people said about: {title}"), search_register: w("Looking through older meetings"), check: w("Checking every line against the register") };
/** Used when the agent's own words did not pass the check, and when there was no agent. */
const PLAIN = { disputed: w("Some people objected to this. What would everyone accept?"), open: w("This was put off. Can the group settle it now?"), lost: w("One person or more did not understand this. Explain it again, then ask."), agreed: w("This was agreed in the meeting, but someone has said no since. Ask again.") };

export function nextMeeting(token, g, { top, button }) {
  const base = "/g/" + token, box = h("div.next-box", { "aria-live": "polite" }), out = new Set();
  const read = () => api(`${base}/plan?lang=${ui}`);
  const begin = async () => { out.clear(); await api(base + "/plan", { method: "POST" }); await follow(); };
  const start = (label, cls = ".main") => button(cls, label, async (e) => {
    const b = e.currentTarget;
    b.disabled = true;
    try { await begin(); } catch (x) { box.append(h("p.flag", { role: "alert" }, x.message)); b.disabled = false; }
  });
  async function follow() {
    let shown = 0;
    const list = h("ul.steps.working-on");
    box.replaceChildren(h("p.soft", {}, t("The agent is going through your register. This takes about half a minute.")), list);
    for (let wrong = 0; box.isConnected || !shown;) {
      let p;
      try { p = await read(); wrong = 0; } catch (e) { if (++wrong > 5) { box.replaceChildren(h("p.flag", {}, e.message), start(t("Try again"))); return; } }
      if (p && p.status !== "working") return draw(p);
      for (const s of p?.steps.slice(shown) || []) { list.lastChild?.classList.add("did"); list.append(h("li", {}, t(DOING[s.did] || DOING.search_register, { title: s.about }))); shown++; }
      await new Promise((r) => setTimeout(r, 1200));
    }
  }
  const due = (n) => (n.due_date ? day(n.due_date) : n.title.toLowerCase().includes(n.due.toLowerCase()) ? "" : n.due); // "at the next meeting" is often in the job itself
  const need = (n) => h("li" + (n.kind === "promise" && n.status === "pending" && n.due_date && n.due_date < today() ? ".late" : ""), {}, n.kind === "promise"
    ? [h("strong", {}, n.who || t("Nobody yet")), " ", n.title, due(n) ? h("span", {}, due(n)) : null]
    : [mini(n.status), " ", h("a", { href: `/g/${token}/meeting/${n.meeting_id}#p${n.id}` }, n.title), h("span", {}, day(n.held_on))]);
  const asks = (x) => x.ask || t(PLAIN[x.why] || PLAIN.open);
  function draw(p) {
    if (p.status === "none") {
      box.replaceChildren(p.open ? h("div.stack", {}, h("p.lede", {}, t("{n} matters are not settled. An agent can read what people said about them, look through older meetings, and suggest what to ask next and in which order.", { n: p.open })), h("div.row", {}, start(t("Prepare the next meeting"))))
        : h("p.big-words", {}, t("Everything is settled. When a matter is disputed or left open, it waits here for the next meeting.")));
      return;
    }
    const items = p.items.filter((x) => !out.has(x.id));
    const words = () => [`*${t("Next meeting")}: ${g.name}*`, ...items.map((x, i) => [`${i + 1}. ${x.ask ? x.ask : `${x.title}. ${asks(x)}`}`, ...x.needs.map((n) => `   ${t("Needed first")}: ${[n.who, n.title].filter(Boolean).join(", ")}${due(n) ? ` (${due(n)})` : ""}`)].join("\n"))].join("\n\n");
    const row = (x) => h("li", {}, h("div.entry", {}, h("h3", { dir: "auto" }, asks(x)),
      h("p.about", {}, mini(x.status), h("span", {}, h("a", { href: `/g/${token}/meeting/${x.meeting_id}#p${x.id}` }, x.title), h("span.soft", {}, day(x.held_on)))),
      x.because ? h("p", { dir: "auto" }, x.because) : null,
      x.needs.length ? h("div.needed", {}, h("h4", {}, t("Needed first")), h("ul", {}, x.needs.map(need))) : null,
      h("div.row.noprint", {}, x.has_audio ? playButton(`/api${base}/clip/point/${x.id}.mp3`, t("Hear the moment"), { cls: ".plain", name: x.title }) : null,
        items.length > 1 ? button(".plain", t("Leave this out"), () => { out.add(x.id); draw(p); }, { "aria-label": `${t("Leave this out")}: ${x.title}` }) : null)));
    box.replaceChildren(...[p.old ? h("div.changed-since", {}, h("p", {}, t("The register has changed since this was prepared.")), start(t("Prepare it again"), "")) : null,
      p.status === "record" ? h("p.soft", {}, t("The agent could not finish, so this list is straight from the register.")) : null,
      h("ol.agenda", {}, items.map(row)),
      h("div.row.noprint", {}, h("a.btn.main", { href: "https://wa.me/?text=" + encodeURIComponent(words()), target: "_blank", rel: "noopener" }, t("Send on WhatsApp")), button("", t("Copy"), () => copy(words())), p.old ? null : start(t("Prepare it again"), ".plain")),
      h("p.soft.small", {}, t("The agent only reads. It suggests an order and a question. The group decides."))].filter(Boolean));
  }
  const first = () => read().then((p) => (p.status === "working" ? follow() : draw(p)), (e) => box.replaceChildren(h("p.flag", {}, e.message)));
  first();
  return h("div", {}, top(t("Next meeting")), box);
}
