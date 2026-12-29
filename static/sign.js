// The first thing anyone meets: a decision they cannot read, and a stamp that will not take a yes until they have understood it
// and can say what it was for. In a letter that is said out loud and Prism compares it; here nothing leaves the page, so it is a choice of three.
// Pick a language and the page turns into it, the question is read out, and their own voice becomes the signature. Nothing said here leaves the page.
import { act, choose, h, hear, hush, ink, signature, sleep, stamp, stroke, svg, thud } from "./lib.js";
import { ASK } from "./sign/ask.js";
import { t, ui, w } from "./i18n.js";

const OWN = { od: "ଓଡ଼ିଆ", hi: "हिन्दी", en: "English", bn: "বাংলা", gu: "ગુજરાતી", kn: "ಕನ್ನಡ", ml: "മലയാളം", mr: "मराठी", pa: "ਪੰਜਾਬੀ", ta: "தமிழ்", te: "తెలుగు" };
const IN = { hi: w("in Hindi"), kn: w("in Kannada"), en: w("in English") };
const tag = (l) => (l === "od" ? "or" : l), calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
let picked = null; // the language chosen on the page itself, which outlives the redraw that changing language brings

/** An answer from the example meeting, and the empty line of someone who has not given one. */
export const answer = (a, sub, wait) => signature({ who: a.who, sub, pen: ink(a.voice), shape: a.shape, src: a.audio, text: a.text, ...(wait == null ? {} : { draw: 0.7, wait }) });
export const unsigned = (who, sub) => signature({ who, sub });

// ---------------------------------------------------------------- the stamp: one drawing and two shadows
const out = (k) => 1 - (1 - k) ** 3, drop = (k) => k ** 3, both = (k) => (k < 0.5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2);
function stamper(desk, page, slot) {
  const pic = (n) => h("img", { src: `/static/sign/${n}.webp`, alt: "" }), near = pic("near"), far = pic("far"), shade = h("div.shade", { "aria-hidden": "true" }, near, far), tool = h("div.tool", { "aria-hidden": "true" }, pic("tool"));
  const at = { x: 0, y: 0, up: 0, turn: 0 };
  let tall = 0, sound = null;
  const place = () => {
    tool.style.transform = `translate(${at.x - tool.offsetWidth / 2}px, ${at.y - tall * 0.672 - at.up * 0.1535 * tall}px) rotate(${at.turn}deg)`;
    shade.style.transform = `translate(${at.x - shade.offsetWidth / 2}px, ${at.y - tall * 0.672}px)`;
    far.style.opacity = Math.min(1, at.up / 1.1); near.style.opacity = Math.max(0, 1 - at.up / 0.7);
  };
  const home = () => {
    const wide = page.offsetWidth, rtl = document.documentElement.dir === "rtl", narrow = matchMedia("(max-width: 1080px)").matches;
    const in_ = narrow ? tall * 0.36 : innerWidth < 1360 ? 92 : 56;
    return { x: rtl ? in_ : wide - in_, y: narrow ? -tall * 0.02 : innerHeight < 820 ? 146 : 164 };
  };
  const target = () => { const s = slot.getBoundingClientRect(), d = desk.getBoundingClientRect(); return { x: s.left + s.width / 2 - d.left, y: s.top + s.height / 2 - d.top }; };
  const go = (to, ms, ease) => {
    if (calm() || !tool.isConnected) { Object.assign(at, to); place(); return Promise.resolve(); }
    const from = { ...at }, t0 = performance.now();
    return new Promise((done) => { const step = (n) => { const k = Math.min(1, Math.max(0, (n - t0) / ms)); for (const p in to) at[p] = from[p] + (to[p] - from[p]) * ease(k); place(); k < 1 ? requestAnimationFrame(step) : done(); }; requestAnimationFrame(step); });
  };
  function knock(soft) { // wood, on paper, on a table
    thud();
    try {
      const c = (sound ||= new AudioContext()), t0 = c.currentTime, o = c.createOscillator(), g = c.createGain(), n = c.createBufferSource(), b = c.createBuffer(1, 2400, c.sampleRate), f = c.createBiquadFilter(), v = c.createGain();
      b.getChannelData(0).forEach((_, i, a) => { a[i] = (Math.random() * 2 - 1) * (1 - i / 2400) ** 3; });
      o.frequency.setValueAtTime(150, t0); o.frequency.exponentialRampToValueAtTime(52, t0 + 0.09); g.gain.setValueAtTime(soft ? 0.1 : 0.5, t0); g.gain.exponentialRampToValueAtTime(0.001, t0 + 0.16);
      f.type = "lowpass"; f.frequency.value = 1500; v.gain.value = soft ? 0.06 : 0.3; n.buffer = b;
      o.connect(g).connect(c.destination); n.connect(f).connect(v).connect(c.destination); o.start(t0); o.stop(t0 + 0.2); n.start(t0);
    } catch { /* it is only a sound */ }
  }
  return {
    parts: [shade, tool],
    settle() { tall = tool.offsetHeight; Object.assign(at, home(), { up: 0, turn: 0 }); place(); },
    /** Comes down, stops short of the paper, shakes its head and goes back. `stopped` runs when it stops. */
    async refuse(stopped) {
      await go({ up: 1.05, turn: -5 }, 200, out); await go({ ...target(), turn: 3 }, 460, both); await go({ up: 0.42, turn: 0 }, 170, out);
      knock(true); stopped();
      for (const turn of [-4, 4, -3, 0]) await go({ turn }, 85, both);
      await sleep(calm() ? 0 : 420); await go({ up: 1.05 }, 200, out); await go({ ...home(), turn: -4 }, 480, both); await go({ up: 0, turn: 0 }, 200, drop);
    },
    async press(kind) {
      await go({ up: 1.1, turn: -5 }, 200, out); await go({ ...target(), turn: 2 }, 460, both); await go({ up: 0, turn: 0 }, 120, drop);
      knock(); slot.replaceChildren(stamp(kind, { full: kind === "agreed" })); // everyone else has already said yes
      await sleep(calm() ? 0 : 190); await go({ up: 1.1, turn: 4 }, 240, out); await go({ ...home(), turn: -4 }, 520, both); await go({ up: 0, turn: 0 }, 200, drop);
    },
  };
}

// ---------------------------------------------------------------- listening to the visitor, on this page only
async function listen(box) {
  const path = box.querySelector("path"), wide = Math.min(300, box.offsetWidth), levels = [];
  let mic = null, top = 0.02;
  const draw = () => path.setAttribute("d", stroke(levels.map((v) => 99 * Math.min(1, v / top)), wide));
  box.classList.add("has");
  try { mic = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { /* no microphone, or not allowed: the line is drawn without one, and says so */ }
  if (!mic) { top = 1; for (let i = 0; i < 34; i++) { levels.push(Math.max(0.1, Math.abs(Math.sin(i * 0.33) * Math.sin(i * 0.13 + 1)))); draw(); await sleep(calm() ? 0 : 26); } return false; }
  const c = new AudioContext(), ear = c.createAnalyser(), buf = new Float32Array((ear.fftSize = 1024));
  await c.resume();
  c.createMediaStreamSource(mic).connect(ear);
  let spoke = 0, quiet = 0;
  for (let i = 0; i < 90 && !(spoke > 5 && quiet > 14); i++) {
    await sleep(40);
    ear.getFloatTimeDomainData(buf);
    const v = Math.sqrt(buf.reduce((a, x) => a + x * x, 0) / buf.length);
    if (v > 0.018) { spoke++; quiet = 0; } else if (spoke) quiet++;
    if (spoke) { levels.push(v); top = Math.max(top, v); draw(); }
  }
  mic.getTracks().forEach((x) => x.stop());
  c.close();
  levels.length -= Math.min(quiet, levels.length);
  draw();
  return spoke > 0;
}

// ---------------------------------------------------------------- the page on the desk
/** `sample` promises the example's answers. Returns the desk, ready to be put on the page. */
export function signing(sample, first) {
  const mine = ui.split("-")[0], known0 = picked === mine;
  let known = known0, lang = known ? mine : mine === "od" ? "ml" : "od", busy = false, asked = false; // `asked`: the page is waiting for them to say what the yes was for
  const button = (cls, label, onclick) => h("button.btn" + cls, { type: "button", onclick }, label);
  const question = h("div.question", { "aria-live": "polite" }), note = h("p.verdict-note", { "aria-live": "polite" }), names = h("div.sigs"), keys = h("div.sign-keys"), slot = h("div.slot", { "aria-live": "polite" });
  const you = h("div.sig.you", { style: { "--pen": "var(--ink)" } }, svg("svg", { class: "signed", "aria-hidden": "true" }, svg("path", {})), h("span.sig-hint", {}, t("Your voice goes here. It never leaves this page.")), h("span.sig-who", {}, h("b", {}, t("You"))));
  const page = h("section.leaf" + (known ? ".known" : ""), { "aria-label": t("A decision waiting for your answer") }, h("p.from", {}, "Shanti Heights"), question, note,
    h("div.tongue-row", { role: "group", "aria-label": t("Hear it in your language") }, Object.entries(OWN).map(([l, own]) => h("button", { type: "button", lang: tag(l), "aria-pressed": String(l === lang), onclick: act(() => pick(l)) }, own))), names, h("div.sign-foot", {}, keys, slot));
  const near = () => { if (page.querySelector(".tongue-row").getBoundingClientRect().top < 90) page.querySelector(".tongue-row").scrollIntoView({ block: "center", behavior: calm() ? "auto" : "smooth" }); }; // on a phone the languages may have scrolled away
  const desk = h("div.desk-top", {}, page), tool = stamper(desk, page, slot);
  desk.append(...tool.parts);
  const say = (text, bad) => { note.textContent = text; note.classList.toggle("no", !!bad); };
  const ask = () => { const [what, q] = ASK[lang], [a, sum, b] = what.split(/((?:₹\s?)?18,000)/); question.replaceChildren(h("h2", { lang: tag(lang) }, a, h("b", {}, sum), b), h("p", { lang: tag(lang) }, q)); };
  const pick = async (l) => { if (asked) return hear(`/static/sign/ask-${l}.mp3`); if (busy) return; picked = l; hear(`/static/sign/ask-${l}.mp3`); if (l === mine) return begin(true); await choose(l + "-IN"); };
  const choices = () => keys.replaceChildren(button(".yes", t("Say yes"), () => reply("agreed")), button("", t("Say no"), () => reply("disputed")), known ? "" : h("button.plain", { type: "button", onclick: () => { picked = lang; begin(true, lang); } }, t("I can read this")));
  function begin(understood, as = understood ? mine : lang) {
    known = understood; lang = as; busy = false;
    page.classList.toggle("known", known); page.classList.remove("stuck"); slot.replaceChildren(); you.classList.remove("has", "pencil"); you.querySelector("path").setAttribute("d", "");
    page.querySelectorAll(".tongue-row button").forEach((b, i) => b.setAttribute("aria-pressed", String(Object.keys(OWN)[i] === lang)));
    ask(); choices(); say(known ? t("Now you know what you are saying yes or no to") : t("Everyone else has said yes. Do you agree?"));
  }
  /** A yes is in pencil until they know what it was for. The wrong ones are what people really mix up: who pays, and what for. */
  const whatFor = () => new Promise((done) => {
    you.classList.add("pencil");
    asked = true;
    say(t("Your yes is in pencil. What did you say yes to?"));
    const pickOne = (right, label) => button(".for", label, async (e) => {
      keys.querySelectorAll("button").forEach((b) => (b.disabled = true));
      if (right) { asked = false; you.classList.remove("pencil"); return done(); }
      e.currentTarget.classList.add("wrong");
      await tool.refuse(() => { page.classList.remove("stuck"); void page.offsetWidth; page.classList.add("stuck"); say(t("That is not what was read out, so your yes stays in pencil. Try again"), true); });
      keys.querySelectorAll("button:not(.wrong)").forEach((b) => (b.disabled = false));
    });
    keys.replaceChildren(pickOne(false, t("₹18,000 from every home")), pickOne(true, t("Repairing the lift, up to ₹18,000")), pickOne(false, t("A new lift")));
  });
  async function reply(kind) {
    if (busy) return;
    busy = true;
    hush();
    keys.querySelectorAll("button").forEach((b) => (b.disabled = true));
    if (!known) {
      await tool.refuse(() => { page.classList.remove("stuck"); void page.offsetWidth; page.classList.add("stuck"); say(kind === "agreed" ? t("Yes to what? All you could read was ₹18,000. Hear it in your language first") : t("No to what? All you could read was ₹18,000. Hear it in your language first"), true); near(); });
      busy = false;
      return choices();
    }
    const live = keys.children[kind === "agreed" ? 0 : 1];
    live.classList.add("live"); live.textContent = t("Say it now");
    const heard = await listen(you);
    live.textContent = t("Signed");
    if (kind === "agreed") await whatFor();
    if (!heard) you.querySelector(".sig-who").replaceChildren(h("b", {}, t("You")), " ", h("i", {}, t("drawn without a microphone")));
    await tool.press(kind);
    say(kind === "agreed" ? t("All four said yes, and all four could say what it was for") : t("Three said yes and you said no, so it is not settled"), kind !== "agreed");
    keys.replaceChildren(button("", t("Start again"), () => { picked = null; lang = mine === "od" ? "ml" : "od"; begin(false); }));
    busy = false;
  }
  names.append(you);
  sample.then((s) => names.prepend(...(s.answers || []).filter((a) => a.point === 0).map((a, i) => answer(a, t(IN[a.lang.split("-")[0]]), first ? 0.35 + i * 0.28 : null))));
  begin(known, lang);
  const settle = () => { if (!page.isConnected) return removeEventListener("resize", settle); if (!busy || asked) tool.settle(); };
  addEventListener("resize", settle);
  requestAnimationFrame(settle);
  document.fonts?.ready.then(settle);
  return desk;
}
