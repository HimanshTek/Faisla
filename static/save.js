// A copy of a whole register in one file: every decision, job and answer, with the sound inside it. It opens in any browser, with no internet and no Faisla.
import { act, api, CONFIG, day, h, lang, toast, WORD } from "./lib.js";
import { recall, remember, t, ui, w } from "./i18n.js";

const SAID = { accept: w("said yes"), disagree: w("said no"), question: w("asked a question") };
const LOOK = `body{margin:0 auto;max-width:46rem;padding:2rem 1.2rem 4rem;font:1.05rem/1.6 "Anek Latin",system-ui,sans-serif;color:#22263a;background:#fcfcf8}h1,h2,h3{color:#1c2b80;line-height:1.2}h1{margin:0}
section{margin-top:3rem;padding-top:1rem;border-top:3px solid #a3152b}article{padding:1.2rem 0;border-top:1px solid #c9cfe2}article h3{margin:.4rem 0}ul{padding-inline-start:1.2rem}li{margin:.35rem 0}p{margin:.4rem 0}
.is{display:inline-block;padding:.1rem .6rem;border:2px solid;border-radius:5px;font-weight:700}.agreed{color:#0f6b43}.disputed{color:#b3152c}.open{color:#8a5a00;border-style:dashed}audio{display:block;margin:.4rem 0;width:min(100%,24rem);height:2.4rem}
.means{display:block}.soft{color:#5b617a;font-size:.95rem}summary{cursor:pointer;color:#1c2b80;font-weight:600}@media print{audio{display:none}}`;

const inside = (url) => fetch(url).then((r) => (r.ok ? r.blob() : null)).then((b) => b && new Promise((ok) => { const f = new FileReader(); f.onload = () => ok(f.result); f.onerror = () => ok(null); f.readAsDataURL(b); })).catch(() => null);

async function page(token, g) {
  const base = "/g/" + token, q = "?lang=" + ui, sounds = [];
  const sound = (url) => { const box = h("div"); sounds.push(async () => { const src = await inside("/api" + base + url); if (src) box.append(h("audio", { controls: true, preload: "none", src })); }); return box; };
  const line = (l, means) => h("p", { dir: "auto" }, l.who ? h("b", {}, l.who + ": ") : null, l.text ?? l.t, means[l.text ?? l.t] ? h("span.soft.means", { dir: "auto" }, means[l.text ?? l.t]) : null);
  const parts = [];
  for (const x of g.meetings.filter((m) => ["review", "ready"].includes(m.status))) {
    const m = await api(`${base}/meetings/${x.id}${q}`), { means } = await api(`${base}/meetings/${x.id}/quotes${q}`, { method: "POST" }).catch(() => ({ means: {} }));
    const answered = (p) => h("ul", {}, g.members.map((b) => { const s = p.signs.find((y) => y.member_id === b.id && !y.old); return h("li", {}, h("b", {}, b.name), " ", s ? t(SAID[s.intent]) : t("no answer yet"), s?.said ? h("span", { dir: "auto" }, ` “${s.said}”`) : null, s?.voice ? sound(`/sign/${s.id}.mp3`) : null); }));
    parts.push(h("section", {}, h("h2", {}, m.title), h("p.soft", {}, day(m.held_on)), m.summary ? h("p", {}, m.summary) : null,
      m.points.map((p) => h("article", {}, h("span.is." + p.status, {}, t(WORD[p.status])), p.status === "agreed" && m.source !== "page" ? h("span.soft", {}, " ", p.tally?.yes && !(p.tally.no + p.tally.ask + p.tally.left) ? t("everyone said yes") : t("in the meeting")) : null, h("h3", {}, p.title), p.detail ? h("p", {}, p.detail) : null, p.lost?.length ? [h("p.soft", {}, t("{n} did not understand", { n: new Set(p.lost.map((l) => l.who)).size })), p.lost.map((l) => line(l, means))] : null, m.has_audio && p.quote.length ? sound(`/clip/point/${p.id}.mp3`) : null, p.quote.map((l) => line(l, means)), m.source === "page" ? null : answered(p))),
      m.promises.length ? h("article", {}, h("h3", {}, t("Who will do what")), h("ul", {}, m.promises.map((p) => h("li", {}, h("b", {}, p.who || t("Nobody yet")), ": ", p.task, p.due_date ? `, ${day(p.due_date)}` : p.due ? `, ${p.due}` : "", " (", p.status === "done" ? t("done") : t("still pending"), ")")))) : null,
      m.lines.length ? h("details", {}, h("summary", {}, m.source === "page" ? t("What the page says") : t("Everything that was said")), m.lines.filter((l) => l.t).map((l) => line(l, {}))) : null));
  }
  const three = async () => { while (sounds.length) await sounds.shift()(); };
  await Promise.all([three(), three(), three()]);
  const now = new Date().toISOString().slice(0, 10), rtl = document.documentElement.dir;
  const body = h("body", {}, h("h1", {}, g.name), h("p", {}, t("Register of meetings"), ". ", t("Saved on {date}", { date: day(now) })), h("p.soft", {}, t("Keep this file private. It has people’s names, words and voices.")),
    h("p", {}, g.members.map((b) => `${b.name} (${lang(b.lang).own})`).join(", ")), parts);
  const title = h("title", {}, `${g.name}, ${t("Register of meetings")}`);
  return new Blob([`<!doctype html><html lang="${ui.split("-")[0]}" dir="${rtl || "ltr"}"><meta charset="utf-8"><meta name="viewport" content="width=device-width">${title.outerHTML}<style>${LOOK}</style>${body.outerHTML}</html>`], { type: "text/html" });
}

/** Puts the register into one file and hands it to the browser to keep. */
export const saveCopy = (token) => act(async (e) => {
  const b = e?.currentTarget, was = b?.textContent;
  if (b) { b.disabled = true; b.textContent = t("Collecting the register…"); }
  try {
    const g = await api("/g/" + token + "?lang=" + ui), file = URL.createObjectURL(await page(token, g));
    const a = h("a", { href: file, download: `${g.name.replace(/[\\/:*?"<>|]+/g, " ").trim()}, ${new Date().toISOString().slice(0, 10)}.html` });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(file), 60000);
    remember("saved", { ...recall("saved"), [token]: Date.now() });
    document.querySelectorAll(".save-note").forEach((n) => n.remove());
    toast(t("Saved on this phone or computer. Look in your downloads."));
  } finally { if (b) { b.disabled = false; b.textContent = was; } }
});

/** On a site that forgets, the organiser is told so where the register is, until they have saved a copy. */
export const saveNote = (token, g) => (!CONFIG.forgets || g.example || !g.meetings.some((m) => m.status === "ready") || Date.now() - (recall("saved")?.[token] || 0) < 12 * 3600e3 ? null
  : h("div.note.noprint.row.save-note", {}, h("p", {}, h("strong", {}, t("This free site does not keep groups for long.")), " ", t("Save a copy after each meeting. It holds the decisions, the jobs and everyone’s answers, with the sound.")), h("button.main", { type: "button", onclick: saveCopy(token) }, t("Save a copy"))));
