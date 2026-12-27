// Sit through the example meeting as Raman, who speaks English and Tamil. Half of it is said in Hindi and Kannada.
// Twice they look at you, and what you answer changes the meeting. Each of the six ways it can go was put through Faisla like any
// other recording (app/choices.py), so the stamps, the slips and the letter at the end are what it really made of your answers.
import { api, drawWave, h, halt, icon, ink, langButton, logo, part, playButton, scribble, show, slip, speed, speeds, stamp, svg, thud, toast, verdict } from "./lib.js";
import { enter } from "./desk.js";
import { unsigned } from "./sign.js";
import { leave } from "./nav.js";
import { t, ui, w } from "./i18n.js";
import { add, clamp, cross, ease, mix, mix3, norm, paper, sub } from "./paper.js";
import { PEOPLE, person, room, signs } from "./room.js";

const MEENA = 0, SURESH = 1, FARIDA = 2, YOU = 3;
const VOICE = [0, 2, 3, 1]; // which thread each of them is in the woven border
const TONGUE = { hi: w("Hindi"), kn: w("Kannada"), en: w("English") };
// who, language, from, to, what they say, what it means. The times were measured on sample/meeting.mp3.
const SAID = [
  [MEENA, "hi", 0.1, 4.7, "सब आ गए? चलिए शुरू करते हैं। मैं मीना, आज की मीटिंग मैं चला रही हूँ।", w("Is everyone here? Let us start. I am Meena, and I am running today’s meeting.")],
  [MEENA, "hi", 5.4, 9.1, "पहली बात, lift. पिछले महीने चार बार बंद हुई है।", w("First, the lift. It stopped four times last month.")],
  [YOU, "en", 9.8, 15.5, "Raman here. I use a wheelchair, so when the lift stops I cannot leave my flat.", w("Raman here. I use a wheelchair, so when the lift stops I cannot leave my flat.")],
  [SURESH, "kn", 16.2, 20.5, "ನಾನು ಸುರೇಶ್. ಲಿಫ್ಟ್ ರಿಪೇರಿ ಮಾಡಿಸೋಣ. ಕಂಪನಿಯವರು 18,000 ರೂಪಾಯಿ ಹೇಳಿದ್ದಾರೆ.", w("I am Suresh. Let us get the lift repaired. The company has said ₹18,000.")],
  [FARIDA, "en", 21.2, 27.2, "Farida from 402. That is fine, but please take two more quotes before we pay.", w("Farida from 402. That is fine, but please take two more quotes before we pay.")],
  [MEENA, "hi", 27.9, 32.8, "ठीक है, lift की मरम्मत करवाएँगे, 18,000 रुपये तक। सब सहमत हैं?", w("All right, we will get the lift repaired, for up to ₹18,000. Does everyone agree?")],
  [YOU, "en", 33.5, 34.6, "Yes, agreed.", w("Yes, agreed.")],
  [SURESH, "kn", 35.2, 36.2, "ಹೌದು, ಒಪ್ಪಿಗೆ.", w("Yes, agreed.")],
  [FARIDA, "en", 36.9, 39.8, "Agreed. I will get the two quotes by Friday.", w("Agreed. I will get the two quotes by Friday.")],
  [MEENA, "hi", 40.4, 45.6, "अब maintenance. मैं चाहती हूँ कि जनवरी से 2,500 की जगह 3,000 रुपये हो।", w("Now the maintenance. From January, I want it to be ₹3,000 instead of ₹2,500.")],
  [SURESH, "kn", 46.3, 48.4, "ಇಲ್ಲ, 500 ರೂಪಾಯಿ ಜಾಸ್ತಿ ಆಯ್ತು. ನಾನು ಒಪ್ಪಲ್ಲ.", w("No, ₹500 more is too much. I do not agree.")],
  [FARIDA, "en", 47.4, 49.9, "Rent is already high. I don't agree either.", w("Rent is already high. I don’t agree either.")],
  [MEENA, "hi", 50.6, 55.1, "अच्छा, इस पर अभी फ़ैसला नहीं हुआ। अगली बार हिसाब दिखाकर बात करेंगे।", w("All right, nothing is decided on this yet. Next time we will look at the accounts, then talk.")],
  [YOU, "en", 55.8, 58.2, "Meena, can you share the accounts before that?", w("Meena, can you share the accounts before that?")],
  [MEENA, "hi", 58.8, 62.7, "हाँ, मैं 5 जनवरी तक हिसाब WhatsApp group में डाल दूँगी।", w("Yes, I will put the accounts in the WhatsApp group by 5 January.")],
  [FARIDA, "en", 74, 77, "Let us talk about it next month, it is getting late.", w("Let us talk about it next month, it is getting late.")],
  [MEENA, "hi", 77.8, 81, "ठीक है, parking अगली मीटिंग में। सबको धन्यवाद।", w("All right, parking at the next meeting. Thank you, everyone.")],
];
const FIRST = [0, 33.1], QUESTION = 27.8, REST = [34.9, 55.35], YES = [33.1, 55.35], ACCOUNTS = [55.35, 63.1], LAST = [73.7, 81.12]; // the stretch about the pump and the stairs is left out
// The lines you add to the meeting are in a second file, sample/choices.mp3. Their times count from here.
const NEW = 1000;
const MEANS = {
  ask: [w("Sorry, I did not follow that. What are we agreeing to?"), w("Raman ji, the lift repair. Up to ₹18,000. First we will take two more quotes.")],
  wait: [w("I cannot agree yet. How many days will the lift be closed? I cannot use the stairs."), w("That is right. So nothing is decided on the lift today. First we will ask the company how many days it takes.")],
  quiet: [w("Raman ji? All right, let us go on.")],
};
// Both times it is your turn: what is happening, and what you can do about it.
const TURNS = [
  { is: w("Meena has asked if everyone agrees. They are all looking at you."), can: { yes: w("Say “Yes, agreed”"), ask: w("Ask what you are agreeing to"), wait: w("Say you cannot agree yet"), quiet: w("Say nothing") } },
  { is: w("Meena wants to raise the monthly fee, and will show the accounts next time. You could see them sooner, if somebody asks."), can: { accounts: w("Ask Meena for the accounts"), nothing: w("Let it pass") } },
];
const LIFT = [w("Repair the lift for up to ₹18,000, after two more quotes"), w("Repair the lift now, for ₹18,000"), w("Get two more quotes, then decide again")];
const repair = () => entry("agreed", t("Repairing the lift, up to ₹18,000"), t("Two more price quotes will be taken first."));
const ASKS = {
  yes: { ask: w("You said “Yes, agreed”. What did you agree to?"), hear: [[27.75, 39.95]], right: 0, choices: LIFT, got: repair },
  quiet: { ask: w("You said nothing. What did they decide about the lift?"), hear: [[27.75, 32.9], [34.9, 39.95]], right: 0, choices: LIFT, got: repair },
  wait: { ask: w("You said you cannot agree yet. What did Meena answer?"), hear: null, right: 1, choices: [w("The repair goes ahead anyway"), w("The lift is not decided today, they will ask the company first"), w("You have to use the stairs until January")],
    got: () => entry("disputed", t("Repairing the lift, up to ₹18,000"), t("First they will ask how many days it will be closed.")) },
  accounts: { ask: w("You asked for the accounts. What did Meena answer?"), hear: [[55.5, 62.9]], right: 1, choices: [w("The accounts are not ready yet"), w("They will be shared by 5 January"), w("Suresh has the accounts")],
    got: () => slip({ due_date: "2027-01-05" }, h("h3", {}, t("Share the accounts in the WhatsApp group")), h("p", {}, "Meena")) },
  more: { ask: w("Will the maintenance go up to ₹3,000 in January?"), hear: [[40.2, 55.3]], right: 2, choices: [w("Yes"), w("No, the idea was dropped"), w("It is not decided")],
    got: () => entry("disputed", t("Raising the monthly maintenance to ₹3,000"), t("Two people objected, so it is not decided.")) },
};
const BECAUSE = {
  yes: w("You said yes in the meeting, and the stamp shows how the meeting ended. That is not your signature. Your own line under it stays empty until you have heard the question in Tamil and answered it."), quiet: w("You said nothing. The others agreed, so the repair went through without your word."), wait: w("You said you cannot agree yet, so the lift is stamped {disputed} and not {agreed}."),
  accounts: w("You asked for the accounts, so Meena has a slip to share them."), nothing: w("Nobody asked to see the accounts sooner, so there is no slip with a date on it."),
  unsure: w("You said yes in the room, but not what it was for. The stamp shows how the meeting ended. Your own line under it stays empty until you have heard the question in Tamil and answered it."),
};
const entry = (is, title, line) => h("div.story-entry", {}, stamp(is, { land: true, wait: 150 }), h("div", {}, h("h3", {}, title), h("p", {}, line)));
const between = (x, a, b) => x >= a && x < b;

/** For looking at one moment while working on the page: import this module in the console and set `film.at`. */
export const film = {};
let reached = null; // changing the language draws the page again, and this brings you back to where you were
let said = { lift: "yes", money: "accounts" }; // what you answered, both times
let knew = null; // whether you could say what you had agreed to

export async function story() {
  document.title = t("Sit in on a meeting") + ", Faisla";
  if (!document.querySelector("link[data-hands]")) document.head.append(h("link", { rel: "stylesheet", href: "https://fonts.googleapis.com/css2?family=Kalam:wght@400;700&family=Akaya+Kanadaka&family=Handlee&display=swap", "data-hands": "" }));
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const canvas = h("canvas", { role: "img", "aria-label": t("A circle of plastic chairs on the parking floor of a building. Your neighbours are sitting in it."), tabindex: "0" });
  const slips = h("div.heard-lines"), panel = h("div.story-panel"), dark = h("div.story-dark"), top = h("div.row"), hint = h("p.story-hint", { hidden: true }, t("Drag to look around"));
  const box = h("div.story", {}, canvas, dark, slips, h("header", {}, logo(), top), hint, panel);
  show(box);
  halt();

  // The way out is in the same corner from the first screen to the last, and leads back to where you were. The language waits until nobody is talking.
  const way = (quiet) => top.replaceChildren(...(quiet ? [langButton()] : []), h("button.ghost.out", { type: "button", onclick: () => leave() }, icon("shut"), h("span", {}, t("Leave"))));
  way();

  const MAIN = "/api/sample/meeting.mp3", MORE = "/api/sample/choices.mp3";
  const made = await api("/sample/choices");
  const lines = [...SAID, ...Object.entries(made.lines).flatMap(([k, all]) => all.map(([who, tongue, a, b, words], i) => [who, tongue, NEW + a, NEW + b, words, MEANS[k][i]]))];
  const added = (k) => [NEW + made.lines[k][0][2], NEW + made.lines[k].at(-1)[3] + 0.35];
  const tapes = [new Audio(MAIN), new Audio(MORE)], levels = [loudness(MAIN), loudness(MORE)];
  let sound = tapes[0];
  const pace = (n) => tapes.forEach((x) => { x.preload = "auto"; x.defaultPlaybackRate = x.playbackRate = n; });
  pace(speed());

  // ---------------------------------------------------------------- the room
  const stage = paper(canvas);
  let still = [], people = [];
  if (stage) {
    await Promise.race([Promise.all(['40px "Yatra One"', '40px "Kalam"', '600 40px "Anek Devanagari"', '600 40px "Anek Kannada"', '600 40px "Anek Tamil"', '600 40px "Anek Latin"'].map((f) => document.fonts.load(f, "लLಸத"))), new Promise((ok) => setTimeout(ok, 1500))]).catch(() => {});
    const { sheet, where } = signs(), r = room(where), one = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
    stage.print(sheet);
    still = [[stage.keep(r.room), one], [stage.keep(r.roof, { shadow: false }), one], [stage.keep(r.ink, { shadow: false, printed: true }), one]];
    people = PEOPLE.map((p) => person(p, (s) => stage.keep(s)));
  } else box.classList.add("flat");

  // ---------------------------------------------------------------- the state of the story
  let mode = "door", seated = 0, held = false, track = [], leg = 0, then = null, meaning = false, dusk = 0, last = performance.now(), clock = 0;
  const view = { yaw: 0, pitch: -0.08, dx: 0, dy: 0, held: false, idle: 9 };
  const now = () => film.at ?? sound.currentTime + (sound === tapes[1] ? NEW : 0);
  const live = () => mode === "meeting" || mode === "again";
  const loud = (at) => levels[+(at >= NEW)].at(at % NEW);
  const noted = []; // the lines in your notebook, in the order you heard them

  // looking around: drag, or the arrow keys
  let from = null;
  canvas.addEventListener("pointerdown", (e) => { from = [e.clientX, e.clientY, view.dx, view.dy]; view.held = true; canvas.setPointerCapture(e.pointerId); hint.hidden = true; });
  canvas.addEventListener("pointermove", (e) => { if (!from) return; const k = 1.9 / Math.min(innerWidth, 900); view.dx = clamp(from[2] + (e.clientX - from[0]) * k, -1.9, 1.9); view.dy = clamp(from[3] + (e.clientY - from[1]) * k, -0.8, 0.9); view.idle = 0; });
  for (const e of ["pointerup", "pointercancel"]) canvas.addEventListener(e, () => { from = null; view.held = false; });
  canvas.addEventListener("keydown", (e) => { const d = { ArrowLeft: [0.25, 0], ArrowRight: [-0.25, 0], ArrowUp: [0, 0.15], ArrowDown: [0, -0.15] }[e.key]; if (d) { e.preventDefault(); view.dx = clamp(view.dx + d[0], -1.9, 1.9); view.dy = clamp(view.dy + d[1], -0.8, 0.9); view.idle = 0; } });
  document.addEventListener("visibilitychange", function away() { if (!canvas.isConnected) return document.removeEventListener("visibilitychange", away); if (document.hidden) sound.pause(); else if (live() && !held) sound.play().catch(() => {}); });
  const play = () => { held = false; draw(); sound.play().catch((e) => e.name !== "AbortError" && toast(t("This audio could not be played."))); };
  const seek = (at) => { const next = tapes[+(at >= NEW)]; if (next !== sound) { sound.pause(); sound = next; } sound.currentTime = at % NEW; };
  /** Plays these stretches one after another, then does what comes next. */
  function run(stretches, after) { track = stretches; leg = 0; then = after; seek(track[0][0]); play(); }
  async function onward() {
    const from = track[leg][1], next = track[++leg];
    if (!next) { sound.pause(); const go = then; then = null; track = []; return go?.(); }
    if (next[0] < NEW && from < NEW && next[0] - from > 5) { // a stretch of the evening is left out
      const mine = track;
      sound.pause(); dark.classList.add("on");
      await new Promise((ok) => setTimeout(ok, 700));
      dark.classList.remove("on");
      if (track !== mine || !live()) return;
    }
    seek(next[0]); if (!held) play();
  }

  // ---------------------------------------------------------------- what is said, on slips of paper over their heads
  const shown = new Map();
  const follows = ([who, tongue]) => who === YOU || tongue === "en";
  function speak(at) {
    for (const [i, el] of shown) if (!live() || at < lines[i][2] - 0.15 || at > lines[i][3] + 0.55) { el.remove(); shown.delete(i); }
    if (!live()) return;
    lines.forEach((line, i) => {
      const [who, tongue, a, b, words, means] = line;
      if (shown.has(i) || at < a - 0.1 || at > b + 0.4 || !track[leg] || a < track[leg][0] - 0.2 || a > track[leg][1]) return;
      if (mode === "meeting") note(i);
      const follow = follows(line), native = tongue === ui.slice(0, 2);
      const el = h("div.heard-line" + (who === YOU ? ".mine" : "") + (follow || meaning ? "" : ".lost") + (who === FARIDA && between(a, 47, 48) ? ".cutin" : ""), { style: { "--pen": ink(VOICE[who]) } },
        h("b", {}, who === YOU ? t("You") : PEOPLE[who].name), h("p.hand.of-" + tongue, { lang: tongue, dir: "ltr" }, words),
        (follow || meaning) && !native ? h("p.means" + (meaning && !follow ? ".new" : ""), { dir: "auto", lang: ui.split("-")[0] }, h("mark", {}, t(means))) : follow || meaning ? null : h("small", {}, t("Raman does not understand {language}.", { language: t(TONGUE[tongue]) })));
      slips.append(el);
      shown.set(i, el);
    });
  }
  function place() {
    const wide = canvas.clientWidth, tall = canvas.clientHeight, put = [];
    for (const [i, el] of shown) {
      const who = lines[i][0], bw = el.offsetWidth, bh = el.offsetHeight;
      let x = wide / 2, y = tall - 28;
      if (who !== YOU && stage) {
        const s = stage.spot(add(people[who].neck(), [0, 0.5, 0]));
        x = s.front ? s.x * wide : (s.x > 0.5 ? 0 : wide);
        y = s.y * tall;
      } else if (who !== YOU) y = tall * 0.5;
      x = clamp(x, bw / 2 + 10, Math.max(bw / 2 + 10, wide - bw / 2 - 10));
      y = clamp(y, bh + 74, tall - 16);
      for (const q of put) if (Math.abs(q.x - x) < (q.w + bw) / 2 - 12 && Math.abs(q.y - y) < (q.h + bh) / 2) y = clamp(q.y + bh * 0.86, bh + 74, tall - 16);
      put.push({ x, y, w: bw, h: bh });
      el.style.transform = `translate(${Math.round(x - bw / 2)}px, ${Math.round(y - bh)}px)`;
    }
  }

  // ---------------------------------------------------------------- one frame
  const speaking = (at) => lines.filter((s) => live() && between(at, s[2] - 0.05, s[3] + 0.1));
  function act1(at, dt) {
    const talk = speaking(at), volume = loud(at), head = people.map((p) => p.neck()), latest = talk.at(-1)?.[0];
    if (latest != null) film.who = latest;
    const centre = film.who ?? MEENA, row = between(at, 46.2, 50.3) && live(), yes = between(at, 33.5, 40) && live();
    people.forEach((p, i) => {
      const mine = talk.some((s) => s[0] === i), o = { voice: mine ? volume : 0, hands: {} };
      if (mine) o.to = i === MEENA ? (between(at, 58.5, 63) || between(at, 30.5, 33.4) ? head[YOU] : head[[YOU, FARIDA, YOU, SURESH][Math.floor(at / 1.6) % 4]]) : i === YOU ? head[MEENA] : head[Math.floor((at + i) / 1.5) % 3 ? YOU : MEENA];
      else o.to = mode === "waiting" ? head[YOU] : i === centre ? head[MEENA === i ? YOU : MEENA] : head[Math.floor(clock / 1.3 + i * 1.7) % 5 ? centre : YOU];
      if (!live() && mode !== "waiting") { const others = head.filter((_, j) => j !== i); o.to = i === YOU || mode === "asking" && Math.floor((clock + i * 2.3) / 5) % 3 === 0 ? [0, 0.5, 0] : others[(i + Math.floor((clock + i * 1.7) / 4)) % others.length]; }
      if (mine && i !== YOU) o.hands.R = i === MEENA ? [-0.2, 0.93, 0.4] : [-0.17, 0.9, 0.44];
      if (i === SURESH && row) Object.assign(o, { lean: 0.24, brow: -1, quick: 1.7, hands: { R: [-0.12, 1.06, 0.52], L: [0.22, 0.96, 0.44] } });
      if (i === FARIDA && between(at, 47.2, 50.4) && live()) Object.assign(o, { lean: 0.2, brow: -0.8, quick: 1.7, hands: { L: [0.26, 1.02, 0.48], R: [-0.2, 0.94, 0.46] } });
      if (i === MEENA && between(at, 50.5, 52.4) && live()) o.hands = { R: [-0.24, 1.02, 0.4], L: [0.24, 1.02, 0.4] };
      if (i === SURESH && between(at, 34.7, 36.6) && live()) o.hands.R = [-0.22, 1.42, 0.16];
      if (i === FARIDA && between(at, 36.6, 38.3) && live()) o.hands.R = [-0.22, 1.4, 0.18];
      if (i === YOU && between(at, 33.3, 35.6) && live()) o.hands.L = [0.27, 1.2, 0.5];
      if (i === YOU && between(at, 55.5, 58.3) && live()) o.hands.L = [0.2, 1.08, 0.54];
      if (i === YOU && seated > 0.45) { o.hands.R ||= [-0.25, 1.035, 0.5]; o.hands.L ||= [0.2, 0.86, 0.42]; }
      if (yes && i > 3) o.nod = 1;
      if (i === MEENA && !mine) o.writing = between(at, 16, 27.5) || between(at, 36.4, 40.2) || between(at, 63, 75);
      if (i === MEENA && !mine && !o.writing && live() && row) o.brow = 1;
      p.pose(dt, clock, o);
    });
    return { head, centre, row };
  }
  function frame(time) {
    if (!canvas.isConnected) { sound.pause(); stage?.close(); return; }
    requestAnimationFrame(frame);
    const dt = Math.min(0.05, (time - last) / 1000), at = now();
    last = time; clock += dt;
    if (live() && !held && track[leg] && film.at == null && (at >= track[leg][1] - 0.02 || sound.ended)) onward();
    speak(at);
    if (!stage) return place();
    if ((mode === "meeting" || film.at != null) && at < NEW) dusk = mix(dusk, at < 40 ? at / 160 : at < 64 ? 0.25 + (at - 40) / 110 : 0.86 + (at - 73) / 60, film.at != null ? 1 : 1 - Math.exp(-dt * 1.4));
    if (mode === "door") seated = 0; else seated = calm ? 1 : clamp(seated + dt / 2.6);
    const { head, centre, row } = act1(at, dt), k = ease(seated);

    // the eye: outside the circle at first, then Raman's
    const swing = calm ? 0 : Math.sin(clock * 0.16) * 0.35, tallish = canvas.clientHeight > canvas.clientWidth;
    const out = tallish ? [1.7 + swing, 2.0, 5.6] : [2.3 + swing, 1.75, 4.5], own = [0, 1.32 + (calm ? 0 : Math.sin(clock * 1.5) * 0.004), 1.6];
    const eye = mix3(out, own, k), goal = mode === "waiting" ? head[MEENA] : centre === YOU || !(live()) ? [0.1, 1.02, -1.2] : mix3(head[centre], [0, 0.95, -0.7], tallish ? 0.06 : 0.3);
    if (row && live()) goal[0] = Math.sin(at * 3.4) > 0 ? head[SURESH][0] * 0.7 : head[FARIDA][0] * 0.7;
    const d = sub(goal, own), yaw = Math.atan2(d[0], -d[2]), pitch = Math.atan2(d[1], Math.hypot(d[0], d[2])) - 0.05, pace = 1 - Math.exp(-dt * (calm ? 1.6 : row ? 4.4 : 2.7));
    view.yaw = mix(view.yaw, yaw, pace); view.pitch = mix(view.pitch, pitch, pace); view.idle += dt;
    if (!view.held && view.idle > 2.2) { const back = 1 - Math.exp(-dt * 1.5); view.dx = mix(view.dx, 0, back); view.dy = mix(view.dy, 0, back); }
    const a = view.yaw - view.dx, b = clamp(view.pitch + view.dy - (box.classList.contains("asking") && tallish ? 0.14 : 0), -1.1, 0.7);
    const mineWay = [Math.sin(a) * Math.cos(b), Math.sin(b), -Math.cos(a) * Math.cos(b)], z = norm(mix3(norm(sub(tallish ? [0.1, -0.5 - 8 * clamp((mode === "door" ? panel.offsetHeight - 80 : 0) / canvas.clientHeight - 0.47, 0, 0.24), -0.5] : [-1.55, 0.95, -0.5], out)), mineWay, k)), x = norm(cross(z, [0, 1, 0])), y = cross(x, z);
    const ratio = canvas.clientWidth / Math.max(1, canvas.clientHeight), fov = clamp(2 * Math.atan(Math.tan(0.41) / ratio), 0.92, 1.24);
    const paint = () => stage.draw([...still, ...people.flatMap((p, i) => p.parts(clock, i === YOU && k > 0.86))], { eye, x, y, z, fov }, { dusk });
    paint();
    if (film.time) { film.took = stage.cost(paint); film.time = false; }
    place();
  }
  requestAnimationFrame(frame);

  // ---------------------------------------------------------------- your notebook: what you caught, what you can answer, and the keys
  const list = h("ol.notes"), foot = h("div.notes-foot");
  const key = (name, words, fn, cls = "") => h("button.key" + cls, { type: "button", "aria-label": words, title: words, onclick: fn }, icon(name));
  const hold = key("stop", t("Pause"), () => (held ? play() : (held = true, sound.pause(), draw())), ".hold");
  const draw = () => { hold.replaceChildren(icon(held ? "play" : "stop")); hold.setAttribute("aria-label", held ? t("Play") : t("Pause")); hold.title = held ? t("Play") : t("Pause"); };
  const starts = () => lines.filter((x) => track[leg] && x[2] >= track[leg][0] - 0.2 && x[2] < track[leg][1]).map((x) => x[2] - 0.12);
  const lineBack = () => { const at = now(), to = starts().findLast((x) => x < at - 1.1) ?? track[leg]?.[0]; if (to != null) { seek(to); if (!held) play(); } };
  const lineOn = () => { const to = starts().find((x) => x > now() + 0.1); if (to != null) { seek(to); if (!held) play(); } else { held = false; draw(); onward(); } };
  const keys = () => h("div.keys", {}, key("back", t("Back one line"), lineBack), hold, key("on", t("Skip this line"), lineOn), speeds(pace));
  const known = h("button.plain.known", { type: "button", "aria-pressed": "false", onclick: () => { meaning = !meaning; known.setAttribute("aria-pressed", String(meaning)); for (const [, el] of shown) el.remove(); shown.clear(); list.replaceChildren(...noted.map(written)); list.scrollTop = 1e6; } }, t("Show what they mean"));
  const written = (i) => {
    const line = lines[i], [who, tongue, , , words, means] = line, clear = follows(line), native = tongue === ui.slice(0, 2);
    return h("li" + (who === YOU ? ".me" : ""), { style: { "--pen": ink(VOICE[who]) } }, h("b", {}, who === YOU ? t("You") : PEOPLE[who].name),
      clear ? h("span.hand.of-" + tongue, { lang: tongue, dir: "ltr" }, words) : meaning ? null : h("span.lost", {}, scribble(words), h("small", {}, t(TONGUE[tongue]))), (clear || meaning) && !(clear && native) ? h("span.sense", { dir: "auto" }, t(means)) : null);
  };
  function note(i) { if (noted.includes(i)) return; noted.push(i); list.append(written(i)); list.scrollTo({ top: 1e6, behavior: calm ? "auto" : "smooth" }); }
  /** The notebook lies open beside the room for the whole meeting. */
  function open(...below) { box.classList.remove("asking"); known.setAttribute("aria-pressed", String(meaning)); foot.replaceChildren(...below); if (!list.isConnected) say(h("div.notebook", {}, h("div.head", {}, h("h2", {}, t("What you caught")), known), list, foot)); list.scrollTop = 1e6; }

  // ---------------------------------------------------------------- the story itself
  const say = (...kids) => { panel.replaceChildren(...kids.flat(9).filter(Boolean)); panel.scrollTop = 0; panel.querySelector("h1, h2")?.setAttribute("tabindex", "-1"); };
  const big = (label, fn, cls = ".main") => h("button" + cls, { type: "button", onclick: fn }, label);
  const face = () => panel.querySelector("h2")?.focus({ preventScroll: true });
  function door() {
    way(true);
    say(h("h1", {}, t("You are Raman")), h("p", {}, t("You live on the third floor and speak English and Tamil. Your neighbours are about to decide about the lift, in three languages.")),
      h("div.row", {}, big(t("Take your seat"), sit, ".gold")), h("p.small", {}, t("Turn the sound on. Twice they will look at you, and what you answer changes the meeting.")), h("p.small", {}, t("The people in this example are invented. Their voices are made by AI.")));
  }
  /** Skips to the line just before it matters. Pressed again, it skips that too. */
  const skip = (words, to) => big(words, () => { const near = track[leg + 1] || now() < to - 0.5; while (track[leg + 1]) leg++; sound.pause(); if (near) { seek(to); play(); } else { held = false; draw(); onward(); } }, ".plain");
  function sit() {
    reached = null; knew = null; said = { lift: "yes", money: "accounts" };
    noted.length = 0; list.replaceChildren(); meaning = false; mode = "meeting";
    box.classList.add("inside");
    way();
    open(keys(), skip(t("Skip to your turn"), QUESTION));
    run([FIRST], () => turn(0));
    if (stage) { setTimeout(() => (hint.hidden = mode !== "meeting"), 3800); setTimeout(() => (hint.hidden = true), 9500); }
  }
  /** They wait for you. Nothing goes on until you pick. */
  function turn(n, asked) {
    mode = "waiting"; hint.hidden = true;
    const { is, can } = TURNS[n];
    const pick = (k) => { thud(); mode = "meeting"; n ? money(k) : lift(k); };
    open(h("div.turn", {}, h("h3", { role: "status" }, asked ? t("Now they are waiting for your answer.") : t(is)), h("div.choices", {}, Object.entries(can).filter(([k]) => !(asked && k === "ask")).map(([k, words]) => big(t(words), () => pick(k), ""))),
      n ? null : big(t("Hear the question again"), () => { mode = "meeting"; open(keys()); run(asked ? [added("ask")] : [[QUESTION, FIRST[1]]], () => turn(0, asked)); }, ".plain")));
    foot.querySelector(".choices button").focus({ preventScroll: true });
  }
  function lift(k) {
    open(keys(), k === "ask" ? "" : skip(t("Skip to your turn"), 50.45));
    if (k === "ask") return run([added("ask")], () => turn(0, true));
    said.lift = k;
    run(k === "yes" ? [YES] : [added(k), REST], () => turn(1));
  }
  function money(k) {
    said.money = k;
    open(keys(), skip(t("Skip to the end"), 77.7));
    run(k === "accounts" ? [ACCOUNTS, LAST] : [LAST], () => { mode = "over"; setTimeout(() => ask(0), 700); });
  }
  const questions = () => [said.lift, ...(said.money === "accounts" ? ["accounts"] : []), "more"].map((k) => ({ ...ASKS[k], hear: ASKS[k].hear || [added(k)] }));
  const card = (...kids) => { box.classList.add("asking"); list.remove(); say(h("article.story-card", {}, kids)); face(); };
  function settle(at) { reached = at; halt(); mode = "asking"; meaning = false; hint.hidden = true; dusk = Math.max(dusk, 0.9); dark.classList.remove("on"); way(true); }
  function ask(n) {
    const all = questions(), q = all[n], next = () => (n < all.length - 1 ? ask(n + 1) : register());
    settle({ ask: n });
    const answer = (i) => {
      const ok = i === q.right;
      if (!n) knew = ok;
      thud();
      card(h("h2", {}, ok ? t("You followed that one.") : i < 0 ? t("Here is what was said.") : t("That is not what was said.")), q.got(),
        h("div.row", {}, big(t("Hear it with the meaning"), () => again(q, () => answer(i))), big(n < all.length - 1 ? t("Next question") : t("See the register"), next, "")));
    };
    card(n ? null : h("p", {}, t("The meeting is over.")), h("h2", {}, t(q.ask)), h("div.choices", {}, q.choices.map((c, i) => big(t(c), () => answer(i), "")), big(t("I could not follow"), () => answer(-1), "")),
      h("p.leave", {}, big(t("Skip the questions"), register, ".plain")));
  }
  /** The same moment once more, this time with what every line means. */
  function again(q, show) {
    const back = () => { sound.pause(); track = []; then = null; mode = "asking"; meaning = false; way(true); show(); };
    mode = "again"; meaning = true;
    say(h("div.notebook.short", {}, h("h2", {}, t("The same moment, with the meaning")), h("div.notes-foot", {}, keys(), big(t("Stop"), back, ".plain"))));
    box.classList.remove("asking");
    run(q.hear, back);
  }
  /** What Faisla made of the meeting you just had. Another answer gives another page. */
  function register() {
    const got = made.ways[`${said.lift}-${said.money}`], unsure = said.lift === "yes" && knew === false, nameless = said.lift === "yes";
    settle({ register: true });
    card(h("h2", {}, t("What Faisla wrote in the register")), h("div.because", {}, h("p", {}, t(BECAUSE[unsure ? "unsure" : said.lift], { agreed: t("Agreed"), disputed: t("Disputed") })), h("p", {}, t(BECAUSE[said.money]))),
      h("ul.wrote", {}, got.points.map((p, i) => h("li", {}, verdict(p, { land: true, wait: 200 + i * 320 }), h("h3", {}, t(p.title)), i || !nameless ? null : h("div.sigs", {}, unsigned("Raman", t("no answer yet")))))),
      h("ul.wrote", {}, got.promises.map((p) => h("li", {}, slip({ due_date: p.due_date, due: t(p.due) }, h("h3", {}, t(p.task)), h("p", {}, p.who))))),
      h("div.row", {}, big(t("Open your letter"), letter), big(t("What if you answer differently?"), otherwise, "")));
  }
  function otherwise() {
    reached = null; knew = null; dusk = 0.2; noted.length = 0; list.replaceChildren(); meaning = false; mode = "meeting";
    way();
    open(keys());
    run([[QUESTION, FIRST[1]]], () => turn(0));
  }
  function letter() {
    const way = `${said.lift}-${said.money}`, l = made.ways[way].letter;
    settle({ letter: true });
    const wave = h("div.wave", { "aria-hidden": "true" });
    let src = `/api/sample/choice/${way}.mp3`, follow;
    if (l.audio) drawWave(src, wave).then((x) => { src = x.url; follow = x.follow; }, () => wave.remove());
    card(h("h2", {}, t("That evening, Meena sends you this")), h("p", {}, t("It is in Tamil, the language you know best.")),
      h("article.letter", {}, h("div.front", {}, h("div.to", {}, h("h3", {}, "Raman Iyer"), h("p", {}, "Shanti Heights")), h("div.postmark", { "aria-hidden": "true" }, part("2026-12-20", { month: "short" }, "ta-IN"), h("b", {}, "20"), "2026")), h("div.fold"),
        h("div.inside", {}, l.audio ? h("div.voice", {}, playButton(() => src, t("Listen"), { name: "Raman Iyer", follow: (s) => follow?.(s) }), h("div", {}, wave)) : null, h("p.letterText", { lang: "ta" }, l.text), ui === "en-IN" && l.english ? h("details", {}, h("summary", {}, t("Read it in English")), h("p", {}, l.english)) : null)),
      h("div.row", {}, big(t("And the others?"), end), big(t("Back"), register, ".plain")));
  }
  function end() {
    settle({ end: true });
    card(h("h2", {}, t("The others got theirs too, each in their own language")), h("p", {}, t("They can hear every decision being made, and answer by speaking. Your group can have this too.")),
      h("div.row", {}, h("a.btn.main", { href: "/new" }, t("Set up your group")), h("button", { type: "button", onclick: enter(null) }, t("Open the example society")), big(t("Sit through it again"), () => { dusk = 0; sit(); }, ".plain"), big(t("Back"), letter, ".plain")));
  }
  Object.assign(film, { at: undefined, sit, turn, ask, register, letter, end, view, tapes, now, state: () => ({ mode, held, track, leg, said }), go: (s, m = "meeting") => { mode = m; track = [[0, 1e6]]; leg = 0; film.at = s; seated = 1; box.classList.add("inside"); say(); } });
  if (!reached) door();
  else { seated = 1; dusk = 0.95; box.classList.add("inside"); reached.register ? register() : reached.letter ? letter() : reached.end ? end() : ask(reached.ask); }
}

/** How loud the recording is at each moment, so mouths move with the words. */
function loudness(url) {
  let bars = null;
  (async () => {
    const sound = await new OfflineAudioContext(1, 1, 22050).decodeAudioData(await (await fetch(url)).arrayBuffer()), d = sound.getChannelData(0), step = Math.floor(sound.sampleRate / 40), out = new Float32Array(Math.ceil(d.length / step));
    let most = 0.001;
    for (let i = 0; i < out.length; i++) { let s = 0; for (let j = i * step; j < Math.min(d.length, (i + 1) * step); j += 3) s += d[j] * d[j]; out[i] = Math.sqrt(s / (step / 3)); most = Math.max(most, out[i]); }
    bars = out.map((v) => Math.min(1, (v / most) * 2.1));
  })().catch(() => {});
  return { at: (s) => (bars ? bars[Math.floor(s * 40)] || 0 : 0.35 + 0.35 * Math.sin(s * 17) * Math.sin(s * 5.3)) };
}
