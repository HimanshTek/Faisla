"""What every route needs: who a link belongs to, what may be used up in a day, and an error that a person can read."""
import json
from pathlib import Path

from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool

from .. import audio, config, store
from ..pipeline import sarvam


class Fail(Exception):
    """An answer for a person. `say` goes to the page as a template, so it can be shown in the reader's language."""
    def __init__(self, code: int, say: str, **vars):
        self.code, self.say, self.vars = code, say, vars


def _gone():
    if config.FORGETS:
        missing("This link does not work any more. This free site deletes groups when it restarts. Ask whoever sent it for a new one.")
    missing("This link does not work any more.")


def group_of(token: str) -> dict:
    return store.one("SELECT * FROM groups WHERE token=?", token) or _gone()


def member_of(token: str) -> dict:
    return store.one("SELECT b.*,g.name AS group_name FROM members b JOIN groups g ON g.id=b.group_id WHERE b.token=?",
                     token) or _gone()


def meeting_of(g: dict, mid: int) -> dict:
    return store.one("SELECT * FROM meetings WHERE id=? AND group_id=?", mid, g["id"]) or missing("This meeting was deleted.")


def item_of(kind: str, group_id: int, iid: int) -> dict:
    sql = {"point": "SELECT p.*,m.audio,m.source,m.lines,{S} AS shared FROM points p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=? AND m.group_id=?",
           "promise": "SELECT p.*,m.audio,m.source,m.lines,{S} AS shared FROM promises p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=? AND m.group_id=?",
           "update": "SELECT p.*,m.audio,m.source,m.lines,{S} AS shared FROM updates p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=? AND m.group_id=?"}
    if kind not in sql:
        missing("Not found.")
    return store.one(sql[kind].replace("{S}", store.SHARED), iid, group_id) or missing("This item was deleted.")


def missing(msg: str):
    raise Fail(404, msg)


def cap(kind: str, limit: int) -> None:
    if not store.spend(kind, limit):
        raise Fail(429, "Today's shared limit has been reached. Try again tomorrow.")


async def save_upload(f: UploadFile, dst: Path, mb: int) -> None:
    size = 0
    with open(dst, "wb") as out:
        while chunk := await f.read(1 << 20):
            size += len(chunk)
            if size > mb << 20:
                out.close()
                dst.unlink(missing_ok=True)
                raise Fail(413, "This file is over {mb} MB. Use a smaller one.", mb=mb)
            out.write(chunk)


def language(code: str) -> str:
    if code not in config.LANGS:
        raise Fail(422, "Choose a language from the list.")
    return code


async def something_said(sound: Path):
    if await run_in_threadpool(audio.silent, sound):
        raise Fail(422, "Nothing was heard. Hold the phone closer and try again.")


async def dictated(file: UploadFile, lang: str, names: list[str], situation: str, output: str = "", keep: dict | None = None) -> tuple[str, dict]:
    """A short recording to text. The recording itself is not kept, unless the caller passes `keep` because the person is signing a decision with it."""
    if not sarvam.ready:
        raise Fail(503, "Speaking is not switched on yet. Type or use the buttons instead.")
    raw, mp3 = config.DATA / f"up-{store.token()}", config.DATA / f"up-{store.token()}.mp3"
    try:
        await save_upload(file, raw, 10)
        await run_in_threadpool(audio.normalise, raw, mp3, 29)
        await something_said(mp3)
        said, got = await run_in_threadpool(sarvam.dictate, mp3, lang, names, situation, output)
        if keep is not None and said:
            keep |= {"voice": mp3.read_bytes(), "shape": json.dumps(await run_in_threadpool(audio.shape, mp3))}
    finally:
        raw.unlink(missing_ok=True)
        mp3.unlink(missing_ok=True)
    if not said:
        raise Fail(422, "Nothing was heard. Hold the phone closer and try again.")
    return said, got
