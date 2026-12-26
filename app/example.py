"""The example society, and `python -m app.example` to rebuild it with real Sarvam output.

Until that command has been run, the example is the hand-written record in sample/script.json: it has no audio, and
the page says so. Running it voices the script with Bulbul, puts the audio through the same pipeline as any upload,
prints what came out against what should have, and saves the result in sample/ for the site to show.
"""
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from . import audio, config, pipeline, store

SCRIPT = json.loads((config.SAMPLE / "script.json").read_text(encoding="utf-8"))
RESULT = config.SAMPLE / "example.json"


def create() -> str:
    """Give this visitor their own copy, so they can tick things off without changing anyone else's."""
    d = json.loads(RESULT.read_text(encoding="utf-8")) if RESULT.exists() and (config.SAMPLE / "meeting.mp3").exists() else _by_hand()
    t, now = store.token(), time.time()
    gid = store.insert("groups", token=t, name=SCRIPT["group"]["name"], lang=SCRIPT["group"]["lang"], example=1 if d["audio"] else 2, created=now)
    who = [store.insert("members", group_id=gid, token=store.token(), name=x["name"], lang=x["lang"], about=x["about"]) for x in SCRIPT["members"]]
    old, promises = SCRIPT["earlier"], {}
    page = [{"v": "page", "s": 0, "e": 0, "t": l} for l in old["lines"]]
    m0 = store.insert("meetings", group_id=gid, title=old["title"], held_on=old["held_on"], source="page", status="ready",
                      lines=json.dumps(page, ensure_ascii=False), created=now)
    state = {u["earlier"]: u["state"] for u in d["updates"]}
    for i, p in enumerate(old["promises"]):
        promises[i] = store.insert("promises", group_id=gid, meeting_id=m0, member_id=who[p["member"]], task=p["task"],
                                   status=state.get(i, "pending"), first=p["first"], last=p["last"])
    m1 = store.insert("meetings", group_id=gid, title=SCRIPT["title"], held_on=SCRIPT["held_on"], status="ready", created=now,
                      audio="sample" if d["audio"] else None, seconds=d["seconds"], lines=json.dumps(d["lines"], ensure_ascii=False),
                      voices=json.dumps({v: who[i] if i is not None else None for v, i in d["voices"].items()}))
    for p in d["points"]:
        store.insert("points", meeting_id=m1, **p)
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


def _by_hand() -> dict:
    lines, at = [], 0.0
    for who, _, text, *_ in SCRIPT["lines"]:
        end = at + max(1.2, len(text) / 14)
        lines.append({"v": str(who), "s": round(at, 1), "e": round(end, 1), "t": text})
        at = end + 0.5
    h = SCRIPT["by_hand"]
    return {"audio": False, "seconds": at, "lines": lines, "voices": {str(i): i for i in range(len(SCRIPT["members"]))},
            **{k: h[k] for k in ("points", "promises", "updates", "briefs", "translations")}}


# ---------------------------------------------------------------- python -m app.example
def record(out: Path) -> None:
    """Voice the script and mix it, letting one person talk over another where the script says so."""
    tmp = Path(tempfile.mkdtemp())
    try:
        args, delays, at = [], [], 0.0
        for i, (who, lang, text, *mark) in enumerate(SCRIPT["lines"]):
            f = tmp / f"{i}.mp3"
            f.write_bytes(pipeline.sarvam.speak(text, lang, SCRIPT["members"][who]["voice"]))
            if mark:
                at = max(0.0, at - 1.6)
            args += ["-i", str(f)]
            delays.append(f"[{i}:a]aresample=24000,adelay={int(at * 1000)}:all=1[a{i}]")
            at += audio.seconds(f) + 0.45
            print(f"  voiced line {i + 1} of {len(SCRIPT['lines'])}")
        n = len(delays)
        mix = ";".join(delays) + ";" + "".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0[out]"
        audio._ff(*args, "-filter_complex", mix, "-map", "[out]", "-ac", "1", "-b:a", "96k", str(out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    if not pipeline.sarvam.ready:
        print("Add SARVAM_API_KEY to .env first.")
        return 1
    store.init()
    if not (config.SAMPLE / "meeting.mp3").exists() or "--record" in sys.argv:
        print("Recording the scripted meeting with Bulbul...")
        record(config.SAMPLE / "meeting.mp3")
    people = SCRIPT["members"]
    gid = store.insert("groups", token=store.token(), name="example build", lang="hi-IN", created=time.time())
    who = [store.insert("members", group_id=gid, token=store.token(), name=x["name"], lang=x["lang"], about=x["about"]) for x in people]
    try:
        old = SCRIPT["earlier"]
        m0 = store.insert("meetings", group_id=gid, title=old["title"], held_on=old["held_on"], source="page", status="ready", created=time.time())
        early = [store.insert("promises", group_id=gid, meeting_id=m0, member_id=who[p["member"]], task=p["task"], first=1, last=1) for p in old["promises"]]
        name = f"meeting-{store.token()}.mp3"
        secs = audio.normalise(config.SAMPLE / "meeting.mp3", config.DATA / name)
        mid = store.insert("meetings", group_id=gid, title=SCRIPT["title"], held_on=SCRIPT["held_on"], status="transcribing", audio=name,
                           seconds=secs, num_speakers=len(people), created=time.time())
        print(f"Transcribing {secs:.0f} seconds with Saaras...")
        pipeline._run(mid)
        m = _ok(mid)
        guess = {v: people[who.index(i)]["name"] if i else "not matched" for v, i in json.loads(m["voices"]).items()}
        print("Voices matched:", guess)
        store.update("meetings", mid, status="analysing")
        pipeline._run(mid)
        _ok(mid)
        print("Making voice notes...")
        for t in pipeline.record_texts(gid):  # translate afresh, so sample/ shows what the models say today
            store.run("DELETE FROM translations WHERE source=?", t)
        store.update("meetings", mid, status="publishing")
        pipeline._run(mid)
        m = _ok(mid)
        _compare(mid, early)
        if not store.one("SELECT 1 FROM points WHERE meeting_id=?", mid):
            print("\nNothing was found, so sample/ was left as it was. Run this again.")
            return 1
        _save(m, who, early)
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


def _save(m: dict, who: list[int], early: list[int]) -> None:
    idx = lambda i: who.index(i) if i in who else None
    briefs = []
    for b in store.rows("SELECT * FROM briefs WHERE meeting_id=? AND member_id IS NOT NULL", m["id"]):
        i = idx(b["member_id"])
        if b["audio"]:
            shutil.copy(config.DATA / b["audio"], config.SAMPLE / f"brief-{i}.mp3")
        briefs.append({"member": i, "text": b["text"], "english": b["english"], "audio": f"sample/brief-{i}.mp3" if b["audio"] else None})
    texts = pipeline.record_texts(m["group_id"])
    keep = lambda r, *drop: {k: v for k, v in r.items() if k not in ("id", "meeting_id", "group_id", *drop)}
    RESULT.write_text(json.dumps({
        "audio": True, "seconds": m["seconds"], "lines": json.loads(m["lines"]),
        "voices": {v: idx(i) for v, i in json.loads(m["voices"]).items()},
        "points": [keep(p) for p in store.rows("SELECT * FROM points WHERE meeting_id=?", m["id"])],
        "promises": [{"member": idx(p["member_id"]), **keep(p, "member_id")} for p in store.rows("SELECT * FROM promises WHERE meeting_id=?", m["id"])],
        "updates": [{"earlier": early.index(u["promise_id"]), "state": u["state"], "first": u["first"], "last": u["last"]}
                    for u in store.rows("SELECT * FROM updates WHERE meeting_id=?", m["id"])],
        "briefs": briefs, "summaries": summaries(m), "translations": {x["lang"]: pipeline.cached(texts, x["lang"]) for x in SCRIPT["members"] if x["lang"] != "en-IN"},
    }, ensure_ascii=False, indent=1), encoding="utf-8")


def summaries(m: dict) -> dict[str, str]:
    """In every language, so that nobody who opens the example waits for one."""
    return dict(zip(config.LANGS, pipeline.calls.map(lambda l: pipeline.write_summary(m, l), config.LANGS)))


def _compare(mid: int, early: list[int]) -> None:
    want = SCRIPT["expected"]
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
