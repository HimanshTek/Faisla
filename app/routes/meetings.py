"""A meeting from the recording to the letters, and every correction the organiser makes."""
import json
import re
import time
from datetime import date

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import audio, changes, config, consent, pipeline, planner, store
from ..pipeline import sarvam
from ..sarvam import SarvamError
from .base import cap, Fail, group_of, item_of, language, meeting_of, missing, save_upload, something_said
from .views import view_meeting, words

router = APIRouter()


def _date(s: str) -> str:
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        raise Fail(422, "Choose the date of the meeting.") from None


@router.post("/api/g/{token}/meetings")
async def new_meeting(token: str, file: UploadFile = File(...), title: str = Form(...), held_on: str = Form(...),
                      consent: bool = Form(False), num_speakers: int | None = Form(None), lang: str = Form("en-IN")):
    g = group_of(token)
    if not consent:
        raise Fail(422, "Confirm that everyone knew the meeting was being recorded.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so recordings cannot be processed yet.")
    language(lang)
    held, title = _date(held_on), " ".join(title.split())[:120] or "Meeting"
    cap("meetings", config.MEETINGS_PER_DAY)
    raw, final = config.DATA / f"up-{store.token()}", f"meeting-{store.token()}.mp3"
    try:
        await save_upload(file, raw, config.MAX_UPLOAD_MB)

        secs = await run_in_threadpool(audio.normalise, raw, config.DATA / final, config.MAX_MINUTES * 60 + 30)
        if secs > config.MAX_MINUTES * 60 + 5:
            raise Fail(413, "This recording is longer than {n} minutes. Trim it, then upload again.", n=config.MAX_MINUTES)
        if secs < 3:
            raise Fail(422, "This recording is only a few seconds long. Choose the full meeting.")
        await something_said(config.DATA / final)
    except BaseException:
        unlink(final)
        raise
    finally:
        raw.unlink(missing_ok=True)
    try:
        title = await run_in_threadpool(pipeline.in_english, title, lang)
    except SarvamError:
        pass  # the name of the meeting can wait; the recording matters more
    mid = store.insert("meetings", group_id=g["id"], title=title, held_on=held, status="transcribing", audio=final, seconds=secs,
                       num_speakers=num_speakers if num_speakers and 1 <= num_speakers <= 20 else None, created=time.time())
    pipeline.enqueue(mid)
    return {"id": mid}


@router.post("/api/g/{token}/register")
async def read_register(token: str, file: UploadFile = File(...), held_on: str = Form(...), lang: str = Form("hi-IN")):
    """A photo or PDF of an old handwritten register: its open jobs join the same list of promises."""
    g = group_of(token)
    kinds = {"image/jpeg": ".jpg", "image/png": ".png", "application/pdf": ".pdf"}
    if file.content_type not in kinds:
        raise Fail(415, "Choose a JPG or PNG photo, or a PDF.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so pages cannot be read yet.")
    held = _date(held_on)
    language(lang)
    cap("meetings", config.MEETINGS_PER_DAY)
    ext = kinds[file.content_type]
    tmp = config.DATA / f"up-{store.token()}{ext}"

    try:
        await save_upload(file, tmp, 15)
        text = await run_in_threadpool(sarvam.read_document, tmp, "register" + ext, file.content_type, lang)
    finally:
        tmp.unlink(missing_ok=True)
    lines = pipeline.lines_from_page(text)
    if not lines:
        raise Fail(422, "No writing was found on this page. Take the photo again in better light.")
    mid = store.insert("meetings", group_id=g["id"], title="From the register", held_on=held, source="page", status="analysing",
                       lines=json.dumps(lines, ensure_ascii=False), created=time.time())
    pipeline.enqueue(mid)
    return {"id": mid}


@router.get("/api/g/{token}/meetings/{mid}")
def get_meeting(token: str, mid: int, lang: str = "en-IN"):
    m = meeting_of(group_of(token), mid)
    old = [r["task"] for r in store.rows("SELECT p.task FROM updates u JOIN promises p ON p.id=u.promise_id WHERE u.meeting_id=?", mid)]
    return view_meeting(m, full=True, tr=words(pipeline.record_texts(m["group_id"], mid) + old, language(lang))) | {"summary": pipeline.summary_of(m, lang)}


@router.post("/api/g/{token}/meetings/{mid}/summary")
def summary(token: str, mid: int, lang: str = "en-IN"):
    """The whole meeting in a few sentences, in the language the organiser is reading. The members' languages are written together with their letters."""
    m = meeting_of(group_of(token), mid)
    if m["status"] != "ready" or m["stale"]:
        raise Fail(409, "This meeting is still being processed.")
    have = pipeline.summary_of(m, language(lang))
    if not have:
        if not sarvam.ready:
            raise Fail(503, "No Sarvam API key is set, so voice notes cannot be made yet.")
        cap("replies", config.VOICE_REPLIES_PER_DAY)
        have = pipeline.summary_in(m, lang)
    return {"text": have}


class Voices(BaseModel):
    voices: dict[str, int | None]


@router.post("/api/g/{token}/meetings/{mid}/voices")
def name_voices(token: str, mid: int, b: Voices):
    g = group_of(token)
    m = meeting_of(g, mid)
    if m["status"] not in ("naming", "review", "ready", "error") or m["source"] != "audio":
        raise Fail(409, "This meeting is still being processed.")
    if changes.sent(mid):  # doing it all again would swap the record members have for another one
        raise Fail(409, "The letters are already written. To correct who said something, tap that line in the transcript.")
    known, ours = json.loads(m["voices"]), {r["id"] for r in store.rows("SELECT id FROM members WHERE group_id=?", g["id"])}
    if not known:
        raise Fail(409, "This recording has not been transcribed yet.")
    new = {v: (b.voices.get(v) if b.voices.get(v) in ours else None) for v in known}
    store.update("meetings", mid, voices=json.dumps(new), status="analysing", error=None)
    pipeline.enqueue(mid)
    return {"ok": True}


@router.post("/api/g/{token}/meetings/{mid}/publish")
def publish(token: str, mid: int):
    m = meeting_of(group_of(token), mid)
    if m["status"] not in ("review", "ready"):
        raise Fail(409, "This meeting is still being processed.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so voice notes cannot be made yet.")
    store.update("meetings", mid, status="publishing", error=None)
    pipeline.enqueue(mid)
    return {"ok": True}


@router.post("/api/g/{token}/meetings/{mid}/retry")
def retry(token: str, mid: int):
    m = meeting_of(group_of(token), mid)
    empty = m["status"] == "review" and not store.one("SELECT 1 FROM points WHERE meeting_id=?", mid)
    if (m["status"] == "error" and m["failed_step"]) or empty:
        store.update("meetings", mid, status=m["failed_step"] if m["status"] == "error" else "analysing", error=None)
        pipeline.enqueue(mid)
    return {"ok": True}


def unlink(name: str | None) -> None:
    if name and re.fullmatch(r"[\w-]+\.mp3", name):
        (config.DATA / name).unlink(missing_ok=True)


def forget_meeting(m: dict) -> None:
    was_sent = changes.sent(m["id"])
    texts = pipeline.record_texts(m["group_id"], m["id"])
    texts += [pipeline.mark(t) for l in json.loads(m["lines"]) for t in {l["t"], l["t"][:220]}]  # what was said, put into other languages
    pipeline.drop_briefs(m["id"])
    for u in store.rows("SELECT promise_id FROM updates WHERE meeting_id=?", m["id"]):
        store.update("promises", u["promise_id"], status="pending")
    if m["audio"] and not store.one("SELECT 1 FROM meetings WHERE audio=? AND id!=?", m["audio"], m["id"]):
        unlink(m["audio"])
    for f in config.DATA.glob(f"clip-{m['id']}-*.mp3"):
        f.unlink(missing_ok=True)
    store.run("DELETE FROM meetings WHERE id=?", m["id"])
    changes.meeting_deleted(m, was_sent)
    planner.forget(m["group_id"])
    for t in texts:  # cached translations hold what was decided, so they go too, unless another meeting uses the same words
        store.run("DELETE FROM translations WHERE source=?1 AND NOT EXISTS(SELECT 1 FROM meetings WHERE title=?1) "
                  "AND NOT EXISTS(SELECT 1 FROM points WHERE title=?1 OR detail=?1) AND NOT EXISTS(SELECT 1 FROM promises WHERE task=?1 OR due=?1)", t)


@router.delete("/api/g/{token}/meetings/{mid}")
def delete_meeting(token: str, mid: int):
    forget_meeting(meeting_of(group_of(token), mid))
    return {"ok": True}


class LineEdit(BaseModel):
    member_id: int


@router.patch("/api/g/{token}/meetings/{mid}/lines/{n}")
def edit_line(token: str, mid: int, n: int, b: LineEdit):
    """Two people with similar voices can be mixed up. This puts one line under the right name."""
    g = group_of(token)
    m = meeting_of(g, mid)
    lines = json.loads(m["lines"])
    if m["source"] != "audio" or not 1 <= n <= len(lines) or m["status"] not in ("review", "ready"):
        missing("This item was deleted.")
    who = store.one("SELECT name FROM members WHERE id=? AND group_id=?", b.member_id, g["id"]) or missing("This person was removed.")
    if pipeline.speaker(m)(lines[n - 1]) != who["name"] and changes.sent(mid):
        lines[n - 1]["renamed"] = time.time()
    lines[n - 1]["w"] = b.member_id
    store.update("meetings", mid, lines=json.dumps(lines, ensure_ascii=False))
    return {"ok": True}


class Missed(BaseModel):
    lang: str = "en-IN"
    line: int
    text: str = Field(min_length=1, max_length=240)
    status: str | None = None  # a stamp makes it a matter; without one it is a job
    member_id: int | None = None
    due_date: str = ""


@router.post("/api/g/{token}/meetings/{mid}/missed")
def add_missed(token: str, mid: int, b: Missed):
    """The organiser adds something Faisla did not find, tied to the line where it was said, so it has proof like the rest."""
    g = group_of(token)
    m = meeting_of(g, mid)
    n = len(json.loads(m["lines"]))
    if m["status"] not in ("review", "ready") or not 1 <= b.line <= n:
        missing("This item was deleted.")
    text = pipeline.in_english(b.text, language(b.lang))
    spot = {"meeting_id": mid, "first": max(1, b.line - 1) if m["source"] == "audio" else b.line, "last": b.line}
    if b.status in ("agreed", "disputed", "open"):
        changes.added(g["id"], "point", store.insert("points", title=text, status=b.status, sure=1, **spot))
    else:
        if b.member_id:
            store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", b.member_id, g["id"]) or missing("This person was removed.")
        changes.added(g["id"], "promise", store.insert("promises", group_id=g["id"], member_id=b.member_id, task=text, due_date=_date(b.due_date) if b.due_date else "", accepted=1, **spot))
    store.update("meetings", mid, stale=1)
    return {"ok": True}


class PointEdit(BaseModel):
    lang: str = "en-IN"
    title: str | None = Field(None, min_length=1, max_length=240)
    status: str | None = None


@router.patch("/api/g/{token}/points/{pid}")
def edit_point(token: str, pid: int, b: PointEdit):
    g = group_of(token)
    p = item_of("point", g["id"], pid)
    new = {}
    title = pipeline.in_english(b.title, language(b.lang)) if b.title else ""
    if title and title != p["title"]:
        new |= {"title": title, "detail": ""}
    if b.status in ("agreed", "disputed", "open") and b.status != p["status"]:
        new["status"] = b.status
        if b.status == "disputed" and p["source"] == "audio" and p["first"]:
            heard = pipeline.with_objection(p | new, json.loads(p["lines"]), pipeline.speaker(meeting_of(g, p["meeting_id"])))
            new |= dict(zip(("first", "last"), heard))
    still = "status" not in new and p["check_note"].startswith(pipeline.LOST)  # better words do not make anybody understand it
    store.update("points", pid, check_note=p["check_note"] if still else "", sure=1, **new)
    if new:
        changes.edited(g["id"], "point", p)
        store.update("meetings", p["meeting_id"], stale=1)
    return {"ok": True}


class PromiseEdit(BaseModel):
    lang: str = "en-IN"
    task: str | None = Field(None, min_length=1, max_length=240)
    due_date: str | None = None
    status: str | None = None
    member_id: int | None = None


@router.patch("/api/g/{token}/promises/{pid}")
def edit_promise(token: str, pid: int, b: PromiseEdit):
    g = group_of(token)
    p = item_of("promise", g["id"], pid)
    new = {}
    if b.task:
        new["task"] = pipeline.in_english(b.task, language(b.lang)) or p["task"]
    if b.due_date is not None and b.due_date != p["due_date"]:
        new |= {"due": "", "due_date": _date(b.due_date) if b.due_date else ""}
    if b.status in ("pending", "done"):
        new["status"] = b.status
    if "member_id" in b.model_fields_set:
        if b.member_id and not store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", b.member_id, g["id"]):
            missing("This person was removed.")
        new |= {"member_id": b.member_id, "accepted": 1}
    if new:
        store.update("promises", pid, **new)
        changes.edited(g["id"], "promise", p)
        if set(new) != {"status"}:
            store.update("meetings", p["meeting_id"], stale=1)
    return {"ok": True}


@router.delete("/api/g/{token}/{kind}/{iid}")
def delete_item(token: str, kind: str, iid: int):
    if kind not in ("points", "promises"):
        missing("Not found.")
    g = group_of(token)
    p = item_of(kind[:-1], g["id"], iid)
    changes.removed(g["id"], kind[:-1], p)
    store.run(f"DELETE FROM {kind} WHERE id=?", iid)
    store.update("meetings", p["meeting_id"], stale=1)
    return {"ok": True}
