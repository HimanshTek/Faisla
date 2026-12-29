// The front page, in the order someone would ask: what is this, why would I need it, what do I get, what does my neighbour get, does it work on real people, can I try.
// It opens on the whole idea at once (sign.js): a yes only counts if you understood the question. Someone who has logged in sees their own pages instead.
import { api, brand, drawWave, glyph, h, ink, me, part, playButton, scribble, show, stamp, svg, thud, verdict } from "./lib.js";
import { facts } from "./facts.js";
import { desk, enter, nameBoard } from "./desk.js";
import { answer, signing, unsigned } from "./sign.js";
import { bar } from "./nav.js";
import { recall, t, ui, w } from "./i18n.js";

// Three moments from two real recordings (sample/real.json). The titles, stamps and doubts are what Faisla gave, mistakes included.
const REAL = [
  { of: w("Friends plan an evening"), in: w("Hindi and English"), is: "agreed", title: w("Tara pays petrol and Naina pays for momos"), note: w("The stamp is right. But Faisla also wrote the petrol down as Naina’s job, which the organiser has to correct."),
    means: [w("I will pay for the petrol. I will pay for the momos."), w("All right."), w("Fine then, I will pay for the petrol, and you pay for the momos."), w("Let us do that. Then tonight I will make the coffee."), w("Yes.")] },
  { of: w("The same friends, about a trip"), in: w("Hindi and English"), is: "disputed", title: w("Plan a trip to Udaipur or Ooty"), note: w("Faisla was not sure about this one, so it asks the organiser to listen and stamp it."),
    means: [w("I was thinking we should plan a trip. Let us go to Udaipur."), w("A trip to Udaipur will not happen for 1,000 a head, it is very expensive. If you want a party, have a party. You get very good deals for 1,000."), w("No, let us raise the budget and plan the Udaipur trip. Why waste time going to cafes?"), w("But we do not get leave, do we? Holidays at the office.")] },
  { of: w("People from one office"), in: w("Tamil"), is: "open", title: w("Aquarium visit plan"), note: w("The microphone was far away. Faisla nearly missed this one, so it asks the organiser to check it."),
    means: [w("Last year we made a decision, to go and see that aquarium. What is happening with it, with Mohan in charge? It just stayed there."), w("No. In our group, when we want to go somewhere, the talk about it goes on for days and days."), w("Many videos, then what time to go and which bus to take, all of that gets talked about. At the last moment one says I am not coming, then another, and in the end nobody comes and it is over."), w("This week I will come, Mohan. This week I will come. You tell us."), w("If we are going, let us go. I have no objection. Whoever is coming, let us all go."), w("We will ask who is coming and who is here this week, for sure."), w("We will certainly make a plan.")] },
];

const FOR = w("For village and ward meetings, housing societies, self-help groups, parents’ meetings and unions");
// Three lines from the example meeting hang over the people saying them, in the picture of the room (static/scene/, drawn with room.js, the room of the story).
// [who, ink, language, words, then where it hangs in % of the picture: wide, wide for right-to-left readers, and tall for a phone, where the third number is how far along the slip its tip sits].
const OVERHEARD = [["Meena", 0, "hi", "जनवरी से maintenance 3,000 रुपये हो।", [74, 34.5], [26.3, 34.5], [73.5, 55.8, 15]], ["Suresh", 1, "kn", "ಇಲ್ಲ, 500 ರೂಪಾಯಿ ಜಾಸ್ತಿ ಆಯ್ತು!", [58.5, 37.4], [10.5, 37.4], [26, 55.8, 22]], ["Farida", 2, "en", "Rent is already high. I don’t agree!", [90, 37.4], [44.5, 37.4], [77, 55, 50]]];
const scene = () => {
  const rtl = document.documentElement.dir === "rtl", pic = (n) => `/static/scene/${n}.webp`;
  return h("div.backdrop", {}, h("div.scene", {},
    h("picture", {}, h("source", { media: "(max-width: 47.99rem)", srcset: pic("tall") }), h("img", { src: pic(rtl ? "wide-rtl" : "wide"), loading: "lazy", alt: t("A circle of plastic chairs on the parking floor of a building. Your neighbours are sitting in it.") })),
    OVERHEARD.map(([who, pen, l, text, wide, turned, tall]) => { const [x, y] = rtl ? turned : wide; return h("p.overheard", { "aria-hidden": "true", dir: "ltr", style: { "--pen": ink(pen), "--x": x + "%", "--y": y + "%", "--tx": tall[0] + "%", "--ty": tall[1] + "%", "--tip": tall[2] + "%" } }, h("b", {}, who), h("span.hand.of-" + l, { lang: l }, text)); })));
};
const HANDS = "https://fonts.googleapis.com/css2?family=Kalam:wght@400;700&family=Akaya+Kanadaka&family=Handlee&display=swap";
let opened = location.hash || performance.getEntriesByType("navigation")[0]?.type === "back_forward"; // the signatures write themselves once: not when the language changes, nor when you come back

export async function home() {
  document.title = "Faisla: " + t("A yes only counts if you understood the question");
  if (!document.querySelector("link[data-hands]")) document.head.append(h("link", { rel: "stylesheet", href: HANDS, "data-hands": "" }));
  const first = !opened, who = await me(), phone = recall("registers") || [];
  opened = true;
  if (who.name) return show(h("div.site-top.solid", {}, bar({ site: true, start: true })), desk(who, phone), h("main.home.own", {}, nameBoard()));

  const sample = api("/sample").catch(() => ({ letters: [], answers: [] }));
  const mixed = h("section.mixed", { id: "ward" }), letters = h("section.letters"), tape = h("section.real", { id: "real" }), record = h("section.whole", { id: "example" }), head = h("div.site-top", {}, bar({ site: true, start: true }));
  show(head,
    h("div.opening", {},
      h("div.opening-in", {}, h("div.pitch", {}, h("h1", {}, t("A yes only counts if you understood the question")),
        h("p", {}, t("Faisla records your group’s meeting, then takes each decision back to every person in their own language. They answer out loud and say what they are saying yes to. Only then is their voice the signature.")),
        h("div.row", {}, h("a.btn.gold", { href: "/new" }, t("Set up your group")), h("a.btn.ghost", { href: "/story" }, t("Sit in on a meeting"))), h("p.for-whom", {}, t(FOR))), signing(sample, first))),
    phone.length ? desk({}, phone) : null,
    h("main.home", {}, why(), mixed, record, letters, tape,
      h("section.seat", {}, scene(), h("div.seat-in", {}, h("h2", {}, t("Now sit where Raman sits")), h("p", {}, t("Raman speaks English and Tamil. Half the meeting is in Hindi and Kannada. Catch what you can, and answer when they turn to you.")),
        h("a.btn.gold", { href: "/story" }, t("Sit in on a meeting")), h("p.small", {}, t("Two to three minutes, with sound")))),
      h("section.trust", {}, h("h2", {}, t("Before you trust it with a meeting")), facts())),
    h("footer.end", {}, h("div", {}, h("h2", {}, t("At your next meeting, put a phone in the middle of the room")), h("p", {}, t(FOR)), h("a.btn.gold", { href: "/new" }, t("Set up your group")),
      h("p.small", {}, t("The people in both examples are invented. Their voices are made by AI. Only the three recordings of real conversations are of real people."))), h("p.sign-off", { "aria-hidden": "true" }, brand())));
  new IntersectionObserver(([e]) => head.classList.toggle("solid", !e.isIntersecting), { rootMargin: "-90px 0px 0px" }).observe(document.querySelector(".pitch h1")); // clear over the cloth, and cloth as soon as anything can slide under it
  seen(...document.querySelectorAll(".case"));
  fillMixed(mixed);
  fillRecord(record, sample);
  fillLetters(letters, sample);
  fillTape(tape);
}

/** Marks each drawing the first time it is properly on screen. That is when it draws itself, once. */
function seen(...all) {
  const eye = new IntersectionObserver((list) => list.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("seen"); eye.unobserve(e.target); } }), { threshold: 0.35 });
  all.forEach((x) => eye.observe(x));
}

// ---------------------------------------------------------------- why: three things that really happened. Every mark in the drawings is one of the things counted.
const NEWS = { himachal: "https://www.tribuneindia.com/news/himachal/panchayat-pradhan-suspended-for-forging-gram-sabha-records", mumbai: "https://www.livelaw.in/high-court/bombay-high-court/bombay-high-court-disqualification-cooperative-housing-society-managing-committee-members-539914",
  south: "https://india.unfpa.org/en/news/launch-south-india-interstate-migration-survey-2entity26" };
/** Eleven names in a register, each written differently and each struck out. Drawn, not copied from anyone. */
const forged = () => h("div.forged", { "aria-hidden": "true" }, Array.from({ length: 11 }, (_, n) => {
  let d = "M4 25", x = 4;
  for (let i = 0; i < 9 + ((n * 5) % 6); i++) { const r = Math.sin(n * 7.3 + i * 2.1), s = Math.cos(n * 3.7 + i * 1.3); x += 7 + 3 * s; d += `q${(2 + 3 * s).toFixed(1)} ${(i % 2 ? 15 : -17) * (0.45 + 0.55 * Math.abs(r)) | 0} ${(7 + 3 * s).toFixed(1)} ${(3 * r).toFixed(1)}`; }
  return svg("svg", { viewBox: "0 0 140 44", style: { "--n": n } }, svg("path", { class: "ghost-ink", d }), svg("path", { class: "strike", pathLength: 1, d: `M0 ${27 + (n % 3)}L${Math.min(138, x + 12)} ${20 - (n % 4)}` }));
}));
const why = () => {
  const source = (url, words) => h("a.source", { href: url, target: "_blank", rel: "noopener" }, words);
  return h("section.why", {}, h("div.why-in", {}, h("h2", {}, t("A name in the register does not prove that anyone agreed")),
    h("div.cases", {},
      h("article.case.big-case", {}, forged(), h("p", {}, t("Eleven villagers in Himachal Pradesh said the signatures in their village meeting’s register were not theirs. The head of the panchayat was suspended.")), source(NEWS.himachal, "The Tribune, " + part("2025-09-12", { month: "long", year: "numeric" }))),
      h("article.case", {}, h("div.shut-books", { "aria-hidden": "true" }, Array.from({ length: 13 }, (_, n) => h("i", { style: { "--n": n } }))), h("p", {}, t("A housing society’s committee held back the minutes of 13 meetings. The Bombay High Court upheld the disqualification of its members.")), source(NEWS.mumbai, "LiveLaw, " + part("2026-07-04", { month: "long", year: "numeric" }))),
      h("article.case", {}, h("div.hundred", { "aria-hidden": "true" }, Array.from({ length: 100 }, (_, i) => h("i" + (i < 81 ? ".told" : ""), { style: { "--n": i } }))), h("p", {}, t("81 of every 100 workers who had come to Karnataka, Kerala or Tamil Nadu from other states reported communication barriers, in a survey of 1,824.")), source(NEWS.south, "UNFPA India, " + part("2026-09-28", { month: "long", year: "numeric" })))),
    h("p.so", {}, t("On paper, a signature is only a name. Here it is the person’s own answer, given in their own language, and it can be played back."))));
};

// ---------------------------------------------------------------- how a meeting really sounds: three moments from the acted ward meeting (sample/ward/), as Faisla heard them
const SABHASAAR = "https://pib.gov.in/PressReleasePage.aspx?PRID=2298159";
const WARD = [
  { title: w("Half in English and half in Tamil, it is still one clear no"), note: w("Murugan changes language four times in one breath. Faisla takes it as a single objection, so the ₹100 is not settled."), is: "disputed",
    means: [w("Madam, one minute. ₹100. Last time also we gave, but the work did not happen. First you do the cleaning, then the money. Now I do not agree."), w("All right, Murugan, I understand. The ₹100 will not be final today. At the next meeting I will show the old accounts.")] },
  { title: w("He tried to say it in Kannada, so he is asked again in Hindi"), note: w("Irfan moved here last year. In one of our tests this same sentence was written down as its opposite. So a yes in the room is not enough: his letter asks him in Hindi, and that answer is the one that counts."), who: 3,
    means: [w("Yes madam, okay. I will give the money, but at the end of the month, after my salary.")] },
  { title: w("Two neighbours talk between themselves, so nobody is quoted for it"), note: w("The speech model wrote parts of what Ravi said down again under other names. Faisla takes those copies out. In two real recordings, about one line in seven was one. It cannot catch every stray word: the first two in Savitri’s line are really Selvi’s. Selvi never spoke to the room, so her letter asked her, in Tamil."), who: 2, means: [w("hundred rupees is fine for me. The private company did good work in the next ward. They came every week and there was no smell even in the rains. We can start from January itself."), null, w("You solve it. Then let us start from January. Is everyone okay with that?")] },
];
async function fillMixed(box) {
  const d = await api("/sample/ward").catch(() => null);
  if (!d) return box.remove();
  const said = { accept: t("said yes"), disagree: t("said no"), question: t("asked a question") };
  const moment = (x, n) => {
    const lines = d.moments[n].map((l, i) => (l.side ? h("p.aside-talk", {}, h("b", {}, "Selvi, Murugan "), h("span.lost", {}, scribble("செல்வி முருகன் நூறு ரூபாய் குடுக்க முடியாது"), h("small", {}, t("In Tamil, too quiet to make out"))))
      : h("p", { style: { "--pen": ink(l.voice), "--d": Math.max(0.3, l.e - l.s) + "s" } }, h("b", {}, l.who + " "), h("mark", { dir: "auto" }, l.text), x.means[i] && !(ui === "en-IN" && x.means[i] === l.text) ? h("span.means", { dir: "auto" }, t(x.means[i])) : null)));
    const a = x.who == null ? null : d.answers.find((y) => y.who === d.people[x.who]);
    return h("article.moment", {}, h("div.said", {}, playButton(`/api/sample/ward/${n}.mp3`, t("Hear the moment"), { name: t(x.title), follow: (at) => lines.forEach((p, i) => p.classList.toggle("on", at != null && at >= d.moments[n][i].s - 0.05)) }), lines),
      h("div.made", {}, h("h3", {}, t(x.title)), h("p", {}, t(x.note)), x.is ? stamp(x.is) : a ? answer(a, said[a.intent]) : null));
  };
  box.replaceChildren(h("div.across", {}, h("h2", {}, t("A ward meeting does not keep to one language")), h("p", {}, t("Someone starts in English and slips into Tamil. Someone tries the local language and gets it wrong. Two people talk between themselves while the meeting goes on. We acted out a meeting like that and put it through Faisla."))),
    h("div.moments", {}, WARD.map(moment)),
    h("div.across", {}, h("p", {}, t("The government’s SabhaSaar already turns recordings of village meetings into minutes. Faisla starts after the minutes: it goes back to each person, in their own language, and asks if they agree."), " ", h("a", { href: SABHASAAR, target: "_blank", rel: "noopener" }, t("About SabhaSaar"))),
      h("div.row", {}, h("button.main", { type: "button", onclick: enter(2, "", "ward") }, t("Open Selvi’s page")), h("button", { type: "button", onclick: enter(null, "", "ward") }, t("Open the ward’s register")))));
}

// ---------------------------------------------------------------- the register: every decision, and what each person said to it
const PEOPLE = ["Meena", "Suresh", "Farida", "Raman"], SAYS = { accept: w("said yes"), disagree: w("said no"), question: w("asked a question") };
const DECIDED = [["agreed", w("Repairing the lift, up to ₹18,000"), w("Three said yes. Raman has not answered yet.")], ["disputed", w("Raising the monthly maintenance to ₹3,000"), w("Two people objected, so it is not decided.")], ["open", w("Parking for visitors"), w("Put off to the next meeting.")]];
async function fillRecord(box, sample) {
  const { answers = [] } = await sample;
  if (!answers.length) return box.remove();
  const line = (name, n) => { const a = answers.find((x) => x.who === name && x.point === n); return a ? answer(a, t(SAYS[a.intent]), 0.15 + n * 0.25 + PEOPLE.indexOf(name) * 0.18) : unsigned(name, t("no answer yet")); };
  box.append(h("div.beside", {}, h("h2", {}, t("See who said yes, who said no, and who has not answered")), h("p", {}, t("The stamp says how the matter ended in the room. Each line under it is the shape of what one person answered since. Press it to hear them. A yes stays in pencil until that person has said what it was for."))),
    h("div.big-sheet", {}, DECIDED.map(([is, title, what], n) => h("article.matter", {}, verdict({ status: is }, { land: true, wait: 350 + n * 420 }), h("div", {}, h("h3", {}, t(title)), h("p", {}, t(what))), h("div.sigs.four", {}, PEOPLE.map((name) => line(name, n)))))),
    h("div.row", {}, h("button.main", { type: "button", onclick: enter(3, "#answer") }, t("Answer as Raman")), h("button", { type: "button", onclick: enter(null) }, t("Open this register"))));
  seen(box.querySelector(".big-sheet"));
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
      h("div.inside", {}, l.audio ? h("div.voice", {}, playButton(() => src, t("Listen"), { name: l.name, follow: (s) => follow?.(s) }), h("div", {}, wave)) : null, h("p.letterText", { dir: "auto", lang: l.lang.split("-")[0] }, l.text), ui === "en-IN" && l.lang !== ui && l.english ? h("details", {}, h("summary", {}, t("Read it in English")), h("p", {}, l.english)) : null, h("div.row", {}, h("button.plain", { type: "button", onclick: enter(n) }, t("Open {name}’s page", { name: l.name.split(" ")[0] })))));
  };
  const names = letters.map((l, i) => h("button", { type: "button", "aria-pressed": "false", onclick: () => open(i) }, glyph(l.lang), h("span", {}, l.name.split(" ")[0])));
  open(3 in letters ? 3 : 0);
  seen(paper);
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
  box.replaceChildren(h("div.real-in", {}, h("h2", {}, t("Tried on real conversations")), h("div.spines", { role: "group", "aria-label": t("Tried on real conversations") }, tabs), page,
    h("p.credit", {}, t("Three moments from two real talks of 15 minutes each. Faisla took under two minutes for each. The Hindi speakers’ names are made up. Recordings: {source}.", { source: "Indic DiarBench by Sarvam AI, CC BY 4.0" }), " ", h("a", { href: "https://huggingface.co/datasets/sarvamai/indic-diarbench", target: "_blank", rel: "noopener" }, t("See the source")))));
}
