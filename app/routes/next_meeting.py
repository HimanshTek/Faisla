"""What is still pending: reminders, the note that opens the next meeting, and the agent that prepares it."""
import base64
import json
import time
from datetime import date

from fastapi import APIRouter, Request

from .. import config, consent, pipeline, planner, store
from ..pipeline import sarvam
from ..sarvam import SarvamError
from .base import cap, Fail, group_of, item_of, language
from .views import words

router = APIRouter()


@router.post("/api/g/{token}/promises/{pid}/remind")
def remind(token: str, pid: int, request: Request):
    """Writes the reminder. The organiser sends it; Faisla never messages anyone by itself."""
    g = group_of(token)
    p = item_of("promise", g["id"], pid)
    who = store.one("SELECT * FROM members WHERE id=?", p["member_id"] or 0)
    if not who:
        raise Fail(409, "Choose who this job belongs to first.")
    m = store.one("SELECT held_on,source FROM meetings WHERE id=?", p["meeting_id"])
    said = "this was written down as your job" if m["source"] == "page" else "you agreed to do this" if p["accepted"] >= 0.6 else "you were asked to do this"
    due = pipeline._when(p)
    text = (f"Hello {who['name']}. At the {g['name']} meeting on {date.fromisoformat(m['held_on']):%d %B}, {said}: {p['task']}{due}. "
            "Is it done? You can answer by voice from this link.")
    if who["lang"] != "en-IN" and sarvam.ready:
        cap("replies", config.VOICE_REPLIES_PER_DAY)
        text = sarvam.translate(text, who["lang"])  # not cached: it holds a name
    link = f"{_origin(request)}/m/{who['token']}"
    return {"text": f"{text}\n{link}", "who": who["name"]}


def _origin(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0]
    return f"{'https' if proto == 'https' else 'http'}://{request.headers.get('host', 'localhost')}"


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


@router.post("/api/g/{token}/agenda")
def agenda(token: str):
    """The note that opens the next meeting: what was promised and is still not done."""
    g = group_of(token)
    todo = store.rows("SELECT p.task,p.due,p.due_date,b.name FROM promises p LEFT JOIN members b ON b.id=p.member_id JOIN meetings m ON m.id=p.meeting_id "
                      "WHERE p.group_id=? AND p.status='pending' ORDER BY m.held_on,p.id", g["id"])
    done = store.one("SELECT count(*) n FROM promises WHERE group_id=? AND status='done'", g["id"])["n"]
    against = consent.contested(g["id"])
    if not todo and not against:
        raise Fail(409, "Nothing is pending, so there is nothing to read out.")
    say = [f"Before we start: {done} job{'s are' if done != 1 else ' is'} finished and {len(todo) or 'none'} {'is' if len(todo) == 1 else 'are'} still pending."]
    say += [f"{p['name'] or 'No one yet'}: {p['task']}{', ' + pipeline.when(p) if pipeline.when(p) else ''}." for p in todo[:12]]
    if len(todo) > 12:
        say.append(f"And {len(todo) - 12} more.")
    say += [f"To talk about again: {x['title'].rstrip('.')}. Since the last meeting, {_and(x['no'])} said no to it." for x in against[:6]]
    english = "\n".join(say)
    if not sarvam.ready:
        return {"text": english, "audio": None, "lang": "en-IN"}
    cap("replies", config.VOICE_REPLIES_PER_DAY)
    text, spoken = sarvam.translate(english, g["lang"]), None
    if config.LANGS[g["lang"]][2]:

        spoken = "data:audio/mpeg;base64," + base64.b64encode(sarvam.speak(text, g["lang"])).decode()
    return {"text": text, "audio": spoken, "lang": g["lang"]}


@router.post("/api/g/{token}/plan")
def prepare(token: str):
    """Asks the agent to prepare the next meeting. It works in the background, and the page asks how far it is."""
    g = group_of(token)
    if not sarvam.ready:
        raise Fail(503, "This needs a Sarvam API key.")
    if not planner.open_points(g["id"]):
        raise Fail(409, "Everything is settled, so there is nothing to prepare.")
    cap("plans", config.PLANS_PER_DAY)
    planner.start(g)
    return {"status": "working"}


@router.get("/api/g/{token}/plan")
def get_plan(token: str, lang: str = "en-IN"):
    g = group_of(token)
    n = store.one("SELECT * FROM plans WHERE group_id=?", g["id"])
    if not n or n["status"] == "working" and n["made"] < time.time() - planner.SECONDS - 60:
        return {"status": "none", "open": len(planner.open_points(g["id"]))}
    tr = words(pipeline.record_texts(g["id"]), language(lang))
    t = lambda s: tr.get(s, s)
    point = lambda pid: store.one("SELECT p.id,p.title,p.status,p.check_note,p.first,p.last,m.id AS meeting_id,m.held_on,m.audio IS NOT NULL AS has_audio FROM points p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=? AND m.group_id=?", pid, g["id"])
    if n["status"] == "working":
        return {"status": "working", "steps": [{"did": s["did"], "about": t(p["title"]) if s["point"] and (p := point(s["point"])) else ""} for s in json.loads(n["steps"])]}
    items = json.loads(n["items"])
    said = [x[k] for x in items for k in ("ask", "because") if x[k]]
    try:
        own = pipeline.sentences(said, lang) if lang != "en-IN" else {}
    except SarvamError:
        own = {}
    now, out = {p["id"]: p for p in planner.open_points(g["id"])}, []
    for x in items:
        if x["point"] not in now:
            continue  # settled or removed since
        p, needs = point(x["point"]), []
        for ref in x["needs"]:
            if ref[0] == "J" and (j := store.one("SELECT p.*,b.name AS who FROM promises p LEFT JOIN members b ON b.id=p.member_id WHERE p.id=? AND p.group_id=?", int(ref[1:]), g["id"])):
                needs.append({"kind": "promise", "id": j["id"], "title": t(j["task"]), "who": j["who"], "due": "" if j["due_date"] else t(j["due"]), "due_date": j["due_date"], "status": j["status"]})
            elif ref[0] == "P" and (e := point(int(ref[1:]))):
                needs.append({"kind": "point", "id": e["id"], "title": t(e["title"]), "status": e["status"], "held_on": e["held_on"], "meeting_id": e["meeting_id"]})
        out.append({"id": p["id"], "title": t(p["title"]), "status": p["status"], "why": now[p["id"]]["why"], "held_on": p["held_on"], "meeting_id": p["meeting_id"], "has_audio": bool(p["has_audio"]),
                    "ask": own.get(x["ask"], x["ask"]), "because": own.get(x["because"], x["because"]), "needs": needs})
    return {"status": n["status"], "items": out, "made": n["made"], "old": n["source"] != planner.print_of(g["id"])}
