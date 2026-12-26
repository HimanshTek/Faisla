"""The other ways the example meeting could have gone: python -m app.choices

In the story (/story) you answer for Raman. Each answer changes the meeting, so each one is a recording of its own: the example
meeting with a few new lines voiced by Bulbul and spliced in. Every version goes through the same steps as any upload, and what
Faisla made of it is saved in sample/choices.json for the story to show. Nothing about the endings is written by hand.
"""
import json
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import audio, config, pipeline, store
from .example import SCRIPT, _ok

# Who says what, when Raman does not simply say "Yes, agreed". The numbers are seconds into sample/meeting.mp3.
NEW = {
    "ask": [[3, "en-IN", "Sorry, I did not follow that. What are we agreeing to?"],
            [0, "hi-IN", "Raman जी, lift repair. 18,000 रुपये तक। पहले दो और quotes लेंगे।"]],
    "wait": [[3, "en-IN", "I cannot agree yet. How many days will the lift be closed? I cannot use the stairs."],
             [0, "hi-IN", "सही बात है। तो lift पर आज फ़ैसला नहीं। पहले company से पूछेंगे कि कितने दिन लगेंगे।"]],
    "quiet": [[0, "hi-IN", "Raman जी? अच्छा, चलिए।"]],
}
ASKED, ANSWERED, NEXT = 33.1, 34.9, (55.35, 62.95)
WAYS = {f"{a}-{b}": (a, b) for a in ("yes", "wait", "quiet") for b in ("accounts", "nothing")}
OUT = config.SAMPLE / "choices.json"


def voice_new(tmp: Path) -> dict:
    """All the new lines in one file, sample/choices.mp3, with the time of each."""
    times, parts, at = {}, [], 0.0
    for name, lines in NEW.items():
        times[name] = []
        for i, (who, lang, text) in enumerate(lines):
            f = tmp / f"{name}{i}.mp3"
            f.write_bytes(pipeline.sarvam.speak(text, lang, SCRIPT["members"][who]["voice"]))
            long = audio.seconds(f)
            times[name].append([who, lang[:2], round(at, 2), round(at + long, 2), text])
            parts.append(f)
            at += long + 0.6
    n = len(parts)
    audio._ff(*[x for f in parts for x in ("-i", str(f))], "-filter_complex",
              "".join(f"[{i}:a]aresample=24000,apad=pad_dur=0.6[a{i}];" for i in range(n)) + "".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[out]",
              "-map", "[out]", "-ac", "1", "-b:a", "96k", str(config.SAMPLE / "choices.mp3"))
    return times


def splice(way: tuple[str, str], times: dict, out: Path) -> list[tuple]:
    """One version of the meeting. Returns who speaks when in it, to name the voices the way an organiser would."""
    first, second = way
    cuts = [("m", 0, ASKED if first != "yes" else NEXT[0])]
    if first != "yes":
        cuts += [("c", times[first][0][2], times[first][-1][3] + 0.4), ("m", ANSWERED, NEXT[0])]
    cuts += [("m", *NEXT)] if second == "accounts" else []
    cuts += [("m", NEXT[1], 81.2)]
    f = "".join(f"[{0 if s == 'm' else 1}:a]atrim={a}:{b},asetpts=PTS-STARTPTS,aresample=24000[p{i}];" for i, (s, a, b) in enumerate(cuts))
    audio._ff("-i", str(config.SAMPLE / "meeting.mp3"), "-i", str(config.SAMPLE / "choices.mp3"), "-filter_complex",
              f + "".join(f"[p{i}]" for i in range(len(cuts))) + f"concat=n={len(cuts)}:v=0:a=1[out]", "-map", "[out]", "-ac", "1", "-b:a", "96k", str(out))
    d = json.loads((config.SAMPLE / "example.json").read_text(encoding="utf-8"))
    main = [(d["voices"][l["v"]], l["s"], l["e"]) for l in d["lines"]]
    who, at = [], 0.0
    for s, a, b in cuts:
        for w, x, y in main if s == "m" else [(l[0], l[2], l[3]) for l in times[first]]:
            if x < b and y > a:
                who.append((w, at + max(x, a) - a, at + min(y, b) - a))
        at += b - a
    return who


def run(name: str, times: dict, tmp: Path) -> dict:
    src = tmp / f"{name}.mp3"
    truth = splice(WAYS[name], times, src)
    people = SCRIPT["members"]
    gid = store.insert("groups", token=store.token(), name=SCRIPT["group"]["name"], lang="hi-IN", created=time.time())
    ids = [store.insert("members", group_id=gid, token=store.token(), name=x["name"], lang=x["lang"], about=x["about"]) for x in people]
    try:
        file = f"meeting-{store.token()}.mp3"
        secs = audio.normalise(src, config.DATA / file)
        mid = store.insert("meetings", group_id=gid, title=SCRIPT["title"], held_on=SCRIPT["held_on"], status="transcribing", audio=file, seconds=secs, num_speakers=len(people), created=time.time())
        pipeline._run(mid)
        m = _ok(mid)
        lines = json.loads(m["lines"])
        heard = {v: max(range(4), key=lambda w: sum(max(0, min(l["e"], y) - max(l["s"], x)) for l in lines if l["v"] == v for k, x, y in truth if k == w)) for v in json.loads(m["voices"])}
        store.update("meetings", mid, voices=json.dumps({v: ids[w] for v, w in heard.items()}), status="analysing")
        for step in ("analysing", "publishing"):
            store.update("meetings", mid, status=step)
            pipeline._run(mid)
            _ok(mid)
        b = store.one("SELECT * FROM briefs WHERE meeting_id=? AND member_id=?", mid, ids[3])
        if b["audio"]:
            audio._ff("-i", str(config.DATA / b["audio"]), "-ac", "1", "-b:a", "48k", str(config.SAMPLE / f"choice-{name}.mp3"))
        return {"points": [{k: p[k] for k in ("title", "detail", "status", "sure", "check_note")} for p in store.rows("SELECT * FROM points WHERE meeting_id=? ORDER BY first", mid)],
                "promises": [{"who": p["name"], **{k: p[k] for k in ("task", "due", "due_date", "accepted")}} for p in
                             store.rows("SELECT p.*,b.name FROM promises p LEFT JOIN members b ON b.id=p.member_id WHERE meeting_id=? ORDER BY first", mid)],
                "letter": {"text": b["text"], "english": b["english"], "audio": bool(b["audio"])}}
    finally:
        for m in store.rows("SELECT * FROM meetings WHERE group_id=?", gid):
            pipeline.drop_briefs(m["id"])
            if m["audio"]:
                (config.DATA / m["audio"]).unlink(missing_ok=True)
        store.run("DELETE FROM groups WHERE id=?", gid)


def main() -> int:
    if not pipeline.sarvam.ready:
        print("Add SARVAM_API_KEY to .env first.")
        return 1
    store.init()
    tmp = Path(tempfile.mkdtemp())
    try:
        kept = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() and "--again" not in sys.argv else {"lines": voice_new(tmp), "ways": {}}
        todo = [n for n in WAYS if n not in kept["ways"]]
        with ThreadPoolExecutor(3) as pool:
            for name, got in zip(todo, pool.map(lambda n: run(n, kept["lines"], tmp), todo)):
                kept["ways"][name] = got
                OUT.write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"\n## {name}", *[f"  [{p['status']} {p['sure']:.2f} {p['check_note']}] {p['title']}. {p['detail']}" for p in got["points"]],
                      *[f"  {p['who']}: {p['task']} {p['due']} ({p['accepted']:.2f})" for p in got["promises"]], "  " + got["letter"]["english"], sep="\n", flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
