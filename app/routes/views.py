"""A meeting as the pages show it: the decisions with their proof and answers, the jobs, and the cloth woven from who spoke when."""
import json
from collections import Counter

from .. import changes, consent, pipeline, store
from ..pipeline import sarvam
from ..sarvam import SarvamError


def quote(item: dict, who) -> list[dict]:
    if not item.get("first"):
        return []
    lines = json.loads(item["lines"])[item["first"] - 1:item["last"]]
    return [{"who": who(l), "text": l["t"], "s": l["s"], "e": l["e"]} | ({"renamed": l["renamed"]} if l.get("renamed") else {}) for l in lines if l["t"]]


def words(texts: list[str], lang: str) -> dict[str, str]:
    """The record in the reader's language. If Sarvam cannot be reached, whatever is not translated yet stays in English."""
    if lang == "en-IN" or not sarvam.ready:
        return pipeline.cached(texts, lang)
    try:
        return pipeline.translate_many(texts, lang)
    except SarvamError:
        return pipeline.cached(texts, lang)


THREADS = 240


def cloth(m: dict, stamps: list[dict]) -> dict | None:
    """The meeting as a woven border: 240 threads across, each in the colour of whoever spoke most in that stretch, with a
    motif under each decision. `over` is a second person talking at the same time."""
    lines = json.loads(m["lines"]) if m["source"] == "audio" else []
    total = max([m["seconds"] or 0, *(l["e"] for l in lines)], default=0)
    if not lines or not total:
        return None
    who = list(json.loads(m["voices"]))
    share = [Counter() for _ in range(THREADS)]
    for l in lines:
        a, b = l["s"] / total * THREADS, l["e"] / total * THREADS
        for i in range(int(a), min(THREADS, int(b) + 1)):
            if l["v"] in who and min(b, i + 1) > max(a, i):
                share[i][who.index(l["v"])] += min(b, i + 1) - max(a, i)
    top = [[v for v, n in s.most_common(2) if n > 0.25] for s in share]
    where = lambda p: [lines[p["first"] - 1]["s"], lines[p["last"] - 1]["e"]]
    return {"slots": [x[0] if x else -1 for x in top], "over": [x[1] if len(x) > 1 else -1 for x in top],
            "marks": [[p["status"], *(min(THREADS - 1, int(s / total * THREADS)) for s in where(p))] for p in stamps]}


def view_meeting(m: dict, full: bool, tr: dict[str, str] | None = None, me: int | None = None) -> dict:
    tr = tr or {}
    t = lambda s: tr.get(s, s)
    names, who = pipeline._names(m) if m["source"] == "audio" else {}, pipeline.speaker(m)
    lines = json.loads(m["lines"])
    has_audio = bool(m["audio"])
    out = {"id": m["id"], "title": t(m["title"]), "held_on": m["held_on"], "status": m["status"], "source": m["source"],
           "seconds": m["seconds"], "has_audio": has_audio, "stale": bool(m["stale"]), "points": [], "promises": [], "updates": []}
    people = {r["id"]: r["name"] for r in store.rows("SELECT id,name FROM members WHERE group_id=?", m["group_id"])}
    ctx = {"lines": m["lines"]}
    told = lambda x: x | ({"title": t(x["title"])} if "title" in x else {"task": t(x["task"]), "due": "" if x["due_date"] else t(x["due"]), "who": people.get(x["member_id"])})
    history = lambda kind, p: (lambda h: h | {"before": [told(b) for b in h["before"]]})(changes.of_item(kind, p))
    out["removed"] = [told(x) for x in changes.gone(m["id"], "point")]
    at = lambda p: [lines[p["first"] - 1]["s"], lines[p["last"] - 1]["e"]] if m["source"] == "audio" and p["first"] else None
    aside = lambda p: bool(at(p)) and any(l.get("side") and l["s"] < at(p)[1] and l["e"] > at(p)[0] for l in lines)  # some were not listening
    points = store.rows("SELECT * FROM points WHERE meeting_id=? ORDER BY first,id", m["id"])
    out["cloth"] = cloth(m, points)
    for p in points:
        past = history("point", p)
        given = consent.answers(p, t)
        lost = [quote({"lines": m["lines"], "first": n, "last": n}, who)[0] for n in pipeline.lost_lines(p) if n <= len(lines)]
        out["points"].append({"id": p["id"], "title": t(p["title"]), "detail": t(p["detail"]), "status": p["status"],
                              "at": at(p), "quote": quote(p | ctx, who),
                              "tally": consent.tally(given, len(people))}
                             | ({"signs": given, "lost": lost} if full else {"mine": next((x for x in given if x["member_id"] == me), None), "missed": "" if not lost else "you" if people.get(me) in [x["who"] for x in lost] else "some"}) | past
                             | ({"check": "" if p["check_note"].startswith(pipeline.LOST) else p["check_note"], "sure": p["sure"], "over": aside(p)} if full else {}))
    for p in store.rows("SELECT * FROM promises WHERE meeting_id=? ORDER BY first,id", m["id"]):
        out["promises"].append({"id": p["id"], "task": t(p["task"]), "due": "" if p["due_date"] else t(p["due"]), "due_date": p["due_date"], "status": p["status"],
                                "member_id": p["member_id"], "who": people.get(p["member_id"]), "accepted": p["accepted"] >= 0.6,
                                "at": at(p), "quote": quote(p | ctx, who)} | history("promise", p))
    out["removed_jobs"] = [told(x) for x in changes.gone(m["id"], "promise")]
    for u in store.rows("SELECT u.*,p.task,p.member_id FROM updates u JOIN promises p ON p.id=u.promise_id WHERE u.meeting_id=?", m["id"]):
        out["updates"].append({"id": u["id"], "state": u["state"], "task": t(u["task"]), "who": people.get(u["member_id"]),
                               "quote": quote(u | ctx, who)})
    if full:
        voices = json.loads(m["voices"])
        out |= {"error": m["error"], "lines": [{"v": l["v"], "s": l["s"], "e": l["e"], "t": l["t"], "who": who(l), "w": l.get("w")} for l in lines],
                "voices": [{"voice": v, "member_id": mid, "label": names.get(v, v),
                            "says": max((l["t"] for l in lines if l["v"] == v), key=len, default="")[:220]} for v, mid in voices.items()]}
    return out
