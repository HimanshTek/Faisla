"""One member's page: the letter, their answers, and what they say a yes was for."""
import time

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from .. import changes, config, consent, pipeline, store
from ..pipeline import sarvam
from ..sarvam import SarvamError
from .base import cap, dictated, Fail, item_of, language, member_of, missing
from .groups import cast
from .messages import messages_of
from .proof import clip
from .views import quote, view_meeting

router = APIRouter()


class Choice(BaseModel):
    lang: str


@router.put("/api/m/{token}/lang")
def choose_language(token: str, c: Choice):
    b = member_of(token)
    store.update("members", b["id"], lang=language(c.lang))
    new = messages_of(b["group_id"])[:1]
    if new and new[0]["status"] == "ready" and sarvam.ready and c.lang != new[0]["lang"] and not store.one("SELECT 1 FROM spoken WHERE message_id=? AND lang=?", new[0]["id"], c.lang):
        pipeline.saying.submit(pipeline.say_in, new[0]["id"], c.lang)
    return {"ok": True}


@router.post("/api/m/{token}/letter/{mid}")
def letter(token: str, mid: int):
    """Writes this meeting's letter in the language the member has just chosen."""
    b = member_of(token)
    m = store.one(f"SELECT m.* FROM meetings m WHERE m.id=? AND m.group_id=? AND {store.SHARED}", mid, b["group_id"]) or missing("This meeting is not shared yet.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so voice notes cannot be made yet.")
    cap("replies", config.VOICE_REPLIES_PER_DAY)
    pipeline.letter_in(m, b)
    return {"ok": True}


@router.get("/api/m/{token}")
def get_member(token: str):
    b = member_of(token)
    lang, gid = b["lang"], b["group_id"]
    tr = pipeline.cached(pipeline.record_texts(gid), lang)
    out = []
    for m in store.rows(f"SELECT m.* FROM meetings m WHERE m.group_id=? AND {store.SHARED} AND m.source='audio' ORDER BY m.held_on DESC,m.id DESC LIMIT 6", gid):
        v = view_meeting(m, full=False, tr=tr, me=b["id"])
        br = pipeline.letter_for(m["id"], b)
        v["brief"] = {"text": br["text"], "audio": bool(br["audio"])} if br else None
        v["summary"] = pipeline.summary_of(m, lang)
        v["unwritten"] = not br and sarvam.ready  # they changed their language, so this letter has to be written again
        for k in ("promises", "updates", "removed_jobs"):
            v.pop(k)
        out.append(v)
    mine = store.rows("SELECT p.*,m.held_on,m.audio,m.source,m.lines,m.voices,m.group_id AS gid FROM promises p JOIN meetings m ON m.id=p.meeting_id "
                      f"WHERE p.member_id=? AND {store.SHARED} AND p.status!='dropped' ORDER BY p.status='done',m.held_on DESC", b["id"])
    jobs = []
    for p in mine:
        jobs.append({"id": p["id"], "task": tr.get(p["task"], p["task"]), "due": "" if p["due_date"] else tr.get(p["due"], p["due"]), "due_date": p["due_date"], "status": p["status"],
                     "accepted": p["accepted"] >= 0.6, "held_on": p["held_on"], "has_audio": bool(p["audio"]), "quote": quote(p, pipeline.speaker(p))} | (lambda h: h | {"before": [
                         {"task": tr.get(x["task"], x["task"]), "due": "" if x["due_date"] else tr.get(x["due"], x["due"]), "due_date": x["due_date"], "on": x["on"]} for x in h["before"]]})(changes.job_for(p, b["id"])))
    lost = [x | {"task": tr.get(x["task"], x["task"])} for x in changes.jobs_lost(b["id"], gid)]
    said = None
    for n in messages_of(gid)[:1]:  # the newest one only
        r = store.one("SELECT text,audio,own FROM spoken WHERE message_id=? AND lang=?", n["id"], lang)
        said = {"id": n["id"], "from": n["name"], "created": n["created"], "original": n["lang"], "lang": lang if r else n["lang"], "text": r["text"] if r else n["text"],
                "has_audio": bool(r["audio"]) if r else True, "own": bool(r and r["own"]), "coming": not r and lang != n["lang"] and n["status"] == "working"}
    return {"name": b["name"], "group": b["group_name"], "lang": lang, "jobs": jobs, "lost": lost, "deleted": changes.meetings_lost(gid), "meetings": out, "message": said, "live": sarvam.ready,
            "talk": bool(sarvam.can_talk and out and config.LANGS[lang][2]), "cast": _all_of(gid)}


def _all_of(gid: int) -> dict | None:
    g = store.one("SELECT token FROM groups WHERE id=? AND example>0", gid)
    return {"organiser": g["token"], "people": cast(gid)} if g else None


@router.post("/api/m/{token}/talk")
async def talk(token: str):
    """Opens one live talk with the voice agent about this person's latest meeting. The agent is told what this page already shows, and nothing else."""
    b = member_of(token)
    m = store.one(f"SELECT m.* FROM meetings m WHERE m.group_id=? AND {store.SHARED} AND m.source='audio' ORDER BY m.held_on DESC,m.id DESC", b["group_id"]) or missing("Nothing has been shared yet. Come back after the next meeting.")
    if not sarvam.can_talk or not config.LANGS[b["lang"]][2]:
        raise Fail(503, "Talking is not switched on here. Read your letter, or listen to it.")
    cap("talks", config.TALKS_PER_DAY)
    url = await run_in_threadpool(sarvam.talk_address, f"member-{b['id']}")
    return {"url": url, "seconds": config.TALK_SECONDS, "language": config.LANGS[b["lang"]][0],
            "variables": {"member_name": b["name"], "group_name": b["group_name"], "record": pipeline.talk_facts(m, b)}}


@router.get("/api/m/{token}/clip/{kind}/{iid}.mp3")
def clip_for_member(token: str, kind: str, iid: int):
    b = member_of(token)
    if not item_of(kind, b["group_id"], iid)["shared"]:
        missing("This meeting is not shared yet.")
    return clip(b["group_id"], kind, iid)


@router.get("/api/m/{token}/brief/{mid}.mp3")
def brief_audio(token: str, mid: int):
    b = member_of(token)
    r = store.one("SELECT 1 FROM meetings WHERE id=? AND group_id=?", mid, b["group_id"]) and pipeline.letter_for(mid, b)
    if not r or not r["audio"]:
        missing("There is no voice note for this meeting.")
    f = (config.ROOT if r["audio"].startswith("sample/") else config.DATA) / r["audio"]
    return FileResponse(f, media_type="audio/mpeg")


@router.post("/api/m/{token}/reply")
async def reply(token: str, kind: str = Form(...), item: int = Form(...), text: str = Form("", max_length=600),
                intent: str = Form(""), here: bool = Form(False), file: UploadFile | None = File(None)):
    b = member_of(token)
    if kind not in ("point", "promise"):
        missing("Not found.")
    it = item_of(kind, b["group_id"], item)
    if not it["shared"]:
        missing("This meeting is not shared yet.")
    if kind == "promise" and it["member_id"] != b["id"]:
        raise Fail(403, "This job belongs to someone else.")

    said, sign = " ".join(text.split()), {}
    if (file is not None or said) and sarvam.ready:
        cap("replies", config.VOICE_REPLIES_PER_DAY)
    if file is not None:
        names = [r["name"] for r in store.rows("SELECT name FROM members WHERE group_id=?", b["group_id"])]
        said, _ = await dictated(file, b["lang"], names, "Someone is saying how a job they took on is going." if kind == "promise"
                                  else "Someone is answering a decision made at their community meeting.", keep=sign if kind == "point" else None)
    about = it["title"] if kind == "point" else it["task"]
    if intent in pipeline.INTENTS[kind]:
        english, sure, settled = await run_in_threadpool(pipeline.answer_in_english, said, b["lang"], about) if said and sarvam.ready else said, 1.0, 1
    elif said and sarvam.ready:
        english = await run_in_threadpool(pipeline.answer_in_english, said, b["lang"], about)
        intent, sure = await run_in_threadpool(pipeline.read_reply, kind, about, english)
        settled = int(sure >= 0.7 and intent != "other")
    else:
        raise Fail(422, "Say or choose an answer.")
    store.run("UPDATE replies SET voice=NULL WHERE settled=0 AND created<?", time.time() - 3600)  # nobody said what these meant
    rid = store.insert("replies", member_id=b["id"], text=said, english=english, intent=intent, sure=sure, settled=settled,
                       created=time.time(), here=int(here), **{f"{kind}_id": item}, **sign)
    if settled:
        _apply(kind, item, intent, b["id"], rid)
        if kind == "point" and intent == "accept":
            await run_in_threadpool(_already_said, it, rid)
    return {"id": rid, "heard": said, "intent": intent, "settled": bool(settled)}


def _already_said(p: dict, rid: int) -> None:
    """Someone who says "Yes, mend the lift" has said what the yes is for, so they are not asked a second time. A bare yes is."""
    r = store.one("SELECT text,lang FROM replies r JOIN members b ON b.id=r.member_id WHERE r.id=?", rid)
    if not r["text"] or not sarvam.ready:
        return
    try:
        sure, slip, english = consent.explained(p, r["text"], r["lang"])
    except SarvamError:
        return  # the yes itself is saved, and the page asks
    if not slip:
        store.update("replies", rid, back=r["text"], back_english=english, grasp=sure)


class Confirm(BaseModel):
    intent: str


@router.post("/api/m/{token}/reply/{rid}/confirm")
def confirm_reply(token: str, rid: int, c: Confirm):
    b = member_of(token)
    r = store.one("SELECT * FROM replies WHERE id=? AND member_id=?", rid, b["id"]) or missing("This reply was deleted.")
    kind = "point" if r["point_id"] else "promise"
    if c.intent not in pipeline.INTENTS[kind]:
        raise Fail(422, "Choose one of the answers.")
    store.update("replies", rid, intent=c.intent, settled=1)
    _apply(kind, r[f"{kind}_id"], c.intent, b["id"], rid)
    if kind == "point" and c.intent == "accept":
        _already_said(item_of("point", b["group_id"], r["point_id"]), rid)
    return {"ok": True}


@router.post("/api/m/{token}/sign/{pid}/back")
async def say_it_back(token: str, pid: int, text: str = Form("", max_length=600), file: UploadFile | None = File(None)):
    """Someone who said yes says in their own words what they said yes to, and until that fits, the yes does not count (see consent.py).
    The words are kept beside the yes, the sound is not."""
    b = member_of(token)
    p = item_of("point", b["group_id"], pid)
    r = store.one("SELECT id,intent FROM replies WHERE point_id=? AND member_id=? AND settled=1 ORDER BY id DESC LIMIT 1", pid, b["id"])
    if not p["shared"] or not r or r["intent"] != "accept":
        raise Fail(409, "Answer the decision first.")
    if not sarvam.ready:
        raise Fail(503, "Speaking is not switched on yet. Type or use the buttons instead.")
    said = " ".join(text.split())
    if file is None and not said:
        raise Fail(422, "Say or type it in your own words.")
    cap("replies", config.VOICE_REPLIES_PER_DAY)
    if file is not None:
        names = [x["name"] for x in store.rows("SELECT name FROM members WHERE group_id=?", b["group_id"])]
        said, _ = await dictated(file, b["lang"], names, "Someone says in their own words what was decided at their community meeting.")
    sure, slip, english = await run_in_threadpool(consent.explained, p, said, b["lang"])
    store.update("replies", r["id"], back=said, back_english=english, grasp=sure, slip=slip)
    return {"heard": said, "ok": not slip, "slip": slip}


@router.delete("/api/m/{token}/sign/{pid}")
def take_back(token: str, pid: int):
    """Everything this person ever answered to this decision goes, their voice included."""
    b = member_of(token)
    item_of("point", b["group_id"], pid)
    store.run("DELETE FROM replies WHERE member_id=? AND point_id=?", b["id"], pid)
    return {"ok": True}


def _apply(kind: str, iid: int, intent: str, member_id: int, rid: int) -> None:
    # A reply never rewrites a decision: it is attached to it, for the organiser to see.
    if kind == "promise" and intent in ("done", "not_yet", "cannot"):
        store.update("promises", iid, status="done" if intent == "done" else "pending")
    if kind == "point":  # a new answer replaces the old one, and the old voice is not kept
        store.run("UPDATE replies SET voice=NULL,shape='' WHERE point_id=? AND member_id=? AND id<?", iid, member_id, rid)
