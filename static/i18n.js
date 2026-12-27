// Every word on every page, in the reader's language. English sentences are the keys; static/words/<code>.json holds
// the rest. Those files are made by `python -m app.words` and can be corrected by hand: it never overwrites a line.
let dict = {};
export let ui = "en-IN";

/** The words for `s` in the reader's language. {name} is filled from `vars`. */
export const t = (s, vars) => (dict[s] || s).replaceAll("Faisla", brand()).replace(/\{(\w+)\}/g, (all, k) => vars?.[k] ?? all);
/** Marks words that are looked up later with t(), so app/words.py finds them. */
export const w = (s) => s;

export async function setLang(code) {
  if (code === ui && (code === "en-IN" || Object.keys(dict).length)) return;
  if (code !== "en-IN") {
    const r = await fetch(`/static/words/${code}.json`).catch(() => null);
    dict = r?.ok ? await r.json() : {};
  } else dict = {};
  ui = code;
  document.documentElement.lang = code.split("-")[0];
  document.documentElement.dir = code === "ur-IN" ? "rtl" : "ltr";
}

/** One message in somebody else's language, for the organiser to send them. */
export async function sayIn(code, lines, vars) {
  const r = code === "en-IN" ? null : await fetch(`/static/words/${code}.json`).catch(() => null), own = r?.ok ? await r.json().catch(() => ({})) : {};
  return lines.map((s) => (own[s] || s).replaceAll("Faisla", BRAND[code] || "Faisla").replace(/\{(\w+)\}/g, (all, k) => vars?.[k] ?? all));
}

/** A few words in the visitor's own language, on a page that is written in somebody else's. */
export async function inTheirs(codes, ...lines) {
  const code = firstLang(codes);
  const r = code === "en-IN" ? null : await fetch(`/static/words/${code}.json`).catch(() => null);
  const own = r?.ok ? await r.json().catch(() => ({})) : {};
  return { code, words: lines.map((s) => own[s] || s) };
}

/** What this person chose before, or the first of their phone's languages that we have, or English. */
export function firstLang(codes) {
  const kept = recall("lang");
  if (codes.includes(kept)) return kept;
  for (const l of navigator.languages || []) {
    const two = l.split("-")[0].replace(/^or$/, "od");
    const hit = codes.find((c) => c.split("-")[0] === two);
    if (hit) return hit;
  }
  return "en-IN";
}
export const recall = (k) => { try { return JSON.parse(localStorage.getItem("faisla." + k)); } catch { return null; } };
export const remember = (k, v) => { try { localStorage.setItem("faisla." + k, JSON.stringify(v)); } catch { /* private window: nothing is remembered */ } };

/** The name of the app, as it is written in each script. */
const BRAND = { "hi-IN": "फ़ैसला", "mr-IN": "फैसला", "ne-IN": "फैसला", "mai-IN": "फैसला", "kok-IN": "फैसला", "bn-IN": "ফয়সালা", "as-IN": "ফয়চালা", "gu-IN": "ફેંસલો", "pa-IN": "ਫ਼ੈਸਲਾ",
  "kn-IN": "ಫೈಸ್ಲಾ", "ta-IN": "ஃபைஸ்லா", "te-IN": "ఫైస్లా", "ml-IN": "ഫൈസ്‌ല", "od-IN": "ଫୈସଲା", "ur-IN": "فیصلہ" };
export const brand = () => BRAND[ui] || "Faisla";

// Dates in the reader's language, with the digits everyone can read.
const tag = (l) => ({ "od-IN": "or-IN", "kok-IN": "kok-IN" }[l] || l) + "-u-nu-latn";
export const date = (iso, opts, l = ui) => new Date(iso + "T00:00").toLocaleDateString(tag(l), opts);
