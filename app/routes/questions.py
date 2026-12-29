"""Asking about past meetings. The answer is the record itself, never a sentence written by a model."""
from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from .. import config, pipeline, store
from ..pipeline import sarvam
from .base import cap, dictated, Fail, group_of, language, member_of
from .views import quote, words

router = APIRouter()


async def _question(group_id: int, text: str, file: UploadFile | None, lang: str, shared: bool) -> dict:
    asked = " ".join(text.split())
    if not sarvam.ready:
        raise Fail(503, "Asking is not switched on yet, because there is no Sarvam API key.")
    if file is None and not asked:
        raise Fail(422, "Say or type a question.")
    cap("replies", config.VOICE_REPLIES_PER_DAY)
    if file is not None:
        asked, _ = await dictated(file, lang, [], "Someone is asking what was decided at an earlier meeting of their community group.")
    found = await run_in_threadpool(pipeline.ask_record, group_id, asked, shared)
    return {"asked": asked, "found": await run_in_threadpool(_entries, found, lang)}


def _entries(found: list[tuple[str, int]], lang: str) -> list[dict]:
    out = []
    for kind, iid in found:
        p = store.one("SELECT p.*,m.id AS meeting,m.title AS meeting_title,m.held_on,m.audio,m.source,m.voices,m.group_id AS gid,m.lines FROM "
                      f"{kind}s p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=?", iid)
        x = {"kind": kind, "id": iid, "title": p["title"] if kind == "point" else p["task"], "detail": p.get("detail", ""), "status": p["status"], "held_on": p["held_on"],
             "meeting": p["meeting"], "meeting_title": p["meeting_title"], "has_audio": bool(p["audio"]), "quote": quote(p, pipeline.speaker({"source": p["source"], "voices": p["voices"], "group_id": p["gid"]}))}
        if kind == "promise":
            who = store.one("SELECT name FROM members WHERE id=?", p["member_id"]) if p["member_id"] else None
            x |= {"who": who and who["name"], "due": "" if p["due_date"] else p["due"], "due_date": p["due_date"]}
        out.append(x)
    tr = words([s for x in out for s in (x["title"], x["detail"], x["meeting_title"], x.get("due", "")) if s], lang)
    return [x | {k: tr.get(x[k], x[k]) for k in ("title", "detail", "meeting_title", "due") if x.get(k)} for x in out]


@router.post("/api/g/{token}/ask")
async def ask_as_organiser(token: str, text: str = Form("", max_length=300), lang: str = Form("en-IN"), file: UploadFile | None = File(None)):
    return await _question(group_of(token)["id"], text, file, language(lang), False)


@router.post("/api/m/{token}/ask")
async def ask_as_member(token: str, text: str = Form("", max_length=300), file: UploadFile | None = File(None)):
    b = member_of(token)
    return await _question(b["group_id"], text, file, b["lang"], True)
