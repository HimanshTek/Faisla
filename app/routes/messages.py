"""A message to everyone, in each person's own language."""
import time

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from .. import audio, config, pipeline, store
from ..pipeline import sarvam
from .base import cap, Fail, group_of, language, member_of, missing, save_upload, something_said
from .meetings import unlink

router = APIRouter()


@router.post("/api/g/{token}/messages")
async def new_message(token: str, file: UploadFile = File(...), member_id: int = Form(...), lang: str = Form(...), own: bool = Form(False)):
    g = group_of(token)
    if not own:
        raise Fail(422, "Tick the box to say this is your own voice.")
    b = store.one("SELECT * FROM members WHERE id=? AND group_id=?", member_id, g["id"]) or missing("This person was removed.")
    if not sarvam.ready:
        raise Fail(503, "Speaking is not switched on yet. Type or use the buttons instead.")
    cap("messages", config.MESSAGES_PER_DAY)
    raw, name = config.DATA / f"up-{store.token()}", f"say-{store.token()}.mp3"
    try:
        await save_upload(file, raw, 10)
        await run_in_threadpool(audio.normalise, raw, config.DATA / name, 29)
        await something_said(config.DATA / name)
        said, _ = await run_in_threadpool(sarvam.dictate, config.DATA / name, language(lang), [], "Someone is telling the members of their community group some news.")
        if not said:
            raise Fail(422, "Nothing was heard. Hold the phone closer and try again.")
    except BaseException:
        unlink(name)
        raise
    finally:
        raw.unlink(missing_ok=True)
    mid = store.insert("messages", group_id=g["id"], member_id=b["id"], lang=lang, audio=name, text=said, status="working", created=time.time())
    pipeline.send_message(mid)
    return {"id": mid, "heard": said}


def forget_message(n: dict) -> None:
    for r in store.rows("SELECT audio FROM spoken WHERE message_id=?", n["id"]):
        unlink(r["audio"])
    unlink(n["audio"])
    store.run("DELETE FROM messages WHERE id=?", n["id"])


@router.delete("/api/g/{token}/messages/{mid}")
def delete_message(token: str, mid: int):
    forget_message(store.one("SELECT * FROM messages WHERE id=? AND group_id=?", mid, group_of(token)["id"]) or missing("This message was deleted."))
    return {"ok": True}


@router.get("/api/g/{token}/messages/{mid}/{lang}.mp3")
def message_audio(token: str, mid: int, lang: str):
    return _message_file(group_of(token)["id"], mid, lang)


@router.get("/api/m/{token}/messages/{mid}/{lang}.mp3")
def message_for_member(token: str, mid: int, lang: str):
    return _message_file(member_of(token)["group_id"], mid, lang)


def _message_file(group_id: int, mid: int, lang: str) -> FileResponse:
    n = store.one("SELECT * FROM messages WHERE id=? AND group_id=?", mid, group_id) or missing("This message was deleted.")
    r = n if lang == n["lang"] else store.one("SELECT audio FROM spoken WHERE message_id=? AND lang=?", mid, lang)
    if not r or not r["audio"]:
        missing("There is no recording for this.")
    return FileResponse(config.DATA / r["audio"], media_type="audio/mpeg")


def messages_of(group_id: int) -> list[dict]:
    return store.rows("SELECT n.id,n.lang,n.text,n.status,n.created,b.name FROM messages n JOIN members b ON b.id=n.member_id WHERE n.group_id=? ORDER BY n.id DESC LIMIT 5", group_id)
