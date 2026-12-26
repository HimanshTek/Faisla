// The front page. It opens on the meeting itself, three languages at once, and the register rises from the floor of that room:
// what people said on the left, in the languages they said it in, and what was decided on the right. Tapping a decision marks the words
// that prove it, which is the whole idea of Faisla. Below it, the same thing done to real conversations. Someone who has logged in sees their own pages instead.
import { CONFIG, act, api, choose, cloth, drawWave, glyph, h, ink, me, part, plainCloth, playButton, show, sleep, stamp, thread, thud } from "./lib.js";
import { desk, nameBoard } from "./desk.js";
import { bar } from "./nav.js";
import { recall, t, ui, w } from "./i18n.js";

// Three moments from two real recordings (sample/real.json). The titles, stamps and doubts are what Faisla gave, mistakes included.
const REAL = [
  { of: w("Friends plan an evening"), in: w("Hindi and English"), is: "agreed", title: w("Tara pays petrol and Naina pays for momos"), note: w("The stamp is right. But the petrol also went on Naina’s slip, which the organiser has to correct."),
    means: [w("I will pay for the petrol. I will pay for the momos."), w("All right."), w("Fine then, I will pay for the petrol, and you pay for the momos."), w("Let us do that. Then tonight I will make the coffee."), w("Yes.")] },
  { of: w("The same friends, about a trip"), in: w("Hindi and English"), is: "disputed", title: w("Plan a trip to Udaipur or Ooty"), note: w("Faisla was not sure about this one, so it asks the organiser to listen and stamp it."),
    means: [w("I was thinking we should plan a trip. Let us go to Udaipur."), w("A trip to Udaipur will not happen for 1,000 a head, it is very expensive. If you want a party, have a party. You get very good deals for 1,000."), w("No, let us raise the budget and plan the Udaipur trip. Why waste time going to cafes?"), w("But we do not get leave, do we? Holidays at the office.")] },
  { of: w("People from one office"), in: w("Tamil"), is: "open", title: w("Aquarium visit plan"), note: w("The microphone was far away. Faisla nearly missed this one, so it asks the organiser to check it."),
    means: [w("Last year we made a decision, to go and see that aquarium. What is happening with it, with Mohan in charge? It just stayed there."), w("No. In our group, when we want to go somewhere, the talk about it goes on for days and days."), w("Many videos, then what time to go and which bus to take, all of that gets talked about. At the last moment one says I am not coming, then another, and in the end nobody comes and it is over."), w("This week I will come, Mohan. This week I will come. You tell us."), w("If we are going, let us go. I have no objection. Whoever is coming, let us all go."), w("We will ask who is coming and who is here this week, for sure."), w("We will certainly make a plan.")] },
];

const WHO = [["Meena", "hi"], ["Suresh", "kn"], ["Farida", "en"], ["Raman", "ta"]];
// [speaker, language, words, the decision these words prove (or null), talking over the last person?]
const SAID = [
  [0, "hi", "पिछले महीने lift चार बार बंद हुई है।"],
  [3, "en", "When it stops I cannot leave my flat."],
  [1, "kn", "ಕಂಪನಿಯವರು 18,000 ರೂಪಾಯಿ ಹೇಳಿದ್ದಾರೆ."],
  [2, "en", "Take two more quotes before we pay."],
  [0, "hi", "ठीक है, 18,000 रुपये तक। सब सहमत हैं?", 0],
  [3, "en", "Yes, agreed.", 0],
  [1, "kn", "ಹೌದು, ಒಪ್ಪಿಗೆ.", 0],
  [0, "hi", "जनवरी से maintenance 3,000 रुपये हो।", 1],
  [1, "kn", "ಇಲ್ಲ, 500 ರೂಪಾಯಿ ಜಾಸ್ತಿ ಆಯ್ತು!", 1],
  [2, "en", "Rent is already high. I don’t agree!", 1, true],
  [3, "en", "What about parking for visitors?", 2],
  [2, "en", "Next month. It is getting late.", 2],
];
const DECIDED = [
  ["agreed", w("Repairing the lift, up to ₹18,000"), w("Two more price quotes will be taken first.")],
  ["disputed", w("Raising the monthly maintenance to ₹3,000"), w("Two people objected, so it is not decided.")],
  ["open", w("Parking for visitors"), w("Put off to the next meeting.")],
];
// Three of those lines hang over the people saying them in the opening picture (static/scene/, drawn with room.js, the room of the story).
// Where each one hangs, in % of the picture: wide, wide for right-to-left readers, and tall for a phone, where the third number is how far along the slip its tip sits.
const OVERHEARD = [[7, [74, 34.5], [26.3, 34.5], [73.5, 55.8, 15]], [8, [58.5, 37.4], [10.5, 37.4], [26, 55.8, 22]], [9, [90, 37.4], [44.5, 37.4], [77, 55, 50]]];
const scene = () => {
  const rtl = document.documentElement.dir === "rtl", pic = (n) => `/static/scene/${n}.webp`;
  return h("div.backdrop", {}, h("div.scene", {},
    h("picture", {}, h("source", { media: "(max-width: 47.99rem)", srcset: pic("tall") }), h("img", { src: pic(rtl ? "wide-rtl" : "wide"), fetchpriority: "high", alt: t("A circle of plastic chairs on the parking floor of a building. Your neighbours are sitting in it.") })),
    OVERHEARD.map(([n, wide, turned, tall], i) => { const [who, l, text] = SAID[n], [x, y] = rtl ? turned : wide; return h("p.overheard", { "aria-hidden": "true", dir: "ltr", style: { "--pen": ink(who), "--i": i, "--x": x + "%", "--y": y + "%", "--tx": tall[0] + "%", "--ty": tall[1] + "%", "--tip": tall[2] + "%" } }, h("b", {}, WHO[who][0]), h("span.hand.of-" + l, { lang: l }, text)); })));
};
const HANDS = "https://fonts.googleapis.com/css2?family=Kalam:wght@400;700&family=Akaya+Kanadaka&family=Handlee&display=swap";
let opened = location.hash || performance.getEntriesByType("navigation")[0]?.type === "back_forward"; // the opening moment plays once: not when the language changes, nor when you come back

export async function home() {
  document.title = "Faisla: " + t("What your meeting decided, in everyone’s language");
  if (!document.querySelector("link[data-hands]")) document.head.append(h("link", { rel: "stylesheet", href: HANDS, "data-hands": "" }));
  const first = !opened, who = await me(), phone = recall("registers") || [];
  opened = true;
  const tongues = h("div.tongues", { role: "group", "aria-label": t("Read this page in") }, h("div", {}, CONFIG.langs.map((l) => h("button", { type: "button", lang: l.code.split("-")[0], title: l.name, "aria-pressed": String(l.code === ui), onclick: act(() => choose(l.code)) }, l.own))));
  if (who.name) return show(h("div.home-top.cloth", {}, bar({ site: true }), h("div.trim")), desk(who, phone), h("main.home", {}, nameBoard()));

  const lines = SAID.map(([who, l, text, , over], i) => h("li" + (over ? ".over" : "") + (first ? ".arrive" : ""), { style: { "--pen": ink(who), "--i": i } },
    h("span.who", {}, WHO[who][0]), h("span.hand.of-" + l, { lang: l }, h("mark", {}, text))));
  let picked = false;
  const entries = DECIDED.map(([is, title, line], i) => h("button.decided", { type: "button", "aria-pressed": "false", onclick: () => { picked = true; pick(i); thud(); } },
    stamp(is, { land: first, wait: 900 + i * 420 }), h("span.words", {}, h("strong", {}, h("mark", {}, t(title))), h("span", {}, t(line)))));
  const pick = (n) => {
    entries.forEach((b, i) => b.setAttribute("aria-pressed", String(i === n)));
    lines.forEach((li, i) => li.classList.toggle("on", SAID[i][3] === n));
  };
  // On a phone the left page has scrolled away, so the proof is repeated under the decision.
  const proof = (i) => h("ul.proof", { "aria-hidden": "true" }, SAID.filter((x) => x[3] === i).map(([who, l, text]) => h("li", { style: { "--pen": ink(who) } }, h("b", {}, WHO[who][0] + " "), h("span.hand.of-" + l, { lang: l }, text))));

  const letters = h("section.letters"), border = h("figure.border", {}, h("div.band", {}, plainCloth())), tape = h("section.real.cloth", { id: "real" });
  show(
    h("div.home-top" + (first ? ".fresh" : ""), {}, scene(), bar({ site: true, language: null }), tongues,
      h("div.pitch", {}, h("h1", {}, t("The meeting ended. Did everyone hear the same thing?")),
        h("p", {}, t("Record your society, group or parents’ meeting on a phone. Faisla separates what was agreed from what was only argued about, then tells each person in their own language.")),
        h("div.row", {}, h("a.btn.gold", { href: "/new" }, t("Set up your group")), h("a.btn.ghost", { href: "/story" }, t("Sit in on a meeting"))))),
    phone.length ? desk({}, phone) : null,
    h("main.home", {},
      h("section.record", { id: "record" }, h("div.spread", {},
        h("section.page.left", {}, h("h2", {}, t("What was said")), h("ul.spoken", {}, lines)),
        h("section.page.right", {}, h("h2", {}, t("What was decided")), h("div.decisions", {}, entries.map((b, i) => [b, proof(i)])))),
        h("div.caption", {}, h("h2", {}, t("The words stay with the decision")), h("p", {}, t("Tap a decision to see the words behind it.")))),
      tape, letters, border,
      h("section.returns", {},
        h("div.slips", {}, h("div.slip", {}, h("div.stub", {}, h("b", {}, part("2027-01-05", { day: "numeric" })), part("2027-01-05", { month: "short" })), h("div.slip-body", {}, h("h3", {}, t("Share the accounts in the WhatsApp group")), h("p", {}, "Meena"))),
          h("div.slip", {}, h("div.stub", {}, h("b", {}, part("2026-12-25", { day: "numeric" })), part("2026-12-25", { month: "short" })), h("div.slip-body", {}, h("h3", {}, t("Get two more price quotes for the lift")), h("p", {}, "Farida"), stamp("done")))),
        h("div.beside", {}, h("h2", {}, t("A promise stays until it is kept")), h("p", {}, t("Every job someone takes on becomes a slip. The next meeting opens with whatever is still pending, read out in your language.")))),
      nameBoard()),
    h("footer.wall", {}, h("div", {}, h("p", {}, t("For housing societies, self-help groups, parents’ meetings, unions and village meetings.")), h("a.btn.gold", { href: "/new" }, t("Set up your group")),
      h("p.small", {}, t("The people in the example society are invented. Their voices are made by AI. Only the three recordings of real conversations are of real people.")))));
  const row = tongues.firstChild, chosen = row.querySelector("[aria-pressed=true]")?.getBoundingClientRect(); // the language in use is always in sight
  if (chosen) row.scrollLeft += chosen.left + chosen.width / 2 - innerWidth / 2;
  const real = api("/sample").catch(() => ({ letters: [] }));
  real.then((s) => s.cloth && fillBorder(border, s, first));
  fillLetters(letters, real);
  fillTape(tape);
  // One opening moment: the words arrive, the three stamps come down, then the first decision shows its proof.
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  sleep(calm || !first ? 0 : 2500).then(() => picked || pick(0));
}

/** The example meeting's own border. Press play and it weaves itself again as people speak, with their words under it. */
function fillBorder(box, s, first) {
  const band = h("div.band" + (first ? ".weaving" : ""), { dir: "ltr" }, cloth(s.cloth));
  const about = h("p", {}, t("The same meeting as a woven border. Each colour is one person speaking, and the motifs along the edge are what they decided. Every meeting weaves its own."));
  const words = h("p.speaking", { hidden: true });
  let last;
  const play = playButton("/api/sample/meeting.mp3", t("Hear it being woven"), { cls: ".main", name: "Shanti Heights", stops: s.cloth.marks.map(([is, a, b], i) => ({ is, at: (a / 240) * s.seconds, to: ((b + 1) / 240) * s.seconds, title: t(DECIDED[i]?.[1] || "") })), follow: (at) => {
    band.classList.toggle("playing", at != null);
    about.hidden = at != null;
    words.hidden = at == null;
    if (at == null) return;
    band.style.setProperty("--at", (100 * at) / s.seconds + "%");
    const l = s.lines.findLast((x) => x.s <= at + 0.1);
    if (l && l !== last) words.replaceChildren(h("b", { style: { "--thread": thread(l.voice) } }, l.who), h("span", { dir: "auto" }, l.text));
    last = l;
  } });
  box.replaceChildren(band, h("figcaption", {}, play, h("div", {}, about, words)));
}

/** The letters the example meeting really produced. Pick a person and hear theirs. */
async function fillLetters(box, real) {
  const { letters } = await real;
  if (!letters.length) return box.remove();
  const paper = h("article.letter", {});
  const open = (n) => {
    const l = letters[n], wave = h("div.wave", { "aria-hidden": "true" });
    let src = l.audio, follow;
    if (l.audio) drawWave(l.audio, wave).then((x) => { src = x.url; follow = x.follow; }, () => wave.remove());
    names.forEach((b, i) => b.setAttribute("aria-pressed", String(i === n)));
    paper.replaceChildren(h("div.front", {}, h("div.to", {}, h("h3", {}, l.name), h("p", {}, "Shanti Heights")), h("div.postmark", { "aria-hidden": "true" }, part("2026-12-20", { month: "short" }, l.lang), h("b", {}, "20"), "2026")), h("div.fold"),
      h("div.inside", {}, l.audio ? h("div.voice", {}, playButton(() => src, t("Listen"), { name: l.name, follow: (s) => follow?.(s) }), h("div", {}, wave)) : null, h("p.letterText", { dir: "auto", lang: l.lang.split("-")[0] }, l.text)));
  };
  const names = letters.map((l, i) => h("button", { type: "button", "aria-pressed": "false", onclick: () => open(i) }, glyph(l.lang), h("span", {}, l.name.split(" ")[0])));
  open(3 in letters ? 3 : 0);
  box.append(h("div.beside", {}, h("h2", {}, t("Everyone gets a letter they can hear")), h("p", {}, t("Each person hears what they agreed to and what affects them. They can answer by speaking, even to say “I never agreed to that”.")),
    h("p.soft", {}, t("Whose letter would you like to open?")), h("div.addressees", { role: "group" }, names)), paper);
}

/** Real people, really talking. Play it and the words light up as they are said, then the stamp comes down. */
async function fillTape(box) {
  const tapes = await api("/sample/real").catch(() => []);
  if (!tapes.length) return box.remove();
  const page = h("article.realpage");
  const open = (n) => {
    const x = REAL[n], tape = tapes[n], native = tape.lang === ui.slice(0, 2), seal = h("div.seal", {}, stamp(x.is));
    const lines = tape.lines.map((l, i) => h("p", { style: { "--pen": ink(l.v), "--d": Math.max(0.3, l.e - l.s) + "s" } }, h("b", {}, tape.names[l.v] + " "), h("mark", { lang: tape.lang }, l.t), native ? null : h("span.means", { lang: ui.split("-")[0] }, t(x.means[i]))));
    const talk = h("div.said", { tabindex: "0", role: "group", "aria-label": t("What was said") }, lines);
    let landed = false;
    const play = playButton(`/api/sample/real/${n}.mp3`, t("Play this real recording"), { cls: ".main", name: t(x.of), follow: (at) => {
      lines.forEach((p, i) => p.classList.toggle("on", at != null && at >= tape.lines[i].s - 0.05));
      const now = at == null ? -1 : tape.lines.findLastIndex((l) => l.s <= at);
      if (now >= 0) talk.scrollTop = lines[now].offsetTop - talk.clientHeight / 3;
      const done = at != null && at >= tape.lines.at(-1).s;
      if (done && !landed) { seal.replaceChildren(stamp(x.is, { land: true })); thud(); }
      seal.classList.toggle("waiting", at != null && !done);
      landed = done;
    } });
    tabs.forEach((b, i) => b.setAttribute("aria-pressed", String(i === n)));
    page.replaceChildren(talk, h("div.verdict", {}, seal, h("div", {}, h("h3", {}, t(x.title)), h("p.small", {}, t(x.note)))), h("div.row", {}, play));
  };
  const tabs = REAL.map((x, i) => h("button", { type: "button", "aria-pressed": "false", onclick: () => open(i) }, h("strong", {}, t(x.of)), h("span", {}, t(x.in))));
  open(0);
  box.replaceChildren(h("div.trim"), h("div.real-in", {}, h("h2", {}, t("Tried on real conversations")), h("div.spines", { role: "group", "aria-label": t("Tried on real conversations") }, tabs), page,
    h("p.credit", {}, t("Two real talks of 15 minutes each, shortened here. Faisla took under two minutes for each. The Hindi speakers’ names are made up. Recordings: {source}.", { source: "Indic DiarBench by Sarvam AI, CC BY 4.0" }), " ", h("a", { href: "https://huggingface.co/datasets/sarvamai/indic-diarbench", target: "_blank", rel: "noopener" }, t("See the source")))), h("div.trim"));
}
