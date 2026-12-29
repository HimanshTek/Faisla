// Every screen except the front page: setting up, the organiser's desk, one meeting, and each member's letters.
import { castBar, keepLink, loginPage } from "./desk.js";
import { CONFIG, NO_MIC, names, act, api, app, ask, canRecord, choose, clock, cloth, copy, day, drawWave, evidence, filePick, glyph, h, halt, hear, hush, icon, isPlaying, lang, langButton, langPicker, ink, mini, onLang, onlyVoice, onTick, part,
  plainCloth, playButton, safe, said, SAYS, show, signature, sleep, slip, stamp, startRecording, sure, thread, thud, toast, today, upload, verdict, WORD } from "./lib.js";
import { firstLang, recall, remember, sayIn, setLang, t, ui, w } from "./i18n.js";
import { facts } from "./facts.js";
import { home } from "./home.js";
import { book, gather, openPart, settle, travel, turn, up, wayBack, whereFrom } from "./nav.js";
import { nextMeeting } from "./plan.js";
import { saveCopy, saveNote } from "./save.js";

let timer;
let stamped = null; // what was just stamped, so only that stamp comes down: a point id, or "all"
const WORKING = ["transcribing", "suggesting", "analysing", "publishing"];
function poll(on, fn) { clearTimeout(timer); if (on) timer = setTimeout(() => (document.querySelector("dialog, [data-busy]") || isPlaying() ? poll(true, fn) : fn().catch(() => poll(true, fn))), 4000); }
const noKey = () => h("p.note", {}, t("Recording is switched off: this server has no Sarvam API key yet. You can still look around the example."));
const q = () => "?lang=" + ui;
/** The top of one part: its name, the one number worth knowing hung in the margin, and what can be done with the whole of it. */
const top = (title, { fig, tools } = {}) => h("div.top", {}, h("h2", {}, fig ? h("b.fig", {}, fig, " ") : null, h("span", {}, title)), tools ? h("div.tools.noprint", {}, tools) : null);
const button = (cls, label, onclick, props = {}) => h("button" + cls, { type: "button", onclick, ...props }, label);

// ---------------------------------------------------------------- set up a group
const DRAFT = "faisla.draft"; // names typed so far, kept in this tab only, so that looking at another page does not lose them
const draft = () => { try { return JSON.parse(sessionStorage.getItem(DRAFT)); } catch { return null; } };
function newGroup(kept = draft()) {
  document.title = t("Set up your group") + ", Faisla";
  const title = h("h1", {}, kept?.name || t("Your group’s name"));
  const list = h("div.rollcall");
  const rows = () => [...list.children].map((r) => ({ name: r.querySelector("[name=name]").value.trim(), lang: r.querySelector("select").value, about: r.querySelector("[name=about]").value.trim() }));
  const add = (x = {}, focus) => {
    const r = h("div", {}, h("label", {}, h("span", {}, t("Name")), h("input", { name: "name", maxlength: 60, autocomplete: "off", value: x.name || "" })),
      h("label", {}, h("span", {}, t("Their language")), langPicker(x.lang || (ui === "en-IN" ? "hi-IN" : ui), { name: "lang" })),
      h("label", {}, h("span", {}, t("About them (optional)")), h("input", { name: "about", maxlength: 160, autocomplete: "off", value: x.about || "", placeholder: list.children.length ? null : t("Flat 304, uses a wheelchair") })));
    list.append(r);
    if (focus) r.querySelector("input").focus();
  };
  kept?.members.length ? kept.members.forEach((m) => add(m)) : [0, 1, 2].forEach(() => add());
  const name = h("input", { required: true, maxlength: 80, value: kept?.name || "", placeholder: "Shanti Heights", oninput: () => (title.textContent = name.value.trim() || t("Your group’s name")) });
  const main = langPicker(kept?.main || (ui === "en-IN" ? "hi-IN" : ui));
  const now = () => ({ name: name.value, main: main.value, members: rows() });
  onLang(() => newGroup(now()));
  const save = act(async () => {
    const { token } = await api("/groups", { method: "POST", json: { name: name.value, lang: main.value, members: rows().filter((m) => m.name) } });
    form.remove();
    sessionStorage.removeItem(DRAFT);
    location.replace("/g/" + token); // going back from the new register skips the filled-in form
  });
  // Say the names instead of typing them. They go into the form to be checked, never straight into the register.
  const speak = CONFIG.live && canRecord() ? h("div.saynames", {}, h("p", {}, t("Or say them: “Meena speaks Hindi and is the secretary. Raman speaks Tamil and uses a wheelchair.”")),
    talk(t("Say who is in the group"), async (blob) => {
      const f = new FormData();
      f.append("file", blob, "names"); f.append("lang", main.value);
      const { people } = await api("/roll", { method: "POST", body: f });
      rows().forEach((x, i) => !x.name && list.children[i]?.setAttribute("data-empty", ""));
      list.querySelectorAll("[data-empty]").forEach((x) => x.remove());
      people.forEach((x) => add(x));
      toast(t("Check the spelling of each name, then save."));
    })) : null;
  const free = CONFIG.forgets ? h("p.note", {}, h("strong", {}, t("This free site does not keep groups for long.")), " ", t("It deletes them when it restarts, which can happen after 15 minutes without visitors. You can save a copy of your register after each meeting.")) : null;
  const form = h("form", { onsubmit: save, oninput: () => { try { sessionStorage.setItem(DRAFT, JSON.stringify(now())); } catch { /* private window */ } } }, free,
      h("div.two", {}, h("label", {}, t("Group name"), name), h("label", {}, t("Language to read out in meetings"), main, h("span.hint", {}, t("Each meeting can open with the jobs that are still pending, read aloud in this language.")))),
      h("div.gap", {}, h("h2", {}, t("Who is in it?")), h("p.soft", {}, t("Include people who often miss meetings. For each one, choose the language they understand best. They can still mix languages when they speak."))),
      speak, list,
      h("div.row", {}, h("button.main", {}, t("Save and add a meeting")), button(".plain", t("Add another person"), () => add({}, true))),
      h("div.gap", {}, h("h2", {}, t("Before you trust it with a meeting"))), facts());
  show(book({ kind: ".cover-open", back: whereFrom(), label: [title, h("p", {}, t("Register of meetings"))], body: form }));
}

/** A small recorder for a few spoken sentences: tap, speak, tap. */
function talk(label, send) {
  const box = h("div.stack.wide");
  const idle = () => { delete box.dataset.busy; box.replaceChildren(h("button.main.big", { type: "button", onclick: start }, icon("mic"), label)); };
  const start = act(async () => {
    let rec, limit;
    const paper = h("canvas");
    const stop = async () => {
      clearTimeout(limit);
      const blob = await rec.stop();
      box.replaceChildren(h("p", { role: "status" }, t("Listening to what you said…")));
      try { if ((await send(blob, box)) !== false) idle(); } catch (e) { toast(e.message); idle(); }
    };
    halt(); hush();
    box.dataset.busy = 1;
    box.replaceChildren(h("div.roll", {}, paper), h("button.main.big", { type: "button", onclick: stop }, icon("square"), t("Stop and send")));
    try { rec = await startRecording(paper, { cut: stop }); } catch { idle(); box.append(h("p.flag", { role: "status" }, t(NO_MIC))); return; }
    limit = setTimeout(stop, 28000);
  });
  idle();
  return box;
}

/** A live talk with the voice agent about the newest letter. Closing the box ends it. */
async function talkItOver(base, code) {
  const { converse } = await import("./talk.js");
  const lamp = h("div.lamp", { "aria-hidden": "true" }, glyph(code)), status = h("p", { role: "status" }, t("Connecting…")), lines = h("div.stack.lines"), stop = new AbortController();
  let said = 0;
  const close = button(".main", t("End the talk"), () => { stop.abort(); d.close(); }), WORDS = { listening: t("Go ahead, it is listening."), speaking: t("Speaking…") };
  halt();
  const d = ask(h("div.stack.talking", {}, h("h2", {}, t("Talk about this letter")), h("div.person", {}, lamp, status), lines,
    h("p.small.soft", {}, t("An AI voice from Sarvam answers. It knows only this record. To answer for a job or a decision, use the buttons on your page.")), h("div.row", {}, close)));
  d.addEventListener("close", () => stop.abort());
  const over = (words) => { lamp.className = "lamp"; status.textContent = words; close.replaceChildren(t("Close")); };
  converse(() => api(base + "/talk", { method: "POST" }), {
    signal: stop.signal,
    state: (s) => { lamp.className = "lamp " + s; status.textContent = WORDS[s]; },
    line: (role, words) => {
      // It answers at the first pause. If the person was not finished, it stops and hears them again: only the whole question and the whole answer stay.
      let last = lines.lastElementChild;
      if (role === "user" && last && !last.matches(".mine") && Date.now() - said < 4000) { last.remove(); last = lines.lastElementChild; }
      if (role === "user" && last?.matches(".mine") && words.startsWith(last.textContent.replace(/[\s.?!।]+$/, ""))) last.remove();
      said = Date.now();
      const p = h("p.says" + (role === "user" ? ".mine" : ""), { dir: "auto" }, words);
      lines.append(p);
      lines.scrollTop += p.getBoundingClientRect().top - lines.getBoundingClientRect().top; // a long answer is read from its beginning
    },
    ended: (why) => over(why === "time" ? t("Time is up. You can start again.") : why === "broken" ? t("The talk was cut off. Try again, or listen to your letter.") : t("The talk has ended.")),
  }).catch((e) => over(e.name === "NotAllowedError" || e.name === "NotFoundError" ? t(NO_MIC) : e.message));
}

/** Looks again every few seconds while `el` is on the page and `fn` says more is coming. Redraws only its own corner, so nothing half-typed is lost. */
const watch = (el, fn) => setTimeout(async () => { if (el.isConnected && (isPlaying() || await fn().catch(() => true))) watch(el, fn); }, 4000);
/** A date as it stands in the margin of a register. */
const dated = (iso) => h("span.dated", { "aria-hidden": "true" }, h("b", {}, part(iso, { day: "numeric" })), part(iso, { month: "short" }));
const when = (seconds) => day(new Date(seconds * 1000).toISOString().slice(0, 10));

// ---------------------------------------------------------------- what was changed after the letters went out
/** As in a paper register: one line through the old words, so they can still be read. */
const struck = (x) => h("p.struck", {}, h("s", {}, x.status ? h("b", {}, t(WORD[x.status]) + ": ") : x.who ? h("b", {}, x.who + ": ") : null, x.title || x.task, x.due_date || x.due ? `, ${x.due_date ? day(x.due_date) : x.due}` : ""));
const history = (x) => [x.added ? h("p.changed", {}, t("The organiser added this on {date}, after the letters went out.", { date: when(x.added) })) : null,
  x.given ? h("p.changed", {}, t("The organiser gave you this job on {date}, after the letters went out.", { date: when(x.given) })) : null,
  x.before.map((b) => h("div.changed", {}, h("p", {}, t("The organiser changed this on {date}. Before that, it said:", { date: when(b.on) })), struck(b)))];
const removed = (x) => [struck(x), h("p.changed", {}, t("The organiser removed this on {date}, after the letters went out.", { date: when(x.on) }))];
const removedPoint = (p) => h("li.gone", {}, stamp(p.status), h("div.entry", {}, removed({ ...p, status: null })));

// ---------------------------------------------------------------- what each person answered to a decision
const PENCIL = new Set(["pencil", "mixed"]);
/** What was different when somebody said a decision back: first as they read it, then as the organiser does. */
const DIFFERS = { matter: w("That sounds like another matter."), amount: w("The amount or the date you said is not the one written here."), outcome: w("That is not how this matter stands."), vague: w("That does not say yet what the matter is.") };
const MIXUP = { matter: w("That is another matter. Talk to them."), amount: w("The amount or the date is different. Talk to them."), outcome: w("They have it the wrong way round. Talk to them.") };
const MINE = { accept: w("You said yes"), disagree: w("You said no"), question: w("You asked a question") };
let signedNow = null; // the decision just signed, so only that signature writes itself

/** Ask about earlier meetings by voice or by typing. What comes back is the record itself with its stamp and its sound, never a sentence made up by a model. */
function askRecord(base, open) {
  const out = h("div", { "aria-live": "polite" }), words = h("input", { maxlength: 300, placeholder: t("What did we decide about parking?") });
  const entry = (x) => {
    const box = said(x.quote, t("Read what was said"), { still: !x.has_audio }), from = `${x.meeting_title}, ${day(x.held_on)}`;
    const proof = [h("p.soft.small", {}, open ? h("a", { href: open(x.meeting) }, from) : from),
      evidence(x.has_audio && x.quote.length ? playButton(`/api${base}/clip/${x.kind}/${x.id}.mp3`, t("Hear the moment"), { name: x.title, quote: x.quote, follow: (s) => box.follow(s) }) : null, box)];
    return h("li", {}, x.kind === "point" ? h("div.entry", {}, stamp(x.status), h("h3", {}, x.title), x.detail ? h("p", {}, x.detail) : null, proof)
      : slip({ ...x, late: x.status === "pending" && x.due_date && x.due_date < today() }, h("h3", {}, x.title), h("p", {}, h("strong", {}, x.who || t("Nobody yet"))), x.status === "done" ? stamp("done") : null, proof));
  };
  const put = async (name, value) => {
    const f = new FormData();
    f.append("lang", ui); f.append(name, value, ...(name === "file" ? ["question"] : []));
    halt();
    const { asked, found } = await api(base + "/ask", { method: "POST", body: f });
    words.value = asked;
    out.replaceChildren(found.length ? h("ul.entries.found", {}, found.map(entry)) : h("p", {}, t("Nothing in the register is about that. Ask in other words, or look through the meetings.")));
  };
  return h("div.asking-box.noprint", {}, top(t("Ask about past meetings")), h("div.stack", {},
    canRecord() ? talk(t("Ask by voice"), (blob) => put("file", blob)) : null,
    h("form.inline", { onsubmit: act(async () => { if (!words.value.trim()) throw new Error(t("Say or type a question.")); await put("text", words.value); }) }, h("label", {}, t("Or type a question, in any language"), words), h("button", {}, t("Find it"))), out));
}

/** One person's news for everyone: said once, heard by each member in their own language. */
function announce(token, g) {
  const base = "/g/" + token, list = h("ul.rows");
  const own = h("input", { type: "checkbox", onchange: () => mic.replaceChildren(own.checked ? talk(t("Say your message"), send) : "") }), mic = h("div");
  const who = h("select", { onchange: () => (tongue.value = g.members.find((m) => m.id === +who.value).lang) }, g.members.map((m) => h("option", { value: m.id }, m.name))), tongue = langPicker(g.members[0].lang);
  const refresh = async () => { g.messages = (await api(base + q())).messages; draw(); return g.messages.some((n) => n.status === "working"); };
  const send = async (blob) => {
    const f = new FormData();
    f.append("file", blob, "message"); f.append("member_id", who.value); f.append("lang", tongue.value); f.append("own", "true");
    await api(base + "/messages", { method: "POST", body: f });
    await refresh(); watch(list, refresh);
    toast(t("Saved. It goes to everyone’s page in a minute or two."));
  };
  const draw = () => list.replaceChildren(...g.messages.map((n) => h("li.stack", {}, h("p", {}, h("strong", {}, n.name), h("br"), h("span.soft.small", {}, when(n.created))), h("p", { dir: "auto", lang: n.lang }, n.text),
    n.status === "working" ? h("p.state", { role: "status" }, t("Putting this into everyone’s language")) : n.status === "error" ? h("p.flag", {}, t("This could not be put into every language. Delete it and say it again.")) : null,
    h("div.row", {}, playButton(`/api${base}/messages/${n.id}/${n.lang}.mp3`, t("Listen"), { cls: ".plain", name: t("A message from {name}", { name: n.name }) }),
      button(".plain.danger", t("Delete"), () => sure(t("Delete this message?"), t("It will disappear from everyone’s page."), t("Delete it"), async () => { await api(`${base}/messages/${n.id}`, { method: "DELETE" }); halt(); await refresh(); }), { "aria-label": t("Delete the message from {name}", { name: n.name }) })))));
  draw();
  if (g.messages.some((n) => n.status === "working")) watch(list, refresh);
  return h("section.noprint.tell", {}, h("h3", {}, t("Tell everyone something")), h("div.stack", {}, h("p", {}, t("Say it once, in under 30 seconds. Each person hears it on their page in their own language, in your voice where that is possible.")),
    CONFIG.live && canRecord() ? h("div.stack", {}, h("label", {}, t("Who is speaking?"), who), h("label", {}, t("Language you will speak"), tongue),
      h("label.check", {}, own, h("span", {}, t("This is my own voice. AI may use it to say this message in other languages."))), mic) : null, list));
}

// ---------------------------------------------------------------- the organiser's desk
async function group(token) {
  const here = location.pathname, g = await api("/g/" + token + q());
  if (location.pathname !== here) return; // they have moved on
  document.title = g.name + ", Faisla";
  if (!g.example) remember("registers", [{ token, name: g.name, of: g.members.map((m) => m.token) }, ...(recall("registers") || []).filter((r) => r.token !== token)].slice(0, 12));
  const base = "/g/" + token, reload = () => group(token);
  onLang(reload);
  const pending = g.promises.filter((p) => p.status === "pending"), done = g.promises.filter((p) => p.status === "done");
  const set = (p, json) => act(async (e) => {
    const body = e.currentTarget.closest(".slip-body");
    await api(`${base}/promises/${p.id}`, { method: "PATCH", json });
    if (json.status === "done") { body.append(stamp("done", { land: true })); thud(); await sleep(850); }
    await reload();
  });
  const speaks = (id) => g.members.find((m) => m.id === id)?.lang;

  const INTENT = { done: w("{name} says it is done."), not_yet: w("{name} says it is not done yet."), cannot: w("{name} says they cannot do it."), other: w("{name} answered.") };
  const promise = (p) => {
    const late = p.status === "pending" && p.due_date && p.due_date < g.today;
    return h("li" + (p.status === "done" ? ".kept" : ""), {}, slip({ ...p, late }, h("div.slip-main", {},
      h("h3", {}, p.task),
      h("div.person", {}, p.member_id ? glyph(speaks(p.member_id)) : null, h("p", {}, h("strong", {}, p.who || t("Nobody yet")), h("br"), h("span.soft.small", {}, `${p.source === "page" ? t("From the old register") : p.meeting}, ${part(p.held_on, { day: "numeric", month: "long" })}`)),
        p.has_audio ? playButton(`/api${base}/clip/promise/${p.id}.mp3`, t("Hear the promise"), { cls: ".plain", name: p.task }) : null),
      !p.accepted && p.status === "pending" ? h("p.flag", {}, p.who ? t("{name} did not clearly say yes to this.", { name: p.who }) : t("Nobody clearly said yes to this.")) : null,
      p.last_word ? h("p.says", {}, t(INTENT[p.last_word.intent] || INTENT.other, { name: p.who || t("Someone") }), p.last_word.said ? ` “${p.last_word.said}”` : null) : null),
      h("div.slip-acts", {},
        p.status === "pending" ? [button("", t("Mark as done"), set(p, { status: "done" })), p.who ? button(".plain", t("Write a reminder"), act(() => remind(p))) : null]
          : button(".plain", t("Not done after all"), set(p, { status: "pending" }))),
      p.status === "done" ? stamp("done") : null));
  };
  async function remind(p) {
    const r = await api(`${base}/promises/${p.id}/remind`, { method: "POST" });
    ask(h("div.stack", {}, h("h2", {}, t("Reminder for {name}", { name: r.who })), h("p.message", { dir: "auto" }, r.text),
      h("div.row", {}, h("a.btn.main", { href: "https://wa.me/?text=" + encodeURIComponent(r.text), target: "_blank", rel: "noopener" }, t("Send on WhatsApp")),
        button("", t("Copy"), () => copy(r.text)))));
  }
  const readOut = act(async () => {
    const a = await api(base + "/agenda", { method: "POST" });
    ask(h("div.stack", {}, h("h2", {}, t("Read this out first")), h("p.message", { lang: a.lang, dir: "auto" }, a.text),
      a.audio ? h("div.row", {}, playButton(a.audio, t("Play it aloud"), { cls: ".main" })) : null));
  });

  const STATE = { transcribing: w("Writing down what was said"), suggesting: w("Telling the voices apart"), naming: w("Needs you: name the voices"), analysing: w("Finding the decisions"),
    review: w("Needs you: check the stamps"), publishing: w("Making the voice notes"), error: w("Stopped") };
  const meeting = (m) => h("li.meeting", {}, dated(m.held_on), h("a.open", { href: `/g/${token}/meeting/${m.id}` }, h("h3", {}, m.title), h("span.soft", {}, day(m.held_on))),
    m.stamps ? h("div.minis", { role: "img", "aria-label": m.stamps.split(",").map((s) => t(WORD[s])).join(", ") }, m.stamps.split(",").map(mini)) : null,
    STATE[m.status] ? h("p.state" + (["naming", "review", "error"].includes(m.status) ? ".flag" : ""), {}, t(STATE[m.status])) : null,
    m.cloth ? h("div.band", {}, cloth(m.cloth)) : null);

  const adding = CONFIG.live ? addMeeting(token, g) : noKey();
  const waits = g.meetings.filter((m) => ["naming", "review"].includes(m.status)).map((m) => h("a.needs", { href: `/g/${token}/meeting/${m.id}` }, icon("stamp"), h("span", {}, h("strong", {}, t(STATE[m.status])), h("span", {}, m.title))));
  const asking = g.asking.map((x) => h("a.needs", { href: `/g/${token}/meeting/${x.meeting_id}#p${x.point_id}` }, icon("ask"), h("span", {}, h("strong", {}, x.why === "mixed" ? t("{name} said yes, but to something else. Talk to them", { name: x.name }) : t("{name} has a question", { name: x.name })), h("span", { dir: "auto" }, x.said ? `“${x.said}”` : x.title))));
  const promises = [waits, asking, saveNote(token, g), top(pending.length ? t("Jobs still to do") : t("No jobs pending"), { fig: pending.length, tools: pending.length || g.contested ? button("", t("Open the next meeting with these"), readOut) : null }),
    pending.length ? h("ul.slips", {}, pending.map(promise)) : h("p.big-words", {}, g.promises.length ? t("Everything promised so far is done.") : t("When someone takes on a job in a meeting, their slip appears here and stays until it is done.")),
    done.length ? h("details.gap", {}, h("summary", {}, t("Done: {n}", { n: done.length })), h("ul.slips", {}, done.map(promise))) : null];
  const meetings = g.meetings.length ? [top(t("Meetings"), { fig: g.meetings.length, tools: g.meetings.some((m) => ["review", "ready"].includes(m.status)) ? button("", t("Save a copy"), saveCopy(token)) : null }), h("ul.held", {}, g.meetings.map(meeting))] : null;
  const question = CONFIG.live && g.meetings.some((m) => ["review", "publishing", "ready"].includes(m.status)) ? askRecord(base, (id) => `/g/${token}/meeting/${id}`) : null;
  const next = CONFIG.live && g.meetings.some((m) => m.status === "ready" && m.source === "audio") ? nextMeeting(token, g, { top, button }) : null;
  const folk = people(token, g, reload), news = g.members.length && (CONFIG.live || g.messages.length) ? announce(token, g) : null;
  const link = h("section.noprint", {}, h("h3", {}, t("Keep this link safe")),
    h("p", {}, t("Anyone with the link to this page can change the register, so do not post it in the group.")), g.example ? null : keepLink(token),
    h("div.row", {}, button(".plain", t("Copy my link"), () => copy(location.href)),
      button(".plain.danger", t("Delete this group"), () => sure(t("Delete {name}?", { name: g.name }), t("This deletes every recording, voice note, decision and reply. It cannot be undone."), t("Delete everything"), async () => {
        await api(base, { method: "DELETE" });
        remember("registers", (recall("registers") || []).filter((r) => r.token !== token));
        safe.clear(token);
        location.replace("/");
      }))));
  show(book({ back: wayBack("/", g.example ? t("Leave the example") : t("Home")), label: [h("h1", {}, g.name), h("p", {}, t("Register of meetings"))],
    over: g.example ? castBar({ organiser: token, people: g.members }, token) : null,
    views: [{ id: "promises", name: t("Jobs"), icon: "slips", body: promises, count: pending.length, first: g.meetings.length > 0 }, { id: "meetings", name: t("Meetings"), icon: "book", body: meetings }, { id: "next", name: t("Next meeting"), icon: "agenda", body: next, count: g.open }, { id: "record", name: t("Add a meeting"), icon: "mic", body: adding, key: true, first: !g.meetings.length },
      { id: "ask", name: t("Ask"), icon: "ask", body: question }, { id: "people", name: t("People"), icon: "people", body: [folk, h("div.pair", {}, news, link)] }],
    foot: g.example ? h("p", {}, g.example === 1
      ? t("This is an example with invented people and AI voices. The results came from running it through Faisla. It is your own copy, so try anything.")
      : t("This is an example with invented people, written by hand to show how Faisla looks. It has no audio yet. It is your own copy, so try anything.")) : null }));
  poll(g.meetings.some((m) => WORKING.includes(m.status)), reload);
}

/** The words that go with someone's link, in their own language: a bare address from nobody looks like a trick. */
const INVITE = [w("Hello {name}. This is your own page from {group}. After each meeting it tells you what was decided and asks if you agree. Open it here:"), w("Keep this link to yourself, because answers from it count as yours.")];
const SOON = w("Please answer today: this free site does not keep pages for long.");
async function share(m, group) {
  const link = `${location.origin}/m/${m.token}`, vars = { name: m.name, group }, say = CONFIG.forgets ? [...INVITE, SOON] : INVITE;
  const [open, ...rest] = await sayIn(m.lang, say, vars), keep = rest.join(" "), text = `${open}\n${link}\n\n${keep}`;
  ask(h("div.stack", {}, h("div.person", {}, glyph(m.lang), h("h2", {}, t("Letters for {name}", { name: m.name }))), h("p", {}, t("This page opens in {language}. Send it only to {name}, because answers from it count as theirs.", { name: m.name, language: lang(m.lang).own })),
    h("div.message", { lang: m.lang.split("-")[0], dir: m.lang === "ur-IN" ? "rtl" : "ltr" }, h("p", {}, open), h("p", { dir: "ltr" }, link), h("p", {}, keep)), m.lang === ui ? null : h("p.small", {}, t("What it says:"), " ", t(say[0], vars), " … ", say.slice(1).map((s) => t(s, vars)).join(" ")),
    h("div.row", {}, h("a.btn.main", { href: "https://wa.me/?text=" + encodeURIComponent(text), target: "_blank", rel: "noopener" }, t("Send on WhatsApp")), button("", t("Copy"), () => copy(text)),
      h("a.btn", { href: link + "#here", target: "_blank" }, t("Open it here"))), h("p.small", {}, t("No smartphone? Open it on this phone and hand it over. The record will say that the answer was given on your phone."))));
}

function people(token, g, reload) {
  const base = "/g/" + token;
  const edit = (m) => {
    const name = h("input", { required: true, maxlength: 60, value: m?.name || "" }), l = langPicker(m?.lang || g.lang), about = h("input", { maxlength: 160, value: m?.about || "", placeholder: t("Flat 304, uses a wheelchair") });
    const d = ask(h("form", { onsubmit: act(async () => {
      await api(base + "/members" + (m ? "/" + m.id : ""), { method: m ? "PUT" : "POST", json: { name: name.value, lang: l.value, about: about.value } });
      d.close(); await reload();
    }) }, h("h2", {}, m ? t("Change {name}", { name: m.name }) : t("Add a person")), h("label", {}, t("Name"), name), h("label", {}, t("Language they prefer"), l), h("label", {}, t("About them (optional)"), about),
      h("div.row", {}, h("button.main", {}, m ? t("Save changes") : t("Add person")), button("", t("Cancel"), () => d.close()),
        m ? button(".plain.danger", t("Remove"), () => { d.close(); sure(t("Remove {name}?", { name: m.name }), t("Their link stops working. Jobs they took on stay in the list without a name."), t("Remove"), async () => { await api(`${base}/members/${m.id}`, { method: "DELETE" }); await reload(); }); }) : null)));
  };
  return h("div", {}, top(t("People"), { fig: g.members.length, tools: button("", t("Add a person"), () => edit()) }),
    h("div", {}, g.members.length ? h("ul.folk", {}, g.members.map((m, i) => h("li", { style: { "--pen": ink(i) } }, glyph(m.lang), h("div", {}, h("h3", {}, m.name), h("p.soft", {}, [m.about, lang(m.lang).own].filter(Boolean).join(", "))), button("", t("Share their page"), act(() => share(m, g.name))),
      h("button.plain.pen", { type: "button", "aria-label": t("Change {name}", { name: m.name }), title: t("Change {name}", { name: m.name }), onclick: () => edit(m) }, icon("pen"))))) : h("p.big-words", {}, t("Add the people in this group, so each one gets their own letter."))));
}

/** A round red button, and a strip of cloth that weaves itself from the sound as it is recorded. */
function recorder({ idle, limit, before, done, keep }) {
  const paper = h("canvas"), roll = h("div.roll", {}, h("p", {}, idle)), box = h("div.recorder", {}), warn = h("p.flag.hearing", { role: "status" });
  let rec, tick, over;
  const start = h("button.recbtn", { type: "button", "aria-label": t("Start recording"), onclick: act(async () => {
    before?.();
    halt();
    const time = h("span.time", {}, "0:00");
    roll.replaceChildren(paper, time);
    over = false;
    try {
      rec = await startRecording(paper, { keep, quiet: (yes) => (warn.textContent = yes ? t("It is very quiet. Move the phone closer to the people talking.") : ""),
        cut: () => { finish(); toast(t("Another app took the microphone. What was recorded until then is safe.")); } });
    } catch { roll.replaceChildren(h("p", { role: "status" }, t(NO_MIC))); return; } // said here, so that it does not cover the other way in
    const t0 = Date.now();
    box.dataset.busy = 1;
    tick = setInterval(() => { const s = (Date.now() - t0) / 1000; time.textContent = clock(s); if (s > limit) finish(); }, 250);
    box.replaceChildren(stop, roll, warn);
    stop.focus();
  }) }, icon("mic"));
  const finish = async () => {
    if (over) return;
    over = true;
    clearInterval(tick);
    const blob = await rec.stop();
    delete box.dataset.busy;
    warn.textContent = "";
    box.replaceChildren(start, roll);
    start.setAttribute("aria-label", t("Record again"));
    done(blob, roll);
  };
  const stop = h("button.recbtn", { type: "button", "aria-label": t("Stop recording"), onclick: finish }, icon("square"));
  box.append(start, roll);
  return box;
}

function addMeeting(token, g) {
  let blob, touched = false;
  const base = "/g/" + token;
  const title = h("input", { required: true, maxlength: 120, value: t("Monthly meeting"), oninput: () => (touched = true) }), when = h("input", { type: "date", required: true, value: today(), max: today() });
  const count = h("input", { type: "number", min: 1, max: 20, inputmode: "numeric", placeholder: t("Not sure") });
  const consent = h("input", { type: "checkbox", required: true });
  const file = h("input", { type: "file", accept: "audio/*,video/mp4,video/webm,.m4a,.mp3,.wav,.ogg,.opus,.aac", onchange: () => { blob = null; sounds(!!file.files.length); past(!!file.files.length); } });
  const sounds = (yes) => { form.classList.toggle("has-sound", yes); if (yes) form.querySelector(".about-it").scrollIntoView({ block: "nearest", behavior: "smooth" }); }; // what is asked about a recording appears once there is one
  // The promise that everyone knew stands where it is needed: above the red button before a recording, and beside the last button for one made earlier.
  const words = h("span", {}, t("Everyone in the room knows this meeting is being recorded")), promise = h("label.check", {}, consent, words);
  const past = (yes) => { words.textContent = yes ? t("Everyone in the meeting knew that it was being recorded") : t("Everyone in the room knows this meeting is being recorded"); yes ? form.querySelector(".about-it > .row").before(promise) : waiting.after(promise); };
  const ready = (b, roll) => { past(false); blob = b; file.value = ""; file.dispatchEvent(new Event("cleared")); form.dataset.busy = 1; roll.replaceChildren(h("div.heard", {}, playButton(URL.createObjectURL(b), t("Listen to it"), { cls: ".gold" }), h("span", {}, t("Press the red button to record again.")))); sounds(true); };
  const rec = canRecord() ? recorder({ idle: t("Put the phone in the middle of the group. Up to {n} minutes.", { n: CONFIG.max_minutes }), limit: CONFIG.max_minutes * 60,
    before: () => {
      if (!consent.checked) { consent.focus(); throw new Error(t("First tell everyone they are being recorded, then tick the box.")); }
      safe.clear(token);
      remember("kept." + token, today());
    },
    keep: (piece, n) => safe.put(token, n, piece), done: ready }) : null;
  // A dead battery or a lost connection must not lose the meeting: it waits on this phone until it has been sent.
  const waiting = h("div");
  if (rec && !g.example) safe.get(token).then((b) => {
    if (!b) return;
    waiting.replaceChildren(h("div.note.row", {}, h("p", {}, t("A recording from {date} is still on this phone. It was never sent.", { date: day(recall("kept." + token) || today()) })),
      button(".main", t("Use it"), () => { ready(b, rec.querySelector(".roll")); when.value = recall("kept." + token) || today(); waiting.replaceChildren(); }),
      button(".plain", t("Delete it"), () => sure(t("Delete this recording?"), t("It is only on this phone, so it cannot be brought back."), t("Delete it"), async () => { await safe.clear(token); waiting.replaceChildren(); }))));
  });
  const example = button(".plain", t("No recording yet? Try it with our acted ward meeting"), act(async () => {
    const r = await fetch("/api/sample/ward/meeting.mp3");
    if (!r.ok) throw new Error(t("This audio could not be played."));
    past(false); blob = await r.blob(); file.value = ""; file.dispatchEvent(new Event("cleared")); consent.checked = true; title.value = t("Acted ward meeting"); touched = true; sounds(true);
    progress.textContent = t("The acted meeting is ready. Its five people are invented, so their voices will not match your group.");
  }));
  const progress = h("p", { role: "status" });
  const send = act(async () => {
    const f = blob || file.files[0];
    if (!f) throw new Error(t("Record the meeting or choose a recording first."));
    const d = new FormData();
    d.append("file", f, "meeting"); d.append("title", touched ? title.value : "Monthly meeting"); d.append("held_on", when.value); d.append("consent", consent.checked); d.append("lang", touched ? ui : "en-IN");
    if (count.value) d.append("num_speakers", count.value);
    try {
      const { id } = await upload(base + "/meetings", d, (x) => (progress.textContent = x < 1 ? t("Sending the recording: {n}%. Keep this page open.", { n: Math.round(x * 100) }) : t("Checking the recording…")));
      await safe.clear(token);
      delete form.dataset.busy;
      location.href = `/g/${token}/meeting/${id}`;
    } catch (e) {
      progress.textContent = "";
      throw blob ? new Error(`${e.message} ${t("Your recording is still here.")}`) : e;
    }
  });
  const form = h("form.new-meeting", { onsubmit: send, oninput: () => (form.dataset.busy = 1) }, waiting,
    promise, rec,
    h("label.or", {}, rec ? t("Or choose a recording you already have") : t("Choose a recording"), filePick(file)), g.example || g.meetings.length ? null : example,
    h("div.about-it", {}, h("div.two", {}, h("label", {}, t("Name of the meeting"), title), h("label", {}, t("Date"), when), h("label", {}, t("How many people spoke?"), count)),
    h("div.row", {}, h("button.gold", {}, t("Use this recording")), progress)));

  const photo = h("input", { type: "file", required: true, accept: "image/jpeg,image/png,application/pdf" }), pdate = h("input", { type: "date", required: true, max: today() }), plang = langPicker(g.lang);
  const page = h("form", { oninput: () => (page.dataset.busy = 1), onsubmit: act(async () => {
    const d = new FormData();
    d.append("file", photo.files[0]); d.append("held_on", pdate.value); d.append("lang", plang.value);
    toast(t("Reading the page. This can take a minute."));
    const { id } = await api(base + "/register", { method: "POST", body: d });
    delete page.dataset.busy;
    location.href = `/g/${token}/meeting/${id}`;
  }) }, h("p", {}, t("Photograph a page of your old minutes book. Jobs that were never finished get their own slips.")),
    h("label", {}, t("Photo or PDF"), filePick(photo)), h("div.two", {}, h("label", {}, t("Date of that meeting"), pdate), h("label", {}, t("Language on the page"), plang)), h("div.row", {}, h("button.main", {}, t("Read this page"))));
  return [top(t("Add a meeting")), g.example || g.meetings.length ? null : h("div.note", {}, h("p", {}, h("strong", {}, t("Keep this link safe"))), h("p", {}, t("Anyone with the link to this page can change the register, so do not post it in the group."))), form, h("details.sheet.noprint.old-page", {}, h("summary", {}, h("h3", {}, t("Add a page from your old register"))), page)];
}

// ---------------------------------------------------------------- one meeting
let before; // the state this page last showed, to know when the stamps have only just been given
async function meeting(token, id) {
  const here = location.pathname, [m, g] = await Promise.all([api(`/g/${token}/meetings/${id}${q()}`), api("/g/" + token + q())]);
  if (location.pathname !== here) return;
  document.title = m.title + ", Faisla";
  const base = `/g/${token}`, reload = () => meeting(token, id);
  onLang(reload);
  const working = WORKING.includes(m.status), again = act(async () => { await api(`${base}/meetings/${id}/retry`, { method: "POST" }); await reload(); });
  if (before === "analysing" && m.status === "review") stamped = "all";
  before = m.status;
  let body, views, banner;
  if (working) body = progress(m);
  else if (m.status === "error") body = h("div.stack.narrow", {}, h("p.note.bad", {}, t(m.error)), h("div.row", {}, button(".main", t("Try again"), again)));
  else if (m.status === "naming") body = voices(token, m, g, reload);
  else [banner, views] = record(token, m, g, reload, again);
  const woven = working || m.status === "error" || m.status === "naming" || m.source === "page" ? null : strip(m, jump, token);
  show(book({ back: wayBack(base, t("Back to {name}", { name: g.name })), label: [h("h1", {}, m.title), h("p", {}, day(m.held_on) + (m.seconds ? `, ${t("{n} min", { n: Math.max(1, Math.round(m.seconds / 60)) })}` : ""))],
    over: [woven, banner], views, body, foot: working ? null : h("p", {}, button(".plain.danger", t("Delete this meeting and its recording"), () => sure(t("Delete this meeting?"), t("This deletes the recording, its decisions and everyone’s voice notes. It cannot be undone.") + (m.status === "ready" && m.source === "audio" ? " " + t("Members will see that you deleted it, but not what was in it.") : ""), t("Delete meeting"), async () => { await api(`${base}/meetings/${id}`, { method: "DELETE" }); up(base); }))) }));
  stamped = null;
  poll(working, reload);
}

function progress(m) {
  const steps = m.status === "publishing" ? [["publishing", w("Writing each person’s letter in their language, and reading it aloud")]]
    : m.source === "page" ? [["analysing", w("Finding decisions and jobs on the page")]]
    : [["transcribing", w("Writing down what was said")], ["suggesting", w("Telling the voices apart")], ["naming", w("You check whose voice is whose")], ["analysing", w("Finding decisions, and checking each one")]];
  const at = steps.findIndex((s) => s[0] === m.status);
  return h("div.waiting-room", {}, h("div.band.loom", {}, m.cloth ? cloth(m.cloth) : plainCloth()), h("ol.steps", {}, steps.map(([, words], i) => h("li" + (i < at ? ".was" : i === at ? ".now" : ""), {}, t(words)))), h("p.soft", {}, t("You can close this page and come back.")));
}

const length = (m) => Math.max(m.seconds, ...m.lines.map((l) => l.e)) || 1;

/** What the quoted lines of a meeting mean, for the ones this reader could not read. Asked for once for each page. */
const inMine = (base, id) => api(`${base}/meetings/${id}/quotes${q()}`, { method: "POST" }).then((r) => r.means, () => ({}));
const meant = (known, words) => { const box = h("span.means", { dir: "auto" }); known.then((k) => (k[words] ? (box.textContent = k[words]) : box.remove())); return box; };

function voices(token, m, g, reload) {
  const picks = {}, known = inMine(`/g/${token}`, m.id);
  const pick = (v) => { const s = h("select", {}, h("option", { value: "", disabled: true }, t("Choose who this is")), g.members.map((x) => h("option", { value: x.id }, x.name)), h("option", { value: 0 }, t("Someone else, or not sure"))); s.value = v.member_id ?? ""; return (picks[v.voice] = s); };
  return h("form.whose", { "data-busy": 1, onsubmit: act(async (e) => {
    const blank = Object.values(picks).find((s) => !s.value);
    if (blank) { blank.focus(); throw new Error(t("Choose who each voice is first. If you cannot tell, choose “Someone else, or not sure”.")); }
    const chosen = Object.fromEntries(Object.entries(picks).map(([v, s]) => [v, +s.value || null]));
    delete e.target.dataset.busy;
    await api(`/g/${token}/meetings/${m.id}/voices`, { method: "POST", json: { voices: chosen } });
    halt(); await reload();
  }) }, h("h2", {}, t("Whose voice is this?")), h("p", {}, m.voices.some((v) => v.member_id)
      ? t("Faisla filled in a name where someone said it aloud. Listen, and correct any that are wrong. If one person was split into two voices, choose their name for both.")
      : t("Nobody said clearly who they are, so Faisla has not guessed. Listen to each voice and choose who it is. If one person was split into two voices, choose their name for both.")),
    h("ul.voices", {}, m.voices.map((v, i) => h("li", { style: { "--pen": ink(i) } }, m.cloth ? h("div.band.thin", {}, onlyVoice(m.cloth, i)) : null,
      m.has_audio ? playButton(`/api/g/${token}/voice/${m.id}/${encodeURIComponent(v.voice)}.mp3`, t("Listen to voice {n}", { n: i + 1 })) : h("strong", {}, t("Voice {n}", { n: i + 1 })), h("p", { dir: "auto" }, `“${v.says}”`, meant(known, v.says)), h("label", {}, t("This is"), pick(v))))),
    h("div.row", {}, h("button.main", {}, t("Find the decisions"))));
}

/** To a decision further down the page, playing the moment it was made. */
const jump = (p) => openPart("decisions", () => { const el = document.getElementById("p" + p.id); el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); el.focus({ preventScroll: true }); const b = el.querySelector(".play"); if (b && !b.classList.contains("playing")) b.click(); });
/** The meeting's own cloth, large. Tap a motif to hear that decision being made; a needle follows whatever is playing. */
function strip(m, jump, token) {
  if (!m.cloth) return null;
  const total = length(m), pc = (x) => (100 * x) / total + "%";
  const names = [...new Map(m.voices.map((v, i) => [v.label, i]))];
  const needle = h("i", { hidden: true });
  onTick(needle, (s) => { needle.hidden = s == null; if (s != null) needle.style.insetInlineStart = pc(Math.min(s, total)); });
  return h("figure.weave.noprint", {}, h("div.band", { dir: "ltr" }, cloth(m.cloth), needle, m.points.filter((p) => p.at).map((p) => h("button." + p.status, { type: "button", "aria-label": t("Go to: {title}", { title: p.title }), title: p.title, style: { left: pc(p.at[0]), width: pc(p.at[1] - p.at[0]) }, onclick: () => jump(p) }, mini(p.status)))),
    h("figcaption", {}, m.has_audio ? playButton(`/api/g/${token}/recording/${m.id}.mp3`, t("Hear the whole meeting"), { cls: ".main", name: m.title, follow: () => {}, stops: m.points.filter((p) => p.at).map((p) => ({ at: p.at[0], to: p.at[1], title: p.title, is: p.status })) }) : null,
      h("span.soft", {}, m.has_audio ? t("Who spoke when. Tap a motif to hear that decision being made.") : t("Who spoke when. Tap a motif to go to that decision.")), h("span.threads", {}, names.map(([name, i]) => h("span", { style: { "--thread": thread(i) } }, name)))));
}

/** The whole meeting in a few sentences: to read first, and to send to everyone. It is written once for each language. */
function inShort(token, m) {
  if (m.source === "page" || m.status !== "ready" || (!m.summary && !CONFIG.live && !m.stale)) return null;
  const box = h("div.short"), url = `/g/${token}/meetings/${m.id}/summary${q()}`;
  const put = (text) => {
    const no = m.points.filter((p) => p.status === "agreed").map((p) => [p, p.signs.filter((s) => s.intent === "disagree" && !s.old).map((s) => s.name)]).filter(([, who]) => who.length)
      .map(([p, who]) => t("Since the meeting, {names} said no to this: {title}", { names: names(who), title: p.title }));
    const words = [`*${m.title}*\n${day(m.held_on)}`, text, ...no].join("\n\n");
    box.replaceChildren(h("p", { dir: "auto" }, text), no.map((x) => h("p.since", {}, x)), h("div.row.noprint", {}, h("a.btn", { href: "https://wa.me/?text=" + encodeURIComponent(words), target: "_blank", rel: "noopener" }, t("Send on WhatsApp")), button(".plain", t("Copy"), () => copy(words))));
  };
  const write = () => {
    box.replaceChildren(h("p.soft", { role: "status" }, t("Writing the summary. It takes a few seconds.")));
    api(url, { method: "POST" }).then((r) => (r.text ? put(r.text) : whole.remove()), (e) => box.replaceChildren(h("p", {}, e.message), h("div.row", {}, button("", t("Try again"), write))));
  };
  const whole = h("section.lede", { "aria-label": t("Summary of the meeting") }, box);
  if (m.summary) put(m.summary);
  else if (m.stale) box.append(h("p.soft", {}, t("You changed the record. When you write the letters again, this summary is rewritten too.")));
  else write();
  return whole;
}

function record(token, m, g, reload, again) {
  const base = `/g/${token}`, live = CONFIG.live, page = m.source === "page", known = inMine(base, m.id);
  const pens = {};
  const seat = (id) => g.members.findIndex((x) => x.id === id); // one colour of ink for each person, wherever their words or their signature appear
  m.voices.forEach((v, i) => (pens[v.label] ??= ink(seat(v.member_id) < 0 ? g.members.length + i : seat(v.member_id))));
  const patch = (kind, id, json) => api(`${base}/${kind}/${id}`, { method: "PATCH", json: { ...json, lang: ui } });
  const proof = (kind, x, label, extra = {}) => {
    const box = said(x.quote, page ? t("Read the line") : t("Read what was said"), { voices: pens, still: !m.has_audio, known, meaning: live && `${base}/meaning/${kind}/${x.id}${q()}`, ...extra });
    return [m.has_audio && x.quote.length ? playButton(`/api${base}/clip/${kind}/${x.id}.mp3`, label, { name: x.title || x.task, quote: x.quote, follow: (s) => box.follow(s) }) : null, box];
  };
  const stamps = (now) => h("fieldset.pick", {}, h("legend", {}, t("Pick the right stamp")), ["agreed", "disputed", "open"].map((k) => h("label", {}, h("input", { type: "radio", name: "status", value: k, checked: k === now, "aria-label": t(WORD[k]) }), stamp(k))));
  const members = (now) => { const s = h("select", {}, h("option", { value: "" }, t("Nobody yet")), g.members.map((x) => h("option", { value: x.id }, x.name))); s.value = now ?? ""; return s; };
  const remove = (kind, id, d) => button(".plain.danger", t("Remove from the record"), act(async () => { await api(`${base}/${kind}/${id}`, { method: "DELETE" }); d().close(); await reload(); }));
  const out = () => (m.status === "ready" ? h("p.soft", {}, t("The letters are already written, so members can see what this said before.")) : null);
  const fixPoint = (p) => {
    const words = h("input", { required: true, maxlength: 240, value: p.title });
    const d = ask(h("form", { onsubmit: act(async (e) => {
      const status = new FormData(e.target).get("status");
      await patch("points", p.id, words.value === p.title ? { status } : { title: words.value, status });
      if (status !== p.status) { stamped = p.id; thud(); }
      d.close(); await reload();
    }) }, h("h2", {}, t("Correct this")), out(), stamps(p.status), h("label", {}, t("What it was about"), words),
      h("div.row", {}, h("button.main", {}, t("Save changes")), button("", t("Cancel"), () => d.close()), remove("points", p.id, () => d))));
  };
  const fixPromise = (p) => {
    const task = h("input", { required: true, maxlength: 240, value: p.task }), due = h("input", { type: "date", value: p.due_date }), who = members(p.member_id);
    const d = ask(h("form", { onsubmit: act(async () => {
      const json = {};
      if (task.value !== p.task) json.task = task.value;
      if (due.value !== p.due_date) json.due_date = due.value;
      if ((who.value ? +who.value : null) !== p.member_id) json.member_id = who.value ? +who.value : null;
      await patch("promises", p.id, json); d.close(); await reload();
    }) }, h("h2", {}, t("Correct this slip")), out(), h("label", {}, t("Who will do it"), who), h("label", {}, t("What"), task), h("label", {}, t("By when"), due), p.due ? h("p.soft", {}, t("They said: {words}", { words: p.due })) : null,
      h("div.row", {}, h("button.main", {}, t("Save changes")), button("", t("Cancel"), () => d.close()), remove("promises", p.id, () => d))));
  };
  /** One line of the transcript: put it under the right name, or add what was said there to the record. */
  const line = (l, n) => {
    const who = members(g.members.find((x) => x.name === l.who)?.id), words = h("input", { maxlength: 240, placeholder: t("In a few words") }), kind = h("div.stack");
    const due = h("input", { type: "date" }), owner = members();
    const pick = (job) => { kind.replaceChildren(...(job ? [h("label", {}, t("Who will do it"), owner), h("label", {}, t("By when"), due)] : [stamps("agreed")])); kind.dataset.job = job ? 1 : ""; tabs.forEach((b, i) => b.setAttribute("aria-pressed", String(!!i === job))); };
    const tabs = [button("", t("A decision or dispute"), () => pick(false)), button("", t("Someone’s job"), () => pick(true))];
    pick(false);
    const d = ask(h("div.stack", {}, h("blockquote", { dir: "auto" }, l.t),
      page ? null : h("form.inline", { onsubmit: act(async () => { if (!who.value) throw new Error(t("Choose a name first.")); await api(`${base}/meetings/${m.id}/lines/${n}`, { method: "PATCH", json: { member_id: +who.value } }); d.close(); await reload(); }) }, h("label", {}, t("Who said this?"), who), h("button", {}, t("Save name"))),
      h("form", { onsubmit: act(async (e) => {
        if (!words.value.trim()) throw new Error(t("Write what it was about first."));
        await api(`${base}/meetings/${m.id}/missed`, { method: "POST", json: { lang: ui, line: n, text: words.value, ...(kind.dataset.job ? { member_id: owner.value ? +owner.value : null, due_date: due.value } : { status: new FormData(e.target).get("status") }) } });
        d.close(); thud(); await reload();
      }) }, h("h2", {}, t("Did Faisla miss something here?")), h("div.choice", { role: "group" }, tabs), h("label", {}, t("What it was about"), words), kind,
        h("div.row", {}, h("button.main", {}, t("Add to the record")), button("", t("Cancel"), () => d.close())))));
  };
  const CHECK = { number: w("An amount here was not found in what was said. Listen, then correct it if needed."), status: w("Faisla is not sure where this one ended up. Listen, then stamp it yourself."),
    name: w("A name here may have been misheard. Listen, then correct it if needed."), once: w("Faisla nearly missed this one. Listen, then keep it or remove it.") };
  /** Somebody said out loud that they did not follow, and the matter was closed over their head. Their own words stand under the decision until they answer for themselves. */
  const lost = (p) => {
    if (!p.lost?.length) return null;
    const who = [...new Set(p.lost.map((l) => l.who))], now = p.signs.filter((s) => s.counts === "yes" && !s.old).map((s) => s.name), all = who.every((n) => now.includes(n));
    return h("div.lost-them", {}, h("p.flag", {}, all ? t("{names} did not understand this in the meeting, but said yes later in their own language. If nobody else objects, you can stamp it “{stamp}”.", { names: names(who), stamp: t("Agreed") })
      : t("{names} said they did not understand this, and gave no yes after that. So it is not stamped “{stamp}”. Explain it to them, or let their letter ask them.", { names: names(who), stamp: t("Agreed") })), p.lost.map((l) => said([l], t("Show more"), { voices: pens, open: true, known })));
  };
  const point = (p, i) => {
    const [play, box] = proof("point", p, t("Hear the moment"), { open: !m.has_audio && i === 0 });
    return h("li", { id: "p" + p.id, tabindex: "-1" }, (page ? stamp : verdict)(page ? p.status : p, { land: stamped === "all" || stamped === p.id, wait: stamped === "all" ? 250 + i * 380 : 0 }), h("div.entry", {}, h("div.entry-head", {}, h("h3", {}, p.title), button(".plain.noprint", t("Correct this"), () => fixPoint(p))), p.detail ? h("p", {}, p.detail) : null, history(p), against(p), lost(p), p.check ? h("p.flag", {}, t(CHECK[p.check])) : null,
      p.over && p.tally.left ? h("p.aside", {}, t("People were talking on the side during this. Make sure each of them answers.")) : null,
      evidence(play, box), m.status === "ready" && !page ? signs(p) : null));
  };
  /** The stamp says how it ended in the room. If somebody has said no since, that stands right under it. */
  const no = (p) => (p.status === "agreed" ? p.signs.filter((s) => s.intent === "disagree" && !s.old).map((s) => s.name) : []);
  const against = (p) => (no(p).length ? h("p.since", {}, t("This was agreed in the room. Since then, {names} said no, so it comes up again at the next meeting.", { names: names(no(p)) })) : null);
  /** Under each decision, a line for everyone: signed with their voice, answered with a tap, or still empty. */
  const signs = (p) => {
    const n = g.members.length - p.tally.left;
    return h("div.given", {}, h("p.given-count", {}, n ? t("{n} of {all} have answered", { n, all: g.members.length }) : t("Nobody has answered this yet")), p.tally.pencil ? h("p.gist.pencil-note", {}, t("In pencil: {n}. A yes is inked once the person has said what it is for.", { n: p.tally.pencil })) : null, h("div.sigs.four", {}, g.members.map((x) => {
      const s = p.signs.find((y) => y.member_id === x.id), who = x.name;
      if (!s) return h("div", {}, signature({ who, sub: t("no answer yet") }), button(".plain.noprint", t("Ask"), act(() => share(x, g.name)), { "aria-label": t("Ask {name}", { name: x.name }) }));
      return h("div" + (s.old ? ".stale" : ""), {}, signature({ who, sub: t(SAYS[s.counts]), pencil: PENCIL.has(s.counts), pen: ink(seat(x.id)), shape: s.shape, text: s.said, src: s.voice ? `/api${base}/sign/${s.id}.mp3` : null }), s.said ? h("p.gist", { dir: "auto" }, `“${s.said}”`) : null, s.voice ? null : h("p.gist", {}, s.words ? t("Typed, so there is no voice") : t("Tapped a button, so there is no voice")), s.here ? h("p.gist", {}, t("Given on the organiser’s phone")) : null,
        s.back && s.back !== s.said ? h("p.gist", {}, t("Asked what it was about:"), h("span", { dir: "auto" }, ` “${s.back}”`), s.counts === "mixed" ? h("strong", {}, " ", t(MIXUP[s.slip] || MIXUP.matter)) : null) : null,
        s.old ? h("p.gist", {}, t("This was before you changed the decision")) : null);
    })));
  };
  const job = (p) => {
    const [play, box] = proof("promise", p, t("Hear the promise"), { by: p.who });
    return h("li", {}, slip(p, h("div.entry-head", {}, h("h3", {}, p.task), button(".plain.noprint", t("Correct this slip"), () => fixPromise(p))), h("div.person", {}, p.member_id ? glyph(g.members.find((x) => x.id === p.member_id)?.lang) : null, h("strong", {}, p.who || t("Nobody yet"))), history(p),
      !p.accepted ? h("p.flag", {}, p.who ? t("{name} did not clearly say yes to this.", { name: p.who }) : t("Nobody clearly said yes to this.")) : null, evidence(play, box)));
  };
  const old = (u) => { const [play, box] = proof("update", u, t("Hear it")); return h("li", {}, h("strong", {}, u.task), h("p", {}, u.who ? u.who + ": " : "", u.state === "done" ? t("done") : u.state === "dropped" ? t("called off") : h("span.flag", {}, t("still pending"))), evidence(play, box)); };
  const send = act(async () => { await api(`${base}/meetings/${m.id}/publish`, { method: "POST" }); await reload(); });
  // Everyone's words, in the organiser's own language, under the words as they were said.
  const meaning = button("", t("Show what everyone said in {language}", { language: lang(ui).own }), act(async () => {
    const rows = [...transcript.querySelectorAll(".lines > *")];
    meaning.textContent = t("Working it out…");
    for (let first = 0; first != null && transcript.isConnected;) {
      const r = await api(`${base}/meetings/${m.id}/meaning${q()}&first=${first}`, { method: "POST" });
      r.lines.forEach((x, i) => { if (x && x.trim() !== m.lines[first + i].t.trim()) rows[first + i].append(h("span.means", { dir: "auto", lang: ui.split("-")[0] }, x)); });
      first = r.next;
    }
    meaning.remove();
  }));
  const flagged = m.points.filter((p) => p.check || p.lost?.length).length, transcript = h("div", {}, h("p.soft", {}, t("Tap a line to correct who said it, or to add something Faisla missed.")), page || !live ? null : h("div.row.noprint", {}, meaning),
    h("div.said.lines", {}, m.lines.map((l, i) => !l.t ? h("p.murmur", {}, t("People were talking on the side here. Their words could not be made out.")) : h("button", { type: "button", style: { "--pen": pens[l.who] }, onclick: () => line(l, i + 1) }, page || !l.who ? null : h("b", {}, l.who + " "), h("span", { dir: "auto" }, l.t)))));
  const missed = button(".plain", t("Add something that was missed"), () => openPart("words"));

  const banner = m.status === "review" ? h("div.note.noprint.row", {}, h("p", {}, h("strong", {}, t("Only you can see this so far.")), " ", page ? t("Check the slips below, then add them to the pile.") : t("Check each stamp below before the letters are written."), flagged ? " " + t("Matters that need a closer look: {n}.", { n: flagged }) : null))
    : m.stale && !page ? h("div.note.noprint.row", {}, h("p", {}, t("You changed the record after the letters were written, so they are out of date. Members can already see what you changed.")), button(".main", t("Write the letters again"), send, { disabled: !live })) : m.status === "ready" ? saveNote(token, g) : null;
  // After what it approves, not before it: a busy person presses the first button they see.
  const approve = () => (m.status !== "review" ? null : h("div.note.noprint.row.approve", {}, h("p", {}, page ? t("Is every slip right?") : t("Are the stamps and the jobs right? Then Faisla writes each person’s letter.")),
    button(".main", page ? t("Looks right, add them") : t("Looks right, write the letters"), send, { disabled: !live })));
  const short = inShort(token, m);
  const decided = page && !m.points.length && !m.removed.length ? null : [top(t("What was decided, and what was not"), { fig: m.points.length, tools: [m.points.length ? missed : null, button(".plain", t("Print this record"), () => print())] }), short, m.status === "ready" && !page && m.points.length ? h("p.soft.noprint", {}, t("A stamp says how the matter ended in the meeting. “{agreed}” is inked in full once everyone has said yes for themselves, and could say what to.", { agreed: t("Agreed") })) : null, m.points.length || m.removed.length ? h("ul.entries", {}, m.points.map(point), m.removed.map(removedPoint))
      : h("div.stack", {}, h("p", {}, t("No decisions were found. If there were some, look again, or add them from the transcript.")), h("div.row", {}, m.status === "review" && live ? button(".main", t("Look again"), again) : null, missed)), page ? null : approve()];
  const jobs = [top(t("Who will do what"), { fig: m.promises.length }), m.promises.length ? h("ul.slips", {}, m.promises.map(job)) : h("p.big-words", {}, t("Nobody took on a job.")),
    m.removed_jobs.length ? h("ul.sheet.lost", {}, m.removed_jobs.map((x) => h("li", {}, removed(x)))) : null, page ? approve() : null, m.updates.length ? [h("h3.next", {}, t("Earlier jobs")), h("ul.rows", {}, m.updates.map(old))] : null];
  const letters = m.status === "ready" && !page && g.members.length ? [top(t("Letters"), { fig: g.members.length }), h("p.big-words", {}, CONFIG.forgets ? t("This free site deletes groups when it restarts, and these links stop working then. Send them now and ask for answers today.") : t("Each person’s page keeps the same link after every meeting, so you only send it once.")),
      h("ul.envelopes", {}, g.members.map((x) => h("li", {}, glyph(x.lang), h("h3", {}, x.name), h("p", {}, lang(x.lang).own), button(".main", t("Share the letter"), act(() => share(x, g.name)), { "aria-label": t("Letters for {name}", { name: x.name }) }))))] : null;
  const words = [top(page ? t("What the page says") : t("Everything that was said")), transcript];
  return [banner, [{ id: "decisions", name: t("Decisions"), icon: "stamp", body: decided }, { id: "jobs", name: t("Jobs"), icon: "slips", body: jobs, count: m.promises.length }, { id: "letters", name: t("Letters"), icon: "letter", body: letters },
    { id: "words", name: page ? t("The page") : t("Every word"), icon: "words", body: words }]];
}

// ---------------------------------------------------------------- one member's letters
const lent = new Set(); // pages opened from the organiser's own page, to be handed to that person
async function member(token) {
  const here = location.pathname, d = await api("/m/" + token);
  if (location.pathname !== here) return;
  if (ui !== d.lang) await setLang(d.lang);
  document.title = `${d.name}, ${d.group}`;
  const base = "/m/" + token, reload = () => member(token);
  // On the phone that keeps the register, an answer is still welcome, but the record says where it was given.
  if (location.hash === "#here") lent.add(token);
  const here_ = lent.has(token) || (recall("registers") || []).some((r) => r.of?.includes(token));
  const change = async (code) => { await api(base + "/lang", { method: "PUT", json: { lang: code } }); halt(); await reload(); };

  const [latest, ...older] = d.meetings, known = latest ? api(`${base}/meetings/${latest.id}/quotes`, { method: "POST" }).then((r) => r.means, () => ({})) : null;
  const ANSWER = { done: w("It is done"), not_yet: w("Not yet"), cannot: w("I cannot do this"), accept: w("I agree"), disagree: w("I do not agree"), question: w("I have a question") };
  const GO = { accept: w("Yes, it should"), disagree: w("No, it should not") }; // for a matter that is still undecided, where "I agree" could mean agreeing that it is undecided
  const showMine = (id) => [...document.querySelectorAll(`[data-sign="${id}"]`)].find((x) => x.offsetParent)?.scrollIntoView({ block: "center", behavior: "instant" });
  function answers(kind, id, undecided) {
    const box = h("div.stack.wide");
    const keys = kind === "promise" ? ["done", "not_yet", "cannot"] : ["accept", "disagree", "question"];
    const post = async (fields) => { const f = new FormData(); f.append("kind", kind); f.append("item", id); if (here_) f.append("here", "true"); for (const [k, v] of Object.entries(fields)) f.append(k, ...[v].flat()); return api(base + "/reply", { method: "POST", body: f }); };
    const finish = async (intent) => {
      if (kind === "point") signedNow = id;
      if (intent === "done") { box.replaceChildren(stamp("done", { land: true })); thud(); await sleep(850); }
      toast(t("Saved. The organiser can see it.")); await reload();
      if (kind === "point") showMine(id); // so they see their own signature being written
      return false;
    };
    const choices = (pick) => h("div.answers", {}, keys.map((k) => button("", t((undecided && GO[k]) || ANSWER[k]), act(() => pick(k)))));
    const speak = d.live && canRecord() ? talk(kind === "point" ? t("Sign with your voice") : t("Answer by voice"), async (blob, own) => {
      const r = await post({ file: [blob, "reply"] });
      if (r.settled) return finish(r.intent);
      delete own.dataset.busy;
      box.replaceChildren(h("p.says", {}, t("We heard:"), ` “${r.heard}”`), h("p", {}, t("What did you mean?")), choices(async (k) => { await api(`${base}/reply/${r.id}/confirm`, { method: "POST", json: { intent: k } }); await finish(k); }));
      return false;
    }) : null;
    box.append(...[speak, speak && kind === "point" ? h("p.small", {}, t("Say yes or no in your own words. The organiser can play your answer, and you can take it back at any time.")) : null, choices(async (k) => { await post({ intent: k }); await finish(k); })].filter(Boolean));
    return box;
  }
  const proof = (kind, x, has, cls = "") => { const box = said(x.quote, t("Read what was said"), { still: !has, known: latest && (latest.points.includes(x) || kind !== "point") ? known : null, meaning: d.live && `${base}/meaning/${kind}/${x.id}`, by: kind === "promise" ? d.name : null }); return evidence(has && x.quote.length ? playButton(`/api${base}/clip/${kind}/${x.id}.mp3`, t("Hear the moment"), { name: x.title || x.task, cls, quote: x.quote, follow: (s) => box.follow(s) }) : null, box); };
  /** Everyone who says yes is asked what they said yes to, unless they already said so. Until it fits, the yes is in pencil. That is what the headline of the site promises. */
  const sayBack = (p) => {
    const s = p.mine, send = async (name, value) => {
      const f = new FormData(); f.append(name, value, ...(name === "file" ? ["back"] : []));
      const r = await api(`${base}/sign/${p.id}/back`, { method: "POST", body: f });
      if (r.ok) { toast(t("Good. Your yes is in ink now, and it counts.")); thud(); }
      signedNow = p.id;
      await reload(); showMine(p.id);
      return false;
    };
    const words = h("input", { maxlength: 300 }), again = h("div.wide");
    const box = h("div.wide.say-back", {}, h("h4", {}, t("What did you say yes to?")), h("p.small", {}, t("Your yes is in pencil. Say in a few of your own words what it is for, and it is inked in.")),
      canRecord() ? talk(t("Say it in your own words"), (blob) => send("file", blob)) : null,
      h("form.inline", { onsubmit: act(async () => { if (!words.value.trim()) throw new Error(t("Say or type it in your own words.")); await send("text", words.value); }) }, h("label", {}, t("Or type it"), words), h("button", {}, t("Send"))));
    if (!s.back_words) return d.live ? box : null;
    const mine = h("p", {}, t("What you said it was about:"), h("span", { dir: "auto" }, ` “${s.back_words}”`));
    if (s.counts === "yes") return s.back_words === s.words ? null : h("div.wide", {}, mine);
    again.append(box);
    return h("div.wide", {}, mine, h("p.flag", {}, t(DIFFERS[s.slip] || DIFFERS.matter), " ", t("Hear the question again, then say it once more or change your answer.")), d.live && speaks ? h("div.row", {}, h("button", { type: "button", onclick: (e) => hear(`/api${base}/ask/${p.id}.mp3`, e.currentTarget) }, icon("play"), t("Hear the question"))) : null, again);
  };
  /** "I have a question" is the button for people who did not follow, so the page has to ask what the question is. It is saved either way. */
  const askWhat = (p) => {
    const send = async (name, value) => {
      const f = new FormData(); f.append("kind", "point"); f.append("item", p.id); f.append("intent", "question"); if (here_) f.append("here", "true"); f.append(name, value, ...(name === "file" ? ["question"] : []));
      await api(base + "/reply", { method: "POST", body: f });
      toast(t("Saved. The organiser can see it.")); await reload(); showMine(p.id);
      return false;
    };
    const words = h("input", { maxlength: 300 });
    return h("div.wide.say-back", {}, h("h4", {}, t("What do you want to ask?")), h("p.small", {}, t("Say it or type it. It goes to the organiser with your name.")),
      canRecord() ? talk(t("Ask out loud"), (blob) => send("file", blob)) : null,
      h("form.inline", { onsubmit: act(async () => { if (!words.value.trim()) throw new Error(t("Say or type a question.")); await send("text", words.value); }) }, h("label", {}, t("Or type it"), words), h("button", {}, t("Send"))));
  };
  const undo = (j) => button(".plain", t("Not done after all"), act(async () => { const f = new FormData(); f.append("kind", "promise"); f.append("item", j.id); f.append("intent", "not_yet"); await api(base + "/reply", { method: "POST", body: f }); await reload(); }));
  const job = (j) => h("li" + (j.status === "done" ? ".kept" : ""), {}, slip({ ...j, late: j.status !== "done" && j.due_date && j.due_date < today() }, h("h3", {}, j.task), history(j), !j.accepted ? h("p.flag", {}, t("You were asked to do this, but did not clearly agree.")) : null,
    j.status === "done" ? [stamp("done"), undo(j)] : answers("promise", j.id), proof("promise", j, j.has_audio, ".plain")));
  const speaks = CONFIG.langs.find((l) => l.code === d.lang)?.speaks;
  /** The question, then this person's own answer to it. Nobody else's name is shown: only how many said what. */
  const sign = (p, first) => {
    const s = p.mine, c = p.tally, fresh = s && !s.old, others = c.yes + c.pencil + c.no + c.ask ? h("p.gist", {}, t("Yes: {yes}. No: {no}. No answer yet: {left}.", { yes: c.yes, no: c.no, left: c.left }), c.pencil ? " " + t("Yes, but still in pencil: {n}.", { n: c.pencil }) : "", p.status === "agreed" && c.no ? " " + t("Somebody has said no since the meeting, so this comes up again at the next one.") : "") : null;
    const ask = d.live && speaks ? h("button", { type: "button", onclick: (e) => hear(`/api${base}/ask/${p.id}.mp3`, e.currentTarget) }, icon("play"), t("Hear the question")) : null;
    const missed = p.missed ? h("p.flag", {}, p.missed === "you" ? t("You said in the meeting that you did not understand this. That is why it is not settled yet.") : t("One person or more said in the meeting that they did not understand this. That is why it is not settled yet.")) : null;
    const undecided = p.status !== "agreed", later = h("div.wide", {}, button("", t("Answer"), () => later.replaceWith(answers("point", p.id, undecided)))); // one question at a time: the first is open, the others wait
    if (!fresh) return h("div.wide.sign-here", { "data-sign": p.id }, missed, s?.old ? h("p.flag", {}, t("The organiser changed this after you answered. Please answer again.")) : null, h("div.row", {}, h("h4", {}, undecided ? t("The group has not decided this yet. Should it be done?") : t("Do you agree?")), ask), first ? answers("point", p.id, undecided) : later, others);
    const now = signedNow === p.id, box = h("div.wide.sign-here", { "data-sign": p.id }, h("div.sigs.four", {}, signature({ who: d.name, sub: PENCIL.has(s.counts) ? t("in pencil") : "", pencil: PENCIL.has(s.counts), pen: "var(--ink)", shape: s.shape, text: s.words, src: s.voice ? `/api${base}/sign/${s.id}.mp3` : null, draw: now && 0.9, wait: 0.2 })), h("p", {}, h("strong", {}, t(MINE[s.intent])), s.words ? ` “${s.words}”` : ""), s.intent === "accept" ? sayBack(p) : s.intent === "question" && !s.words && d.live ? askWhat(p) : null, others,
      h("div.row", {}, button(".plain", t("Change my answer"), () => { box.replaceChildren(h("h4", {}, undecided ? t("The group has not decided this yet. Should it be done?") : t("Do you agree?")), answers("point", p.id, undecided)); }), button(".plain", t("Take it back"), act(async () => { await api(`${base}/sign/${p.id}`, { method: "DELETE" }); toast(t("Your answer was deleted, and your voice with it.")); await reload(); }))));
    return box;
  };
  let unanswered = 0;
  const waiting = (p) => !p.mine || p.mine.old || (d.live && PENCIL.has(p.mine.counts)); // a yes in pencil still waits for its few words
  /** Right under the letter: what this person has not answered yet, one matter at a time. Otherwise somebody hears the news and closes the page without ever being asked. */
  const asks = (m) => {
    if (!m?.points.length) return null;
    const just = m.points.find((p) => p.id === signedNow && p.mine && !p.mine.old), left = m.points.filter((p) => p !== just && waiting(p));
    const matter = (p) => h("div.asked", {}, h("h3", {}, p.title), p.detail ? h("p", {}, p.detail) : null, sign(p, true));
    return h("section.asks", {}, just ? matter(just) : null, just && waiting(just) ? null : left.length ? [h("h2", {}, t("What do you say?")), left.length > 1 ? h("p.soft", {}, t("Matters waiting for your answer: {n}. Here is the first.", { n: left.length })) : null, matter(left[0])] : h("p.big-words", {}, t("You have answered everything from this meeting.")),
      button(".plain", t("See everything from the meeting"), () => openPart("meeting")));
  };
  const decisions = (m) => h("div", {}, h("ul.entries", {}, m.points.map((p) => h("li", { id: "d" + p.id }, verdict(p), h("div.entry", {}, h("h3", { id: (!p.mine || p.mine.old) && !unanswered ? "answer" : null }, p.title), p.detail ? h("p", {}, p.detail) : null, history(p), proof("point", p, m.has_audio), sign(p, (!p.mine || p.mine.old) && !unanswered++)))), m.removed.map(removedPoint)));
  const postmark = (iso) => h("div.postmark", { role: "img", "aria-label": day(iso) }, part(iso, { month: "short" }), h("b", {}, part(iso, { day: "numeric" })), part(iso, { year: "numeric" }));
  const inside = (m) => {
    const edge = m.cloth ? h("div.band.edge", {}, cloth(m.cloth)) : null;
    if (!m.brief) {
      const box = h("div.inside", {}, h("h2", {}, m.title), m.unwritten ? h("p", { role: "status" }, t("Writing this letter in {language}. It takes a few seconds.", { language: lang(d.lang).own })) : null, edge);
      if (m.unwritten) api(`${base}/letter/${m.id}`, { method: "POST" }).then(() => ui === d.lang && reload(), (e) => box.querySelector("p").replaceWith(h("p", {}, e.message), h("div.row", {}, button(".main", t("Try again"), act(reload)))));
      return box;
    }
    const url = `/api${base}/brief/${m.id}.mp3?${d.lang}`, wave = h("div.wave", { "aria-hidden": "true" });
    let src = url, follow;
    if (m.brief.audio) drawWave(url, wave).then((x) => { src = x.url; follow = x.follow; }, () => wave.remove());
    return h("div.inside", {}, h("h2", {}, m.title), m.stale ? h("p.changed", {}, t("The organiser changed the record after this letter was written. The questions under it are up to date.")) : null, m.brief.audio ? h("div.voice", {}, playButton(() => src, t("Listen"), { name: m.title, follow: (s) => follow?.(s) }), h("div", {}, h("strong", {}, t("Listen to your letter")), wave)) : null,
      h("p.letterText", { dir: "auto" }, m.brief.text), m.brief.audio ? null : h("p.small", {}, t("This letter can be read but not played.")),
      d.talk && m === d.meetings[0] && canRecord() ? h("div.row", {}, button("", t("Talk about this letter"), act(() => talkItOver(base, d.lang)))) : null, edge);
  };
  const board = h("section.board");
  const pin = (n) => {
    const play = (l, label, cls) => playButton(`/api${base}/messages/${n.id}/${l}.mp3`, label, { cls, name: t("A message from {name}", { name: n.from }) });
    board.replaceChildren(h("h2", {}, t("A message from {name}", { name: n.from })), h("p.small", {}, when(n.created)), h("p.chalk", { dir: "auto", lang: n.lang }, n.text),
      h("div.row", {}, n.has_audio ? play(n.lang, t("Listen"), "") : "", n.lang !== n.original ? play(n.original, t("Hear it as it was said"), ".plain") : ""),
      n.coming ? h("p.small", { role: "status" }, t("This is being put into your language. It takes a minute or two.")) : n.lang === n.original ? ""
        : h("p.small", {}, n.own ? t("AI made this from {name}’s own voice.", { name: n.from }) : t("AI translated this from what {name} said.", { name: n.from })));
  };
  if (d.message) pin(d.message);
  if (d.message?.coming) watch(board, async () => { const { message } = await api(base); if (!message) return board.remove(); pin(message); return message.coming; });
  const gone = d.deleted.map((x) => h("p", {}, t("The organiser deleted the meeting of {day} on {date}.", { day: day(x.held_on), date: when(x.on) })));
  const newest = h("article.letter", {}, h("div.front", {}, h("div.to", {}, h("h1", {}, d.name), h("p", {}, d.group)), latest ? postmark(latest.held_on) : null),
    h("div.fold"), latest ? inside(latest) : gone.length ? h("div.inside", {}, gone) : h("p.inside", {}, t("Nothing has been shared yet. Come back after the next meeting.")));
  const wiped = latest && gone.length ? h("div.note", {}, gone) : null;
  const some = latest || d.jobs.length || d.lost.length, left = d.jobs.filter((j) => j.status !== "done").length, todo = !some ? null : [top(t("What you said you would do"), { fig: left }), d.jobs.length ? h("ul.slips", {}, d.jobs.map(job)) : h("p.big-words", {}, t("You have nothing to do from these meetings.")),
    d.lost.length ? h("ul.sheet.lost", {}, d.lost.map((x) => h("li", {}, x.moved ? [struck(x), h("p.changed", {}, t("The organiser gave this job to someone else on {date}.", { date: when(x.on) }))] : removed(x)))) : null];
  const toAnswer = latest?.points.filter(waiting).length || 0;
  const happened = latest && latest.points.length + latest.removed.length ? [top(t("What happened in the meeting"), { fig: latest.points.length }), latest.summary ? h("p.short", { dir: "auto" }, latest.summary) : null, decisions(latest)] : null, question = d.live && latest ? askRecord(base) : null;
  const past = !older.length ? null : h("div.past", {}, older.map((m) => h("section", {}, h("article.letter", {}, h("div.front", {}, h("h2", {}, day(m.held_on)), postmark(m.held_on)), h("div.fold"), inside(m)), m.points.length + m.removed.length ? h("details", {}, h("summary", {}, t("What happened in the meeting")), m.summary ? h("p.short", { dir: "auto" }, m.summary) : null, decisions(m)) : null)));
  show(book({ kind: ".member", account: false, language: langButton(change), back: d.cast ? wayBack("/", t("Leave the example")) : null, label: [h("strong", {}, d.name), h("p", {}, d.group)], over: d.cast ? castBar(d.cast, token) : null,
    views: [{ id: "letter", name: t("Letter"), icon: "letter", body: [d.message ? board : null, newest, asks(latest), wiped, past] }, { id: "meeting", name: t("The meeting"), icon: "stamp", body: happened, count: toAnswer }, { id: "jobs", name: t("Your jobs"), icon: "slips", body: todo, count: left }, { id: "ask", name: t("Ask"), icon: "ask", body: question }],
    foot: d.cast ? null : [h("h3", {}, t("Find this page again")), h("p", {}, CONFIG.forgets ? t("This free site deletes groups when it restarts. If your link stops working, ask whoever sent it for a new one.") : t("The link you were sent always opens it. A login keeps it on every phone you use.")), CONFIG.forgets ? null : keepLink(token, true)] }));
}

// ---------------------------------------------------------------- start
addEventListener("beforeunload", (e) => { if (document.querySelector(".recorder[data-busy], form[data-busy] .heard")) e.preventDefault(); });
(async () => {
  const open = async () => {
    const [, kind, token, sub, id] = location.pathname.split("/");
    poll(false); onLang(open);
    try {
      if (kind !== "m") await setLang(firstLang(CONFIG.langs.map((l) => l.code)));
      if (kind === "new") newGroup();
      else if (kind === "g" && sub === "meeting" && id) await meeting(token, id);
      else if (kind === "g" && token) await group(token);
      else if (kind === "m" && token) await member(token);
      else if (kind === "login") loginPage();
      else if (kind === "story") await (await import("./story.js")).story();
      else await home();
    } catch (e) { console.error(e); show(book({ kind: ".cover-open", back: whereFrom(), label: h("h1", {}, e.status === 404 ? t("Nothing here") : t("This page could not open")), body: h("div.stack", {}, h("p.big-words", {}, e.message), h("div.row", {}, h("a.btn.main", { href: "/" }, t("Go to the home page")), button("", t("Try again"), () => location.reload()))) })); }
  };
  // Coming back to a register or a letter that the browser kept as it was: draw it again, because something may have changed since.
  addEventListener("pageshow", (e) => { if (e.persisted && /^\/[gm]\//.test(location.pathname)) open(); });
  try {
    Object.assign(CONFIG, await api("/config"));
  } catch (e) { return show(h("main.wrap.narrow", {}, h("div.stack", {}, h("h1", {}, t("This page could not open")), h("p", {}, e.message), h("div.row", {}, button("", t("Try again"), () => location.reload()))))); }
  const lang = () => "?lang=" + firstLang(CONFIG.langs.map((l) => l.code)), at = location.pathname;
  if (at === "/" || at.startsWith("/story")) await open();
  else { await Promise.all([gather(at, lang()), at.startsWith("/m/") ? null : setLang(firstLang(CONFIG.langs.map((l) => l.code)))]); await turn(open); } // the cover opens once there is a page to show
  settle();
  travel(open, lang);
})();
