// Shared pieces: DOM helper, API calls, the audio player, recording, and the stationery (stamps, slips, quotes).
// All text goes in as text nodes, never as HTML.
import { t, ui, brand, date, recall, remember, setLang, w } from "./i18n.js";
export const app = document.getElementById("app");
const toastBox = document.getElementById("toast");
export const CONFIG = {};

export function h(tag, props, ...kids) {
  const [name, ...cls] = tag.split(".");
  return fill(document.createElement(name || "div"), cls, props, kids);
}
export function svg(tag, props, ...kids) {
  return fill(document.createElementNS("http://www.w3.org/2000/svg", tag), [], props, kids);
}
function fill(el, cls, props, kids) {
  if (cls.length) el.setAttribute("class", cls.join(" "));
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style") for (const [p, x] of Object.entries(v)) p.startsWith("--") ? el.style.setProperty(p, x) : (el.style[p] = x);
    else if (k === "value") el.value = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter((k) => k != null && k !== false));
  return el;
}
export const show = (...kids) => { app.replaceChildren(...kids.flat(9).filter(Boolean)); };
export const toast = (msg) => { toastBox.textContent = msg; clearTimeout(toast.t); toast.t = setTimeout(() => (toastBox.textContent = ""), 5000); };
export const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));

export async function api(path, opts = {}) {
  if (opts.json) opts = { ...opts, body: JSON.stringify(opts.json), headers: { "Content-Type": "application/json" } };
  let r;
  try { r = await fetch("/api" + path, opts); } catch { throw new Error(t("No connection. Check the internet, then try again.")); }
  const body = await r.text().then((s) => JSON.parse(s, unnamed)).catch(() => ({}));
  if (!r.ok) throw complaint(r.status, body);
  return body;
}
/** A voice nobody has named yet is "Voice 2" on the server. */
const unnamed = (key, v) => (key === "who" || key === "label") && /^Voice \d+$/.test(v) ? t("Voice {n}", { n: v.slice(6) }) : v;
const complaint = (status, body) => Object.assign(new Error(body.say ? t(body.say, body.vars) : t("Something in the form is missing. Check it and try again.")), { status });
/** Sends a big file and says how much has gone. fetch() cannot report that. */
export const upload = (path, form, progress) => new Promise((ok, no) => {
  const x = new XMLHttpRequest();
  x.open("POST", "/api" + path);
  x.responseType = "json";
  x.upload.onprogress = (e) => e.lengthComputable && progress(e.loaded / e.total);
  x.onload = () => (x.status < 300 ? ok(x.response) : no(complaint(x.status, x.response || {})));
  x.onerror = () => no(new Error(t("No connection. Check the internet, then try again.")));
  x.send(form);
});
export const act = (fn) => async (e) => {
  e?.preventDefault?.();
  const b = e?.submitter || e?.currentTarget;
  if (b) b.disabled = true;
  try { await fn(e); } catch (err) { toast(err.message); } finally { if (b) b.disabled = false; }
};

// ---------------------------------------------------------------- words and dates
export const day = (iso, l = ui) => date(iso, { day: "numeric", month: "long", year: "numeric" }, l);
export const part = date;
export const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
export const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
export const lang = (code) => CONFIG.langs.find((l) => l.code === code) || { own: code, name: code };
export const langPicker = (value, props = {}) => {
  const s = h("select", props, CONFIG.langs.map((l) => h("option", { value: l.code }, l.own === l.name ? l.name : `${l.own} (${l.name})`)));
  s.value = value;
  return s;
};
/** The first letter of a language's own name, so you can see at a glance who hears what. */
export function glyph(code) {
  const own = lang(code).own;
  const first = window.Intl?.Segmenter ? [...new Intl.Segmenter(code, { granularity: "grapheme" }).segment(own)][0].segment : [...own][0];
  return h("span.glyph", { title: lang(code).name, "aria-hidden": "true" }, first);
}
/** Each voice keeps one ink colour everywhere it appears. */
const INKS = ["#2a4fb8", "#8a3a9e", "#0b7a8a", "#b04a16", "#4d5670", "#a02c63", "#5a6b12", "#5b45c4"];
/** The same colours as dyed thread, for the woven border on red cloth. */
const THREADS = ["#9dbdff", "#e6a6f2", "#74dbd8", "#ffb075", "#eef1fa", "#ff9fc6", "#d6e56b", "#c1b1ff"];
const nth = (list, i) => list[((i % list.length) + list.length) % list.length];
export const ink = (i) => nth(INKS, i);
export const thread = (i) => nth(THREADS, i);

// ---------------------------------------------------------------- stationery
export const WORD = { agreed: w("Agreed"), disputed: w("Disputed"), open: w("Left open"), done: w("Done") };
const HINDI = { agreed: "तय हुआ", disputed: "असहमति", open: "बाकी है", done: "हो गया" };
/** A rubber stamp, in two languages as office stamps are: the reader's own, with English under it.
    `land` presses it down: used only when a stamp has just been given. */
export const stamp = (kind, { land, wait = 0 } = {}) => {
  const own = ui === "en-IN" ? HINDI[kind] : t(WORD[kind]);
  return h("span.stamp." + kind + (land ? ".land" : ""), { style: { "--wait": wait + "ms", "--fit": Math.max(0.66, Math.min(1, 8.5 / own.length)) } }, h("span", { lang: ui === "en-IN" ? "hi" : null }, own), h("small", { lang: "en" }, WORD[kind]));
};
export const mini = (kind) => h("span.mini." + kind, { "aria-hidden": "true" }, { agreed: "✓", disputed: "✕", open: "?" }[kind]);
export const thud = () => { try { if (navigator.userActivation?.hasBeenActive) navigator.vibrate?.(18); } catch { /* not every phone allows it */ } };

/** The meeting as a handloom border. Every person is a thread: a diamond for each turn they took, as long as they spoke.
    Two people talking at once are woven through each other. Under each decision runs a temple motif: whole where the
    group agreed, broken where it did not, an outline where the matter was left open. */
export function cloth(c, cls = "") {
  const wide = c.slots.length, mid = 10, paths = {}, gold = "#f6b91f";
  const cell = (colour, x, y) => x < wide && (paths[colour] ||= []).push(`M${x + 0.06} ${y + 0.09}h.88v.82h-.88z`);
  for (let a = 0; a < wide; ) {
    let b = a;
    while (b < wide && c.slots[b] === c.slots[a]) b++;
    if (c.slots[a] < 0) { for (let x = a; x < b; x += 3) cell("#c65a68", x, mid); a = b; continue; }
    const pieces = Math.max(1, Math.round((b - a) / 17)); // a long turn is a row of diamonds, not one flat bar
    for (let n = 0; n < pieces; n++) {
      const from = a + Math.round(((b - a) * n) / pieces), to = a + Math.round(((b - a) * (n + 1)) / pieces), peak = Math.min(8, Math.ceil((to - from) / 2) - 1);
      for (let x = from; x < to; x++) {
        const tall = Math.min(8, Math.min(x - from, to - 1 - x) + (peak < 2 ? 1 : 0));
        for (let y = -tall; y <= tall; y++) {
          const ring = tall - Math.abs(y); // rings one inside the other: edge, gap, body, gap, gold heart
          if (peak > 3 && (ring === 1 || (peak > 6 && ring === 5))) continue;
          cell(c.over[x] >= 0 && (x + y) % 2 ? thread(c.over[x]) : ring > 5 || (peak > 3 && peak < 7 && ring > peak - 2) ? gold : thread(c.slots[x]), x, mid + y);
        }
      }
    }
    a = b;
  }
  for (let x = 0; x < wide; x++) { if (x % 4 < 3) cell(gold, x, 0); cell(gold, x, 26); }
  for (const [kind, from, to] of c.marks) {
    const width = Math.max(10, Math.round((to - from + 1) / 10) * 10), start = Math.max(0, Math.min(wide - width, from));
    for (let x = start; x < start + width; x++) {
      const at = (x - start) % 10, tall = Math.min(at, 9 - at) + 1, broken = kind === "disputed";
      if (broken && (at === 4 || at === 5)) continue; // split down the middle, one half pushed up
      for (let y = 0; y < tall; y++) if (kind !== "open" || y === tall - 1) cell(broken ? "#ffffff" : gold, x, 25 - y - (broken && at > 5 ? 2 : 0));
    }
  }
  return svg("svg", { viewBox: `0 0 ${wide} 27`, preserveAspectRatio: "none", class: ("woven " + cls).trim(), "aria-hidden": "true" }, Object.entries(paths).map(([colour, d]) => svg("path", { d: d.join(""), fill: colour })));
}
/** One person's turns only, or a border for when there is no meeting to draw yet. */
export const onlyVoice = (c, i) => cloth({ slots: c.slots.map((s) => (s === i ? s : -1)), over: c.over.map(() => -1), marks: [] });
export const plainCloth = (cls) => cloth({ slots: Array.from({ length: 240 }, (_, i) => Math.floor(i / 17) % 4), over: Array(240).fill(-1), marks: [] }, cls);

/** फ़, hung from the ruled line as Devanagari letters are. Its dot is the diamond a reed pen makes. */
const FA = "M-120 523V619H1010V523H539V385Q592 427 641 426Q669 425 737 364Q805 302 833 260Q866 209 824 121Q783 33 722 -5L624 68Q677 95 716 168Q757 247 734 291Q710 335 623 308Q581 294 539 250V-55L415 1V133Q349 71 297 71Q281 71 264 76Q247 82 228 95Q209 108 195 118Q181 129 160 150Q138 172 128 182Q117 193 94 218Q72 242 66 248Q60 254 60 523ZM185 208Q228 166 302 196Q376 226 415 292V523H183Z";
export const mark = () => svg("svg", { viewBox: "0 14 64 46", "aria-hidden": "true", class: "mark" }, svg("path", { d: FA, transform: "translate(6.9 50.5) scale(.0565 -.0565)", fill: "currentColor" }), svg("path", { d: "M19 46.2l6.4 6.4L19 59l-6.4-6.4z", class: "nukta" }));
export const logo = () => h("a.brand", { href: "/", "aria-label": "Faisla" }, mark(), h("span", {}, brand()));

/** The panel of languages, set like the one on a rupee note: every language in its own letters. */
export const languages = (pick) => h("div.languages", { role: "group", "aria-label": t("Language") }, CONFIG.langs.map((l) =>
  h("button", { type: "button", lang: l.code.split("-")[0], title: l.name, "aria-pressed": String(l.code === ui), onclick: act(() => pick(l.code)) }, l.own)));
let changed = async () => {};
/** What to do when someone picks another language on this page. */
export const onLang = (fn) => (changed = fn);
export async function choose(code) {
  if (document.querySelector("[data-busy]")) throw new Error(t("Finish or send what you have started here first, then change the language."));
  remember("lang", code);
  await setLang(code);
  await changed(code);
}
export const langButton = (pick = choose) => h("button.lang", { type: "button", "aria-label": t("Change the language of this page"), onclick: () => {
  const d = ask(h("div.stack", {}, h("h2", {}, t("Read this page in")), languages(async (code) => { d.close(); await pick(code); })));
} }, glyph(ui), h("span", {}, lang(ui).own));

/** Who is logged in on this browser, and the pages they kept. Most people are not, and need not be. */
let mine;
export const me = (again) => (mine = (!again && mine) || api("/me").catch(() => ({ name: null })));
export const loginButton = () => { const a = h("a.account", { href: "/login" }, t("Log in")); me().then((x) => { if (x.name) { a.href = "/"; a.textContent = x.name; } }); return a; };

/** Every box closes the same three ways: the cross in its corner, Escape, or a tap outside it. Once something is typed in it, a stray tap outside no longer throws that away. */
export function ask(...kids) {
  const d = h("dialog", {}, kids, h("button.cross", { type: "button", "aria-label": t("Close"), title: t("Close"), onclick: () => d.close() }, icon("shut")));
  let typed = false;
  d.addEventListener("input", () => (typed = true));
  d.addEventListener("close", () => { halt(); d.remove(); });
  d.addEventListener("click", (e) => e.target === d && !typed && d.close());
  document.body.append(d);
  d.showModal();
  return d;
}
export function sure(question, detail, label, fn) {
  const d = ask(h("div.stack", {}, h("h2", {}, question), h("p", {}, detail), h("div.row", {},
    h("button.main", { type: "button", onclick: act(async () => { await fn(); d.close(); }) }, label), h("button", { type: "button", onclick: () => d.close() }, t("Keep it")))));
}
export const copy = async (words) => { try { await navigator.clipboard.writeText(words); toast(t("Copied.")); } catch { toast(t("Could not copy. Select the text and copy it.")); } };

/** What was said, line by line. While its clip plays, the highlighter runs along the words in time with the voice. */
export function said(quote, label, { voices = {}, still, open, meaning } = {}) {
  if (!quote.length) return null;
  const last = quote.at(-1); // the line that settled it is the one on show while the rest is folded away
  const lines = quote.map((q) => h("p", { style: { "--pen": voices[q.who], "--d": Math.max(0.3, q.e - q.s) + "s" } }, q.who ? h("b", {}, q.who + " ") : null, h("mark", {}, q.text),
    q.renamed ? h("span.means", {}, t("The organiser changed the name on this line on {date}.", { date: day(new Date(q.renamed * 1000).toISOString().slice(0, 10)) })) : null));
  // The words stay as they were spoken. This adds what they mean, for someone who does not know that language.
  const explain = meaning && h("button.plain", { type: "button", onclick: act(async () => {
    const { lines: means } = await api(meaning, { method: "POST" });
    let any = false;
    means.forEach((m, i) => { if (m && m.trim() !== quote[i].text.trim()) { any = true; lines[i].append(h("span.means", { lang: ui.split("-")[0] }, m)); } });
    explain.replaceWith(...(any ? [] : [h("p.soft", {}, t("This is already in your language."))]));
  }) }, t("What does this mean in {language}?", { language: lang(ui).own }));
  const box = h("details.quote" + (still ? ".still" : ""), { open }, h("summary", {}, h("span.peek", { dir: "auto", style: { "--pen": voices[last.who] } }, last.who ? h("b", {}, last.who + " ") : null, last.text), h("span.more", {}, h("span.when-shut", {}, label), h("span.when-open", {}, t("Show less")))), h("div.said", {}, lines, explain));
  box.follow = (t) => {
    if (t != null) box.open = true;
    quote.forEach((q, i) => lines[i].classList.toggle("on", t != null && t >= q.s - 0.05));
  };
  return box;
}

/** The proof beside what it proves: a key to hear it, and the first words of it to read. */
export const evidence = (play, box) => (play || box ? h("div.evidence", {}, play, box) : null);

/** A pink slip. The stub says when; the body says who and what. */
export function slip({ due, due_date, late }, ...body) {
  const stub = due_date ? [h("b", {}, part(due_date, { day: "numeric" })), part(due_date, { month: "short" }), late ? h("span.lateword", {}, t("Late")) : null] : due || t("No date");
  return h("div.slip", {}, h("div.stub" + (late ? ".late" : ""), {}, stub), h("div.slip-body", {}, body));
}

// ---------------------------------------------------------------- one player for the whole page
const ICON = { play: "M7 4v16l13-8z", stop: "M6 5h4v14H6zM14 5h4v14h-4z", mic: "M12 15a4 4 0 0 0 4-4V6a4 4 0 0 0-8 0v5a4 4 0 0 0 4 4zm7-4a7 7 0 0 1-6 6.9V21h-2v-3.1A7 7 0 0 1 5 11h2a5 5 0 0 0 10 0z", square: "M6 6h12v12H6z",
  back: "M12 5v14L3 12zM21 5v14l-9-7z", on: "M12 5v14l9-7zM3 5v14l9-7z", next: "M4 5v14l11-7zM17 5h3v14h-3z", pen: "M4 20l1-4.6L16.2 4.2a1.5 1.5 0 0 1 2.1 0l1.5 1.5a1.5 1.5 0 0 1 0 2.1L8.6 19z", left: "M14.7 5 16.1 6.4 10.5 12l5.6 5.6-1.4 1.4-7-7z", menu: "M4 6h16v2H4zM4 11h16v2H4zM4 16h16v2H4z", shut: "M6.4 5 12 10.6 17.6 5 19 6.4 13.4 12l5.6 5.6-1.4 1.4-5.6-5.6L6.4 19 5 17.6l5.6-5.6L5 6.4z" };
export const icon = (n) => svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" }, svg("path", { d: ICON[n] }));
const player = new Audio();
const ticks = new Map();
let now = null, deck = null;
/** Calls fn(seconds into the meeting, or null when nothing plays) for as long as `el` is on the page. */
export const onTick = (el, fn) => ticks.set(el, fn);
export const isPlaying = () => !!now && !player.paused;
const tell = (t) => { now?.follow?.(t, player); for (const [el, fn] of ticks) el.isConnected ? fn(t) : ticks.delete(el); };
function face(b, on) { b.classList.toggle("playing", on); b.replaceChildren(icon(on ? "stop" : "play"), h("span", {}, on ? b.dataset.pause : b.dataset.play)); }
export function halt() { if (!now) return; tell(null); face(now.b, false); now = null; player.pause(); deck?.box.remove(); deck = null; }
player.addEventListener("ended", () => { if (!now) return; const was = now; tell(null); face(now.b, false); deck?.draw(); setTimeout(() => now === was && player.ended && !deck?.box.matches(":hover, :focus-within") && halt(), 5000); });
player.addEventListener("error", () => { if (now) { halt(); toast(t("This audio could not be played.")); } });
for (const e of ["play", "pause"]) player.addEventListener(e, () => { if (!now) return; face(now.b, e === "play"); deck?.draw(); if (e === "play") loop(); });
player.addEventListener("seeked", () => { if (now) { deck?.draw(); if (!player.ended) tell(now.base + player.currentTime); } });
function loop() { if (!now || player.paused || now.busy) return; const mine = (now.busy = {}); (function step() { if (now?.busy !== mine) return; if (player.paused) { now.busy = null; return; } tell(now.base + player.currentTime); deck?.draw(); requestAnimationFrame(step); })(); }
const toggle = () => (player.paused ? player.play().catch(() => {}) : player.pause());

/** How fast recordings play. Slower helps someone who half follows a language; faster helps whoever sat through the meeting. The choice is kept. */
const SPEEDS = [0.75, 1, 1.5, 2];
export const speed = () => (SPEEDS.includes(recall("speed")) ? recall("speed") : 1);
export function speeds(set) {
  const box = h("div.speeds", { role: "group", "aria-label": t("Speed") }, SPEEDS.map((n) => h("button", { type: "button", "aria-pressed": String(n === speed()), "aria-label": t("Speed {n}", { n }), onclick: () => {
    remember("speed", n);
    [...box.children].forEach((b, i) => b.setAttribute("aria-pressed", String(SPEEDS[i] === n)));
    set(n);
  } }, h("span", { dir: "ltr" }, n + "×"))));
  return box;
}
const pace = (n) => { player.defaultPlaybackRate = player.playbackRate = n; document.documentElement.style.setProperty("--pace", n); };

/** The tape deck at the foot of the page. It comes up with whatever is playing: hold it, go back, skip ahead, slow it down. `stops` are moments worth skipping to. */
function tape(label, stops) {
  const reel = () => h("i.reel", { "aria-hidden": "true" }), at = h("span.at", { dir: "ltr" }, "0:00"), long = h("span.at", { dir: "ltr" });
  const slide = h("input", { type: "range", min: 0, max: 1, step: "any", value: 0, "aria-label": t("Place in the recording"), oninput: () => { player.currentTime = +slide.value; } });
  const key = (name, words, fn, cls = "") => h("button.key" + cls, { type: "button", "aria-label": words, title: words, onclick: fn }, icon(name));
  const skip = (n) => () => { player.currentTime = Math.max(0, Math.min((player.duration || 0) - 0.05, player.currentTime + n)); };
  const hold = key("stop", t("Pause"), toggle, ".hold"), title = h("p.tape-name", { dir: "auto" }, label);
  const next = stops && h("button.key.nextstop", { type: "button", onclick: () => { const s = stops.find((x) => x.at > player.currentTime + 0.5); if (s) player.currentTime = s.at; else player.currentTime = stops[0].at; if (player.paused) toggle(); } }, icon("next"), h("span", {}, t("Next decision")));
  const marks = h("div.tape-marks", { "aria-hidden": "true" }), scale = () => {
    if (!Number.isFinite(player.duration)) return;
    slide.max = player.duration; long.textContent = clock(player.duration);
    marks.replaceChildren(...(stops || []).map((s) => h("i." + s.is, { style: { insetInlineStart: (100 * s.at) / player.duration + "%" } })));
  };
  const box = h("section.deck.noprint", { "aria-label": t("Now playing") },
    h("div.cassette", {}, reel(), title, reel()),
    h("div.track", {}, at, h("div.slide", {}, slide, marks), long),
    h("div.keys", {}, key("back", t("Back 10 seconds"), skip(-10)), hold, key("on", t("Forward 10 seconds"), skip(10)), next, speeds(pace)),
    key("shut", t("Close the player"), halt, ".shut"));
  let shown = null;
  const draw = () => {
    const s = player.currentTime, held = player.paused, part = player.duration ? s / player.duration : 0;
    if (document.activeElement !== slide || !held) slide.value = s;
    slide.setAttribute("aria-valuetext", clock(s));
    at.textContent = clock(s);
    box.style.setProperty("--part", part);
    if (shown !== held) { shown = held; box.classList.toggle("held", held); hold.replaceChildren(icon(held ? "play" : "stop")); hold.setAttribute("aria-label", held ? t("Play") : t("Pause")); hold.title = held ? t("Play") : t("Pause"); }
    const name = stops?.findLast((x) => x.at <= s + 0.3 && s < x.to + 0.3)?.title || label;
    if (title.textContent !== name) title.textContent = name;
  };
  player.onloadedmetadata = scale; player.ondurationchange = scale;
  return { box, draw };
}
if ("mediaSession" in navigator) for (const [k, fn] of [["play", toggle], ["pause", toggle], ["seekbackward", () => (player.currentTime -= 10)], ["seekforward", () => (player.currentTime += 10)]]) try { navigator.mediaSession.setActionHandler(k, () => now && fn()); } catch { /* an older phone */ }

/** `quote` lines carry meeting times; a clip starts 0.4 s before its first line. Pressing it again holds the place. */
export function playButton(url, label, { cls = "", pause = t("Pause"), quote, follow, name, stops } = {}) {
  const b = h("button.play" + cls, { type: "button", "data-play": label, "data-pause": pause, onclick: () => {
    if (now?.b === b) return toggle();
    halt();
    now = { b, base: quote?.length ? Math.max(0, quote[0].s - 0.4) : 0, follow };
    deck = tape(name || label, stops);
    (b.closest("dialog") || document.body).append(deck.box);
    if ("mediaSession" in navigator && window.MediaMetadata) navigator.mediaSession.metadata = new MediaMetadata({ title: name || label, artist: brand() });
    player.src = typeof url === "function" ? url() : url;
    pace(speed());
    player.play().catch(() => {});
  } });
  b.seek = (s) => { if (now?.b !== b) b.click(); const go = () => { player.currentTime = s; if (player.paused) player.play().catch(() => {}); }; player.readyState ? go() : player.addEventListener("loadedmetadata", go, { once: true }); };
  face(b, false);
  return b;
}
/** The real shape of a voice note, drawn from its audio. Falls back to nothing if the browser cannot decode it. */
export async function drawWave(url, box, count = 52) {
  const blob = await (await fetch(url)).blob();
  const audio = await new OfflineAudioContext(1, 1, 22050).decodeAudioData(await blob.arrayBuffer());
  const data = audio.getChannelData(0), step = Math.floor(data.length / count);
  const peaks = Array.from({ length: count }, (_, i) => { let m = 0; for (let j = i * step; j < (i + 1) * step; j += 7) m = Math.max(m, Math.abs(data[j])); return m; });
  const top = Math.max(...peaks, 0.01);
  const bars = peaks.map((p) => h("i", { style: { height: Math.max(6, (100 * p) / top) + "%" } }));
  box.replaceChildren(...bars, h("span", {}, clock(audio.duration)));
  return { url: URL.createObjectURL(blob), follow: (t) => bars.forEach((b, i) => b.classList.toggle("past", t != null && i / count <= t / audio.duration)) };
}

// ---------------------------------------------------------------- recording
export const canRecord = () => !!(navigator.mediaDevices?.getUserMedia && window.MediaRecorder);
/** Records, and weaves the live level onto `paper`, the way the finished meeting will look.
    `keep` is handed each second of sound as it comes. `quiet(true)` means the room can hardly be heard. `cut` runs if a phone call takes the microphone. */
export async function startRecording(paper, { keep, quiet, cut } = {}) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true } });
  const type = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"].find((x) => MediaRecorder.isTypeSupported(x));
  const rec = new MediaRecorder(stream, type ? { mimeType: type } : {});
  const parts = [];
  rec.ondataavailable = (e) => { if (e.data.size) { parts.push(e.data); keep?.(e.data, parts.length); } };
  const lock = await navigator.wakeLock?.request("screen").catch(() => null);
  let stopDrawing = () => {};
  try { stopDrawing = trace(stream, paper, quiet); } catch { /* the drawing is a comfort; recording matters more */ }
  const done = new Promise((ok) => (rec.onstop = () => { stopDrawing(); stream.getTracks().forEach((x) => x.stop()); lock?.release?.(); ok(new Blob(parts, { type: rec.mimeType })); }));
  stream.getTracks()[0].addEventListener("ended", () => rec.state !== "inactive" && cut?.());
  rec.start(1000);
  return { type: rec.mimeType, stop: () => { if (rec.state !== "inactive") rec.stop(); return done; } };
}
function trace(stream, paper, quiet) {
  const ctx = new AudioContext(), ear = ctx.createAnalyser(), buf = new Float32Array(1024), levels = [];
  ctx.createMediaStreamSource(stream).connect(ear);
  const c = paper.getContext("2d"), scale = devicePixelRatio || 1;
  const timer = setInterval(() => {
    ear.getFloatTimeDomainData(buf);
    levels.push(Math.min(1, Math.sqrt(buf.reduce((a, x) => a + x * x, 0) / buf.length) * 5));
    if (quiet && levels.length % 11 === 0 && levels.length > 60) quiet(Math.max(...levels.slice(-60)) < 0.02);
    const wide = (paper.width = paper.clientWidth * scale), tall = (paper.height = paper.clientHeight * scale), cell = 7 * scale, mid = tall / 2, most = Math.floor(mid / cell - 0.5);
    levels.slice(-Math.ceil(wide / cell)).reverse().forEach((l, i) => {
      const up = Math.round(Math.sqrt(l) * most);
      for (let y = -up; y <= up; y++) {
        if (up > 2 && up - Math.abs(y) === 1) continue; // the hollow ring that makes it look woven
        c.fillStyle = y || up < 3 ? "#ffd9b8" : "#f6b91f";
        c.fillRect(wide - (i + 1) * cell, mid + (y - 0.5) * cell, cell * 0.88, cell * 0.84);
      }
    });
    if (levels.length > 2000) levels.splice(0, 1000);
  }, 90);
  return () => { clearInterval(timer); ctx.close(); };
}

// ---------------------------------------------------------------- a recording is kept on this phone until it is safely sent
const shelf = () => new Promise((ok, no) => {
  const r = indexedDB.open("faisla", 1);
  r.onupgradeneeded = () => r.result.createObjectStore("parts");
  r.onsuccess = () => ok(r.result);
  r.onerror = () => no(r.error);
});
const onShelf = async (mode, fn) => { try { const db = await shelf(); return await new Promise((ok, no) => { const x = db.transaction("parts", mode), q = fn(x.objectStore("parts")); x.oncomplete = () => { ok(q?.result); db.close(); }; x.onerror = () => no(x.error); }); } catch { return null; /* private window or full phone: recording still works, only the safety copy is missing */ } };
const span = (key) => IDBKeyRange.bound([key, 0], [key, 1e9]);
export const safe = {
  put: (key, n, part) => onShelf("readwrite", (s) => s.put(part, [key, n])),
  clear: (key) => onShelf("readwrite", (s) => s.delete(span(key))),
  async get(key) { const parts = await onShelf("readonly", (s) => s.getAll(span(key))); return parts?.length ? new Blob(parts, { type: parts[0].type }) : null; },
};

/** The browser's own file button speaks the phone's language, not the reader's. This one is ours. */
export function filePick(input) {
  const name = h("span.soft", {}, t("Nothing chosen yet"));
  for (const e of ["change", "cleared"]) input.addEventListener(e, () => { name.textContent = input.files[0]?.name || t("Nothing chosen yet"); });
  return h("span.filepick", {}, input, h("span.fake", {}, t("Choose a file")), name);
}
