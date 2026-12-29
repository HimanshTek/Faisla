"""The two examples, a housing society and a ward meeting, and `python -m app.example` to rebuild them with real Sarvam output.

Until that command has been run, the example is the hand-written record in sample/script.json: it has no audio, and
the page says so. Running it voices the script with Bulbul, puts the audio through the same pipeline as any upload,
prints what came out against what should have, and saves the result in sample/ for the site to show. `python -m app.example ward`
does the same for the ward meeting, where people slip between languages, try one they are still learning, and talk on the side.
"""
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from . import audio, config, consent, pipeline, store

class Show:
    """One example: what everyone says, and what Faisla made of it."""
    def __init__(self, name: str):
        self.name, self.dir = name, config.ROOT / name  # the name is also how a meeting or a letter says where its sound is
        self.script = json.loads((self.dir / "script.json").read_text(encoding="utf-8"))
        self.sound, self.result, self.answers, self.true = (self.dir / f for f in ("meeting.mp3", "example.json", "answers.json", "true.json"))


SHOWS = {"society": Show("sample"), "ward": Show("sample/ward")}
SCRIPT, RESULT, ANSWERS = SHOWS["society"].script, SHOWS["society"].result, SHOWS["society"].answers


def create(which: str = "society") -> str:
    """Give this visitor their own copy, so they can tick things off without changing anyone else's."""
    x = SHOWS[which]
    SCRIPT, ANSWERS = x.script, x.answers
    d = json.loads(x.result.read_text(encoding="utf-8")) if x.result.exists() and x.sound.exists() else _by_hand(SCRIPT)
    t, now = store.token(), time.time()
    gid = store.insert("groups", token=t, name=SCRIPT["group"]["name"], lang=SCRIPT["group"]["lang"], example=1 if d["audio"] else 2, created=now)
    who = [store.insert("members", group_id=gid, token=store.token(), name=x["name"], lang=x["lang"], about=x["about"]) for x in SCRIPT["members"]]
    old, promises = SCRIPT.get("earlier"), {}
    if old:
        page = [{"v": "page", "s": 0, "e": 0, "t": l} for l in old["lines"]]
        m0 = store.insert("meetings", group_id=gid, title=old["title"], held_on=old["held_on"], source="page", status="ready",
                          lines=json.dumps(page, ensure_ascii=False), created=now)
        state = {u["earlier"]: u["state"] for u in d["updates"]}
        for i, p in enumerate(old["promises"]):
            promises[i] = store.insert("promises", group_id=gid, meeting_id=m0, member_id=who[p["member"]], task=p["task"],
                                       status=state.get(i, "pending"), first=p["first"], last=p["last"])
    m1 = store.insert("meetings", group_id=gid, title=SCRIPT["title"], held_on=SCRIPT["held_on"], status="ready", created=now,
                      audio=x.name if d["audio"] else None, seconds=d["seconds"], lines=json.dumps(d["lines"], ensure_ascii=False),
                      voices=json.dumps({v: who[i] if i is not None else None for v, i in d["voices"].items()}))
    points = [store.insert("points", meeting_id=m1, **p) for p in d["points"]]
    for a in json.loads(ANSWERS.read_text(encoding="utf-8")) if d["audio"] and ANSWERS.exists() else []:
        store.insert("replies", member_id=who[a["member"]], point_id=points[a["point"]], text=a["text"], english=a["english"], intent=a["intent"], sure=a["sure"],
                     settled=1, created=now, shape=json.dumps(a["shape"]), voice=(x.dir / a["audio"]).read_bytes(),
                     **{k: a[k] for k in ("back", "back_english", "grasp", "slip") if k in a})
    for p in d["promises"]:
        p = dict(p)
        i = p.pop("member")
        store.insert("promises", group_id=gid, meeting_id=m1, member_id=who[i] if i is not None else None, **p)
    for u in d["updates"]:
        store.insert("updates", promise_id=promises[u["earlier"]], meeting_id=m1, state=u["state"], first=u["first"], last=u["last"], created=now)
    for b in d["briefs"]:
        store.insert("briefs", meeting_id=m1, member_id=who[b["member"]], lang=SCRIPT["members"][b["member"]]["lang"],
                     text=b["text"], english=b.get("english", ""), audio=b.get("audio"))
    m = store.one("SELECT * FROM meetings WHERE id=?", m1)
    for lang, text in d.get("summaries", {}).items():
        store.insert("summaries", meeting_id=m1, lang=lang, source=pipeline.summary_facts(m), text=text)
    for lang, pairs in d["translations"].items():
        for src, text in pairs.items():
            store.run("INSERT OR IGNORE INTO translations VALUES(?,?,?)", lang, src, text)
    return t


def clean_old() -> None:
    for m in store.rows("SELECT m.id FROM meetings m JOIN groups g ON g.id=m.group_id WHERE g.example>0 AND g.created<?", time.time() - 3 * 86400):
        for f in config.DATA.glob(f"clip-{m['id']}-*.mp3"):
            f.unlink(missing_ok=True)
    for f in store.rows("SELECT n.audio FROM messages n JOIN groups g ON g.id=n.group_id WHERE g.example>0 AND g.created<?1 UNION ALL SELECT s.audio FROM spoken s "
                        "JOIN messages n ON n.id=s.message_id JOIN groups g ON g.id=n.group_id WHERE g.example>0 AND g.created<?1 AND s.audio IS NOT NULL", time.time() - 3 * 86400):
        (config.DATA / f["audio"]).unlink(missing_ok=True)
    store.run("DELETE FROM groups WHERE example>0 AND created<?", time.time() - 3 * 86400)


def _by_hand(SCRIPT: dict) -> dict:
    lines, at = [], 0.0
    for who, _, text, *_ in SCRIPT["lines"]:
        end = at + max(1.2, len(text) / 14)
        lines.append({"v": str(who), "s": round(at, 1), "e": round(end, 1), "t": text})
        at = end + 0.5
    h = SCRIPT["by_hand"]
    return {"audio": False, "seconds": at, "lines": lines, "voices": {str(i): i for i in range(len(SCRIPT["members"]))},
            **{k: h[k] for k in ("points", "promises", "updates", "briefs", "translations")}}


# ---------------------------------------------------------------- python -m app.example
def record(x: Show) -> None:
    """Voice the script and mix it. One person can talk over another, and two can talk between themselves, more quietly, while the
    meeting goes on: {"side": seconds after the line before it began}."""
    tmp, script = Path(tempfile.mkdtemp()), x.script
    try:
        args, mix, true, at, start = [], [], [], 0.0, 0.0
        for i, (who, lang, text, *mark) in enumerate(script["lines"]):
            f = tmp / f"{i}.mp3"
            f.write_bytes(pipeline.sarvam.speak(text, lang, script["members"][who]["voice"]))
            long, side = audio.seconds(f), mark[0].get("side") if mark and isinstance(mark[0], dict) else None
            if mark and side is None:
                at = max(0.0, at - 1.6)
            s = at if side is None else start + side
            args += ["-i", str(f)]
            mix.append(f"[{i}:a]aresample=24000,volume={1 if side is None else 0.5},adelay={int(s * 1000)}:all=1[a{i}]")
            true.append([round(s, 2), round(s + long, 2), who])
            if side is None:
                start, at = at, at + long + 0.45
            else:
                at = max(at, s + long * 0.6)
            print(f"  voiced line {i + 1} of {len(script['lines'])}")
        n = len(mix)
        audio._ff(*args, "-filter_complex", ";".join(mix) + ";" + "".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0[out]",
                  "-map", "[out]", "-ac", "1", "-b:a", "96k", str(x.sound))
        x.true.write_text(json.dumps(true), encoding="utf-8")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def moments(x: Show) -> None:
    """The stretches of the recording that the front page plays."""
    true = json.loads(x.true.read_text(encoding="utf-8")) if x.true.exists() else []
    for n, (a, b) in enumerate(x.script.get("moments", [])):
        audio.clip(x.sound, true[a][0], true[b][1], x.dir / f"moment-{n}.mp3")


def _named(x: Show, lines: list[dict]) -> dict[str, int]:
    """Whose voice is whose, by who was really speaking at the time. In a real meeting the organiser listens and says so."""
    true, out = json.loads(x.true.read_text(encoding="utf-8")), {}
    for v in {l["v"] for l in lines if l["v"]}:
        heard = {}
        for l in lines:
            for s, e, who in true if l["v"] == v else []:
                heard[who] = heard.get(who, 0) + max(0, min(e, l["e"]) - max(s, l["s"]))
        out[v] = max(heard, key=heard.get)
    return out


def answers(x: Show) -> None:
    """The neighbours' spoken answers to the decisions. Bulbul speaks the script, then each one is heard and understood like any real answer."""
    d, people, out = json.loads(x.result.read_text(encoding="utf-8")), x.script["members"], []
    for n, (who, about, text, *_) in enumerate(x.script["answers"]):
        lang, f = people[who]["lang"], x.dir / f"answer-{n}.mp3"
        at = next(i for i, p in enumerate(d["points"]) if about in p["title"].lower())
        raw = Path(tempfile.mkdtemp()) / "said.mp3"
        raw.write_bytes(pipeline.sarvam.speak(text, lang, people[who]["voice"]))
        audio.normalise(raw, f)
        shutil.rmtree(raw.parent, ignore_errors=True)
        heard, _ = pipeline.sarvam.dictate(f, lang, [p["name"] for p in people], "Someone is answering a decision made at their community meeting.")
        english = pipeline.answer_in_english(heard, lang, d["points"][at]["title"])
        intent, sure = pipeline.read_reply("point", d["points"][at]["title"], english)
        print(f"  {people[who]['name']} on {about}: {heard} -> {intent} {sure}")
        if sure < 0.7 or intent == "other":
            raise SystemExit("This answer was not clear enough to keep. Run it again.")
        out.append({"member": who, "point": at, "text": heard, "english": english, "intent": intent, "sure": sure, "shape": audio.shape(f), "audio": f.name})
    x.answers.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    explain(x)


def explain(x: Show) -> None:
    """What the neighbours who said yes said it was for. The yes itself is tried first, as it is on a letter. If that is not enough and the script
    has them say more, Bulbul speaks it and it is heard like any real answer. Whoever says no more stays in pencil."""
    d, people, out = json.loads(x.result.read_text(encoding="utf-8")), x.script["members"], json.loads(x.answers.read_text(encoding="utf-8"))
    for a, (_, _, _, *more) in zip(out, x.script["answers"]):
        for k in ("back", "back_english", "grasp", "slip"):
            a.pop(k, None)
        if a["intent"] != "accept":
            continue
        p, lang, said = d["points"][a["point"]], people[a["member"]]["lang"], a["text"]
        sure, slip, english = consent.explained(p, said, lang)
        if slip and more:
            tmp = Path(tempfile.mkdtemp())
            (tmp / "raw.mp3").write_bytes(pipeline.sarvam.speak(more[0], lang, people[a["member"]]["voice"]))
            audio.normalise(tmp / "raw.mp3", tmp / "said.mp3")
            said, _ = pipeline.sarvam.dictate(tmp / "said.mp3", lang, [m["name"] for m in people], "Someone says in their own words what was decided at their community meeting.")
            shutil.rmtree(tmp, ignore_errors=True)
            sure, slip, english = consent.explained(p, said, lang)
        print(f"  {people[a['member']]['name']}: {said} = {english} -> {sure} {slip or 'fits'}")
        if not slip:
            a |= {"back": said, "back_english": english, "grasp": sure, "slip": ""}
    x.answers.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    if not pipeline.sarvam.ready:
        print("Add SARVAM_API_KEY to .env first.")
        return 1
    x = SHOWS["ward" if "ward" in sys.argv else "society"]
    SCRIPT = x.script
    if "--explain" in sys.argv:
        explain(x)
        return 0
    if "--answers" in sys.argv:
        answers(x)
        return 0
    store.init()
    if not x.sound.exists() or "--record" in sys.argv:
        print("Recording the scripted meeting with Bulbul...")
        record(x)
    people = SCRIPT["members"]
    gid = store.insert("groups", token=store.token(), name="example build", lang="hi-IN", created=time.time())
    who = [store.insert("members", group_id=gid, token=store.token(), name=x["name"], lang=x["lang"], about=x["about"]) for x in people]
    try:
        old = SCRIPT.get("earlier") or {"title": "", "held_on": SCRIPT["held_on"], "promises": []}
        m0 = store.insert("meetings", group_id=gid, title=old["title"], held_on=old["held_on"], source="page", status="ready", created=time.time())
        early = [store.insert("promises", group_id=gid, meeting_id=m0, member_id=who[p["member"]], task=p["task"], first=1, last=1) for p in old["promises"]]
        name = f"meeting-{store.token()}.mp3"
        secs = audio.normalise(x.sound, config.DATA / name)
        mid = store.insert("meetings", group_id=gid, title=SCRIPT["title"], held_on=SCRIPT["held_on"], status="transcribing", audio=name,
                           seconds=secs, num_speakers=len(people), created=time.time())
        print(f"Transcribing {secs:.0f} seconds with Saaras...")
        pipeline._run(mid)
        m = _ok(mid)
        guess = {v: people[who.index(i)]["name"] if i else "not matched" for v, i in json.loads(m["voices"]).items()}
        print("Voices matched:", guess)
        if x.true.exists():
            named = _named(x, json.loads(m["lines"]))
            print("Voices named by the organiser:", {v: people[i]["name"] for v, i in named.items()})
            store.update("meetings", mid, voices=json.dumps({v: who[i] for v, i in named.items()}))
        store.update("meetings", mid, status="analysing")
        pipeline._run(mid)
        _ok(mid)
        print("Making voice notes...")
        for t in pipeline.record_texts(gid):  # translate afresh, so sample/ shows what the models say today
            store.run("DELETE FROM translations WHERE source=?", t)
        store.update("meetings", mid, status="publishing")
        pipeline._run(mid)
        m = _ok(mid)
        _compare(mid, early, SCRIPT["expected"])
        if not store.one("SELECT 1 FROM points WHERE meeting_id=?", mid):
            print("\nNothing was found, so sample/ was left as it was. Run this again.")
            return 1
        _save(x, m, who, early)
        moments(x)
        answers(x)
        print("\nSaved to sample/. Restart the app to see it.")
    finally:
        for m in store.rows("SELECT * FROM meetings WHERE group_id=?", gid):
            pipeline.drop_briefs(m["id"])
            if m["audio"]:
                (config.DATA / m["audio"]).unlink(missing_ok=True)
        store.run("DELETE FROM groups WHERE id=?", gid)
    return 0


def _ok(mid: int) -> dict:
    m = store.one("SELECT * FROM meetings WHERE id=?", mid)
    if m["status"] == "error":
        raise SystemExit(f"Stopped at {m['failed_step']}: {m['error']}")
    return m


def _save(x: Show, m: dict, who: list[int], early: list[int]) -> None:
    idx = lambda i: who.index(i) if i in who else None
    briefs = []
    for b in store.rows("SELECT * FROM briefs WHERE meeting_id=? AND member_id IS NOT NULL", m["id"]):
        i = idx(b["member_id"])
        if b["audio"]:
            shutil.copy(config.DATA / b["audio"], x.dir / f"brief-{i}.mp3")
        briefs.append({"member": i, "text": b["text"], "english": b["english"], "audio": f"{x.name}/brief-{i}.mp3" if b["audio"] else None})
    texts = pipeline.record_texts(m["group_id"])
    keep = lambda r, *drop: {k: v for k, v in r.items() if k not in ("id", "meeting_id", "group_id", *drop)}
    x.result.write_text(json.dumps({
        "audio": True, "seconds": m["seconds"], "lines": json.loads(m["lines"]),
        "voices": {v: idx(i) for v, i in json.loads(m["voices"]).items()},
        "points": [keep(p) for p in store.rows("SELECT * FROM points WHERE meeting_id=?", m["id"])],
        "promises": [{"member": idx(p["member_id"]), **keep(p, "member_id")} for p in store.rows("SELECT * FROM promises WHERE meeting_id=?", m["id"])],
        "updates": [{"earlier": early.index(u["promise_id"]), "state": u["state"], "first": u["first"], "last": u["last"]}
                    for u in store.rows("SELECT * FROM updates WHERE meeting_id=?", m["id"])],
        "briefs": briefs, "summaries": summaries(m), "translations": {x["lang"]: pipeline.cached(texts, x["lang"]) for x in x.script["members"] if x["lang"] != "en-IN"},
    }, ensure_ascii=False, indent=1), encoding="utf-8")


def summaries(m: dict) -> dict[str, str]:
    """In every language, so that nobody who opens the example waits for one."""
    return dict(zip(config.LANGS, pipeline.calls.map(lambda l: pipeline.write_summary(m, l), config.LANGS)))


def _compare(mid: int, early: list[int], want: dict) -> None:
    print("\nWhat should have come out:")
    for t, s in want["points"]:
        print(f"  [{s}] {t}")
    for w, t in want["promises"]:
        print(f"  {w}: {t}")
    for t, s in want["carried"]:
        print(f"  earlier promise [{s}]: {t}")
    print("\nWhat came out:")
    for p in store.rows("SELECT * FROM points WHERE meeting_id=? ORDER BY first", mid):
        print(f"  [{p['status']} {p['sure']:.2f}] {p['title']}" + (f"  (flagged: {p['check_note']})" if p["check_note"] else ""))
    for p in store.rows("SELECT p.*,b.name FROM promises p LEFT JOIN members b ON b.id=p.member_id WHERE meeting_id=? ORDER BY first", mid):
        print(f"  {p['name']}: {p['task']} {p['due']} (accepted {p['accepted']:.2f})")
    for pid in early:
        p = store.one("SELECT * FROM promises WHERE id=?", pid)
        print(f"  earlier promise [{p['status']}]: {p['task']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
