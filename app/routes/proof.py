"""The sound and the words behind every decision, job and answer, also in the reader's language."""
import json
import re
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, Response

from .. import audio, config, pipeline, store
from ..pipeline import sarvam
from ..sarvam import SarvamError
from .base import cap, Fail, group_of, item_of, language, meeting_of, member_of, missing
from .views import quote, view_meeting

router = APIRouter()


def clip(group_id: int, kind: str, iid: int) -> FileResponse:
    p = item_of(kind, group_id, iid)
    if not p["audio"] or not p["first"]:
        missing("There is no recording for this.")
    lines = json.loads(p["lines"])
    out = config.DATA / f"clip-{p['meeting_id']}-{p['first']}-{p['last']}.mp3"
    if not out.exists():
        audio.clip(_source(p["audio"]), lines[p["first"] - 1]["s"], pipeline.ends(lines, p["first"], p["last"]), out)
    return FileResponse(out, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})


def _source(name: str) -> Path:
    return config.ROOT / name / "meeting.mp3" if name.startswith("sample") else config.DATA / name


@router.get("/api/g/{token}/clip/{kind}/{iid}.mp3")
def clip_for_group(token: str, kind: str, iid: int):
    return clip(group_of(token)["id"], kind, iid)


@router.get("/api/g/{token}/recording/{mid}.mp3")
def whole_recording(token: str, mid: int):
    """The meeting from start to end. Only the organiser can hear it: members get the moments behind each decision."""
    m = meeting_of(group_of(token), mid)
    return FileResponse(_source(m["audio"]), media_type="audio/mpeg") if m["audio"] else missing("There is no recording for this.")


@router.get("/api/g/{token}/voice/{mid}/{voice}.mp3")
def voice_sample(token: str, mid: int, voice: str):
    """A few seconds of one voice, so the organiser can tell who it is."""
    m = meeting_of(group_of(token), mid)
    mine = [(l["e"] - l["s"], i) for i, l in enumerate(json.loads(m["lines"]), 1) if l["v"] == voice]
    if not mine or not m["audio"]:
        missing("There is no recording of this voice.")
    i = max((x for x in mine if x[0] <= 12), default=max(mine))[1]
    l = json.loads(m["lines"])[i - 1]
    out = config.DATA / f"clip-{mid}-v{i}.mp3"
    if not out.exists():
        audio.clip(_source(m["audio"]), l["s"], min(l["e"], l["s"] + 12), out)
    return FileResponse(out, media_type="audio/mpeg")


def _quote_in(group_id: int, kind: str, iid: int, lang: str) -> dict:
    """The words stay as they were spoken. This adds what they mean for someone who does not know that language."""
    item, _ = item_of(kind, group_id, iid), cap("replies", config.VOICE_REPLIES_PER_DAY)
    said = [l["text"] for l in quote(item, lambda l: "")]
    got = pipeline.means(said, language(lang))
    return {"lines": got, "unclear": any(not x and pipeline.foreign(t, lang) for t, x in zip(said, got))}


def _quotes_in(m: dict, lang: str) -> dict:
    """What every quoted line of a meeting means, wherever the reader could not read it: nobody should have to judge words in a script they do not know.
    While the voices are still being named, that is the line each voice is known by."""
    lines, lang = json.loads(m["lines"]), language(lang)
    if m["status"] == "naming":
        said = [v["says"] for v in view_meeting(m, full=True)["voices"]]
    else:
        spans = [r for k in ("points", "promises", "updates") for r in store.rows(f"SELECT first,last FROM {k} WHERE meeting_id=?", m["id"]) if r["first"]]
        spans += [{"first": n, "last": n} for p in store.rows("SELECT status,check_note FROM points WHERE meeting_id=?", m["id"]) for n in pipeline.lost_lines(p)]
        said = [l["t"] for r in spans for l in lines[r["first"] - 1:r["last"]]]
    said = [t for t in dict.fromkeys(said) if t and pipeline.foreign(t, lang)]
    got = pipeline.known(said, lang)
    if sarvam.ready and any(pipeline.mark(t) not in got for t in said):
        cap("replies", config.VOICE_REPLIES_PER_DAY)
        try:
            got = {pipeline.mark(t): x for t, x in zip(said, pipeline.means(said, lang))}
        except SarvamError:
            pass  # what is known already is still shown
    return {"means": {t: x for t in said if (x := got.get(pipeline.mark(t), "").strip()) and x != t.strip()}}


@router.post("/api/g/{token}/meetings/{mid}/quotes")
def quotes_for_group(token: str, mid: int, lang: str = "en-IN"):
    return _quotes_in(meeting_of(group_of(token), mid), lang)


@router.post("/api/m/{token}/meetings/{mid}/quotes")
def quotes_for_member(token: str, mid: int):
    b = member_of(token)
    m = store.one(f"SELECT m.* FROM meetings m WHERE m.id=? AND m.group_id=? AND {store.SHARED}", mid, b["group_id"]) or missing("This meeting is not shared yet.")
    return _quotes_in(m, b["lang"])


@router.post("/api/g/{token}/meaning/{kind}/{iid}")
def meaning_for_group(token: str, kind: str, iid: int, lang: str = "en-IN"):
    return _quote_in(group_of(token)["id"], kind, iid, lang)


@router.post("/api/m/{token}/meaning/{kind}/{iid}")
def meaning_for_member(token: str, kind: str, iid: int):
    b = member_of(token)
    if not item_of(kind, b["group_id"], iid)["shared"]:
        missing("This meeting is not shared yet.")
    return _quote_in(b["group_id"], kind, iid, b["lang"])


@router.post("/api/g/{token}/meetings/{mid}/meaning")
def meaning_of_all(token: str, mid: int, lang: str = "en-IN", first: int = 0):
    """What everyone said, in the organiser's language, forty lines at a time."""
    lines = [l["t"] for l in json.loads(meeting_of(group_of(token), mid)["lines"])]
    part = lines[max(0, first):max(0, first) + 40]
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so nothing can be translated yet.")
    cap("replies", config.VOICE_REPLIES_PER_DAY)
    said = [t for t in part if t]
    got = dict(zip(said, pipeline.means(said, language(lang)) if said else []))
    return {"lines": [got.get(t, "") for t in part], "next": max(0, first) + 40 if len(lines) > max(0, first) + 40 else None}


def _sound(request: Request, data: bytes) -> Response:
    """A short sound kept in the database. Phones ask for it in pieces, and some will not play it otherwise."""
    head = {"Accept-Ranges": "bytes", "Cache-Control": "private, no-store"}
    part = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("range", ""))
    if not part or not any(part.groups()):
        return Response(data, media_type="audio/mpeg", headers=head)
    a, z = part.groups()
    start, end = (int(a), min(int(z or len(data)), len(data) - 1)) if a else (max(0, len(data) - int(z)), len(data) - 1)
    if start > end:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{len(data)}"})
    return Response(data[start:end + 1], 206, media_type="audio/mpeg", headers=head | {"Content-Range": f"bytes {start}-{end}/{len(data)}"})


@router.get("/api/m/{token}/sign/{rid}.mp3")
def my_signature(token: str, rid: int, request: Request):
    r = store.one("SELECT voice FROM replies WHERE id=? AND member_id=?", rid, member_of(token)["id"])
    return _sound(request, (r or {}).get("voice") or missing("There is no recording for this."))


@router.get("/api/g/{token}/sign/{rid}.mp3")
def signature(token: str, rid: int, request: Request):
    r = store.one("SELECT r.voice FROM replies r JOIN members b ON b.id=r.member_id WHERE r.id=? AND r.settled=1 AND r.point_id IS NOT NULL AND b.group_id=?", rid, group_of(token)["id"])
    return _sound(request, (r or {}).get("voice") or missing("There is no recording for this."))


@router.get("/api/m/{token}/ask/{pid}.mp3")
def ask_aloud(token: str, pid: int, request: Request):
    """The decision read out as a question in this person's language, so that nobody has to answer something they could not read."""
    b = member_of(token)
    p = item_of("point", b["group_id"], pid)
    if not p["shared"]:
        missing("This meeting is not shared yet.")
    if not sarvam.ready or not config.LANGS[b["lang"]][2]:
        missing("There is no recording for this.")
    text = pipeline.question(p, b["lang"])
    r = store.one("SELECT voice FROM asked WHERE point_id=? AND lang=? AND source=?", pid, b["lang"], text)
    if not r:
        cap("replies", config.VOICE_REPLIES_PER_DAY)
        r = {"voice": sarvam.speak(text, b["lang"])}
        store.run("INSERT OR REPLACE INTO asked VALUES(?,?,?,?)", pid, b["lang"], text, r["voice"])
    return _sound(request, r["voice"])
