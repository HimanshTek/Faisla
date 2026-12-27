"""HTTP API. Two kinds of private link: /g/<token> for the organiser, /m/<token> for one member. A login is optional and only keeps those links."""
import base64
import json
import mimetypes
import re
import time
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import Cookie, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import audio, changes, config, example, login, pipeline, planner, store
from .pipeline import sarvam
from .sarvam import SarvamError

STATIC = config.ROOT / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.init()
    example.clean_old()
    if sarvam.ready:
        pipeline.resume_unfinished()
    yield


app = FastAPI(title="Faisla", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


class Fail(Exception):
    """An answer for a person. `say` goes to the page as a template, so it can be shown in the reader's language."""
    def __init__(self, code: int, say: str, **vars):
        self.code, self.say, self.vars = code, say, vars


@app.exception_handler(Fail)
async def _fail(_: Request, e: Fail):
    return JSONResponse({"detail": e.say.format(**e.vars), "say": e.say, "vars": e.vars}, e.code)


@app.exception_handler(SarvamError)
@app.exception_handler(audio.AudioError)
async def _known(_: Request, e: Exception):
    return JSONResponse({"detail": str(e), "say": str(e)}, 502 if isinstance(e, SarvamError) else 400)


_TALK = "wss://*.sarvam.ai" if "sarvam.ai" in config.VOICE_AGENT_URL else config.VOICE_AGENT_URL.replace("http", "ws", 1).split("/api")[0]
CSP = (f"default-src 'self'; connect-src 'self'{' ' + _TALK if sarvam.can_talk else ''}; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
       "img-src 'self' data:; media-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


@app.middleware("http")
async def _headers(request: Request, call_next):
    r = await call_next(request)
    r.headers["Referrer-Policy"] = "no-referrer"  # private links must not leak to other sites
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Content-Security-Policy"] = CSP
    r.headers["X-Robots-Tag"] = "all" if request.url.path in ("/", "/story") else "noindex"
    if request.url.path.startswith("/static"):
        r.headers["Cache-Control"] = "no-cache"  # check for a newer copy after each deploy
    if request.url.path.startswith("/api"):
        r.headers.setdefault("Cache-Control", "no-store")
    return r


# ---------------------------------------------------------------- helpers
def _gone():
    if config.FORGETS:
        _missing("This link does not work any more. This free site deletes groups when it restarts. Ask whoever sent it for a new one.")
    _missing("This link does not work any more.")


def group_of(token: str) -> dict:
    return store.one("SELECT * FROM groups WHERE token=?", token) or _gone()


def member_of(token: str) -> dict:
    return store.one("SELECT b.*,g.name AS group_name FROM members b JOIN groups g ON g.id=b.group_id WHERE b.token=?",
                     token) or _gone()


def meeting_of(g: dict, mid: int) -> dict:
    return store.one("SELECT * FROM meetings WHERE id=? AND group_id=?", mid, g["id"]) or _missing("This meeting was deleted.")


def item_of(kind: str, group_id: int, iid: int) -> dict:
    sql = {"point": "SELECT p.*,m.audio,m.source,m.lines,{S} AS shared FROM points p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=? AND m.group_id=?",
           "promise": "SELECT p.*,m.audio,m.source,m.lines,{S} AS shared FROM promises p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=? AND m.group_id=?",
           "update": "SELECT p.*,m.audio,m.source,m.lines,{S} AS shared FROM updates p JOIN meetings m ON m.id=p.meeting_id WHERE p.id=? AND m.group_id=?"}
    if kind not in sql:
        _missing("Not found.")
    return store.one(sql[kind].replace("{S}", store.SHARED), iid, group_id) or _missing("This item was deleted.")


def _missing(msg: str):
    raise Fail(404, msg)


def _cap(kind: str, limit: int) -> None:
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


def signs(p: dict, before: list[dict], t) -> list[dict]:
    """Each person's latest answer to a decision. An answer given before the organiser changed it is marked `old`: it was an answer to other words.
    When the same words only got the Agreed stamp, "Yes, it should" still says yes to them, and nobody is asked twice."""
    changed = max((b["on"] for b in before if not (p["status"] == "agreed" and b["title"] == p["title"])), default=0)
    return [{"id": r["id"], "member_id": r["member_id"], "name": r["name"], "intent": r["intent"], "said": t(r["english"]), "words": r["text"],
             "shape": json.loads(r["shape"] or "[]"), "voice": bool(r["voice"]), "old": r["created"] < changed, "here": bool(r["here"]),
             "back": t(r["back_english"]), "back_words": r["back"], "grasp": None if r["grasp"] is None else r["grasp"] >= 0.6} for r in store.rows(
        "SELECT r.id,r.member_id,r.intent,r.english,r.text,r.shape,r.voice IS NOT NULL AS voice,r.created,r.here,r.back,r.back_english,r.grasp,b.name FROM replies r JOIN members b ON b.id=r.member_id "
        "WHERE r.id IN (SELECT max(id) FROM replies WHERE point_id=? AND settled=1 GROUP BY member_id) ORDER BY b.id", p["id"])]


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
        given = signs(p, changes.of_item("point", p)["before"], t)
        lost = [quote({"lines": m["lines"], "first": n, "last": n}, who)[0] for n in pipeline.lost_lines(p) if n <= len(lines)]
        fresh = [x for x in given if not x["old"]]
        count = Counter(x["intent"] for x in fresh)
        out["points"].append({"id": p["id"], "title": t(p["title"]), "detail": t(p["detail"]), "status": p["status"],
                              "at": at(p), "quote": quote(p | ctx, who),
                              "tally": {"yes": count["accept"], "no": count["disagree"], "ask": count["question"], "left": len(people) - len(fresh)}}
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


# ---------------------------------------------------------------- basics
@app.get("/api/config")
def get_config():
    return {"live": sarvam.ready, "max_minutes": config.MAX_MINUTES, "forgets": config.FORGETS,
            "langs": [{"code": c, "name": n, "own": o, "speaks": bool(v)} for c, (n, o, v) in config.LANGS.items()]}


@app.api_route("/api/health", methods=["GET", "HEAD"])
def health():
    return {"ok": True}


# ---------------------------------------------------------------- an optional login, which keeps a person's links for them
Key = Annotated[str | None, Cookie(alias=login.COOKIE)]


class Login(BaseModel):
    name: str = Field(max_length=40)
    password: str = Field(max_length=200)


class Keep(BaseModel):
    token: str = Field(max_length=60)
    as_member: bool = False


def _me(key: str | None) -> dict:
    return login.who(key) or _fail_login()


def _fail_login():
    raise Fail(401, "Log in first.")


def _welcome(request: Request, lid: int) -> JSONResponse:
    r = JSONResponse({"ok": True})
    safe = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    r.set_cookie(login.COOKIE, login.begin(lid), max_age=login.DAYS * 86400, httponly=True, samesite="lax", secure=safe, path="/api")
    return r


@app.post("/api/login/new")
def new_login(b: Login, request: Request, key: Key = None):
    if len(login.key_of(b.name)) < 3:
        raise Fail(422, "Choose a name of at least 3 letters.")
    if len(b.password) < login.SHORTEST or login.key_of(b.password) == login.key_of(b.name):
        raise Fail(422, "Choose a password of at least {n} letters or numbers, and not the name itself.", n=login.SHORTEST)
    _cap("logins", 500)
    lid = login.make(b.name, b.password)
    if not lid:
        raise Fail(409, "Someone already uses this name. Choose another, or log in if it is yours.")
    login.end(key)
    return _welcome(request, lid)


@app.post("/api/login")
def log_in(b: Login, request: Request, key: Key = None):
    who = ("name " + login.key_of(b.name), "from " + (request.client.host if request.client else "?"))
    if login.tired(*who):
        raise Fail(429, "Too many wrong tries. Wait 15 minutes, or open your page from its link.")
    lid = login.check(b.name, b.password, *who)
    if not lid:
        raise Fail(401, "The name or the password is not right.")
    login.end(key)
    return _welcome(request, lid)


@app.post("/api/logout")
def log_out(key: Key = None):
    login.end(key)
    r = JSONResponse({"ok": True})
    r.delete_cookie(login.COOKIE, path="/api")
    return r


@app.get("/api/me")
def me(key: Key = None):
    who = login.who(key)
    return {"name": who["name"], **login.pages(who["id"])} if who else {"name": None}


@app.delete("/api/me")
def delete_login(key: Key = None):
    """The login and its list go. The registers and the letters themselves stay where they are."""
    store.run("DELETE FROM logins WHERE id=?", _me(key)["id"])
    return log_out(None)


def _which(b: Keep) -> dict:
    return {"member_id": member_of(b.token)["id"]} if b.as_member else {"group_id": group_of(b.token)["id"]}


@app.post("/api/me/keep")
def keep_page(b: Keep, key: Key = None):
    """Whoever holds a private link can already open the page, so keeping it gives them nothing new."""
    login.keep(_me(key)["id"], **_which(b))
    return {"ok": True}


@app.post("/api/me/drop")
def drop_page(b: Keep, key: Key = None):
    login.drop(_me(key)["id"], **_which(b))
    return {"ok": True}


# ---------------------------------------------------------------- organiser
class NewMember(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    lang: str
    about: str = Field("", max_length=160)


class NewGroup(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    lang: str = "hi-IN"
    members: list[NewMember] = Field(default=[], max_length=60)


def _lang(code: str) -> str:
    if code not in config.LANGS:
        raise Fail(422, "Choose a language from the list.")
    return code


def _add_member(group_id: int, x: NewMember, skip: int = 0) -> None:
    name = " ".join(x.name.split())
    if not name:
        raise Fail(422, "Type a name.")
    if store.one("SELECT 1 FROM members WHERE group_id=? AND lower(name)=lower(?) AND id!=?", group_id, name, skip):
        raise Fail(409, "There is already a {name}. Add a surname or flat number to tell them apart.", name=name)
    if skip:
        store.update("members", skip, name=name, lang=_lang(x.lang), about=x.about.strip())
    else:
        store.insert("members", group_id=group_id, token=store.token(), name=name, lang=_lang(x.lang), about=x.about.strip())


@app.post("/api/groups")
def new_group(b: NewGroup, key: Key = None):
    _cap("groups", 500)
    if len({" ".join(x.name.lower().split()) for x in b.members}) < len(b.members):
        raise Fail(409, "Two people have the same name. Add a surname or flat number to tell them apart.")
    for x in b.members:
        _lang(x.lang)
    t = store.token()
    gid = store.insert("groups", token=t, name=b.name.strip(), lang=_lang(b.lang), created=time.time())
    for x in b.members:
        _add_member(gid, x)
    if me := login.who(key):
        login.keep(me["id"], group_id=gid)
    return {"token": t}


@app.post("/api/example")
def new_example(which: str = "society"):
    if which not in example.SHOWS:
        _missing("Not found.")
    _cap("examples", 1000)
    t = example.create(which)
    gid = group_of(t)["id"]
    return {"token": t, "people": _cast(gid), "meeting": store.one("SELECT max(id) AS id FROM meetings WHERE group_id=?", gid)["id"]}


def _cast(gid: int) -> list[dict]:
    """The people of an example society. Its pages are open to whoever holds one of them, so a visitor can see it through each person's eyes."""
    return store.rows("SELECT b.token,b.name,b.lang,b.about FROM members b JOIN groups g ON g.id=b.group_id WHERE g.id=? AND g.example>0 ORDER BY b.id", gid)


class Person(BaseModel):
    name: str = ""
    lang: str = "hi-IN"
    about: str = ""


ROLL = ('Return JSON: {"people": [{"name": the person\'s name in English letters, "language": the English name of the language they prefer, '
        'or "", "about": anything else said about them, such as flat number, role or needs, in short English, or ""}]}. '
        "One entry for each person mentioned. Never add a person who was not mentioned.")


@app.post("/api/roll")
async def spoken_roll(file: UploadFile = File(...), lang: str = Form("hi-IN")):
    """Say who is in the group instead of typing it. Nothing is stored: the names go back into the form to be checked."""
    _lang(lang)
    _cap("replies", config.VOICE_REPLIES_PER_DAY)
    said, got = await _dictated(file, lang, [], "The organiser of a community group in India is listing the people in it.", ROLL)
    codes = {n.lower(): c for c, (n, *_) in config.LANGS.items()}
    people = [{"name": pipeline._text(x, "name")[:60], "lang": codes.get(pipeline._text(x, "language").lower(), lang), "about": pipeline._text(x, "about")[:160]}
              for x in pipeline._list(got, "people")[:30]]
    people = [x for x in people if x["name"]]
    if not people:
        raise Fail(422, "No names were heard. Say each name slowly, then their language.")
    return {"heard": said, "people": people}


async def _something_said(sound: Path):
    if await run_in_threadpool(audio.silent, sound):
        raise Fail(422, "Nothing was heard. Hold the phone closer and try again.")


async def _dictated(file: UploadFile, lang: str, names: list[str], situation: str, output: str = "", keep: dict | None = None) -> tuple[str, dict]:
    """A short recording to text. The recording itself is not kept, unless the caller passes `keep` because the person is signing a decision with it."""
    if not sarvam.ready:
        raise Fail(503, "Speaking is not switched on yet. Type or use the buttons instead.")
    raw, mp3 = config.DATA / f"up-{store.token()}", config.DATA / f"up-{store.token()}.mp3"
    try:
        await save_upload(file, raw, 10)
        await run_in_threadpool(audio.normalise, raw, mp3, 29)
        await _something_said(mp3)
        said, got = await run_in_threadpool(sarvam.dictate, mp3, lang, names, situation, output)
        if keep is not None and said:
            keep |= {"voice": mp3.read_bytes(), "shape": json.dumps(await run_in_threadpool(audio.shape, mp3))}
    finally:
        raw.unlink(missing_ok=True)
        mp3.unlink(missing_ok=True)
    if not said:
        raise Fail(422, "Nothing was heard. Hold the phone closer and try again.")
    return said, got


# ---------------------------------------------------------------- a message to everyone
@app.post("/api/g/{token}/messages")
async def new_message(token: str, file: UploadFile = File(...), member_id: int = Form(...), lang: str = Form(...), own: bool = Form(False)):
    g = group_of(token)
    if not own:
        raise Fail(422, "Tick the box to say this is your own voice.")
    b = store.one("SELECT * FROM members WHERE id=? AND group_id=?", member_id, g["id"]) or _missing("This person was removed.")
    if not sarvam.ready:
        raise Fail(503, "Speaking is not switched on yet. Type or use the buttons instead.")
    _cap("messages", config.MESSAGES_PER_DAY)
    raw, name = config.DATA / f"up-{store.token()}", f"say-{store.token()}.mp3"
    try:
        await save_upload(file, raw, 10)
        await run_in_threadpool(audio.normalise, raw, config.DATA / name, 29)
        await _something_said(config.DATA / name)
        said, _ = await run_in_threadpool(sarvam.dictate, config.DATA / name, _lang(lang), [], "Someone is telling the members of their community group some news.")
        if not said:
            raise Fail(422, "Nothing was heard. Hold the phone closer and try again.")
    except BaseException:
        _unlink(name)
        raise
    finally:
        raw.unlink(missing_ok=True)
    mid = store.insert("messages", group_id=g["id"], member_id=b["id"], lang=lang, audio=name, text=said, status="working", created=time.time())
    pipeline.send_message(mid)
    return {"id": mid, "heard": said}


def _delete_message(n: dict) -> None:
    for r in store.rows("SELECT audio FROM spoken WHERE message_id=?", n["id"]):
        _unlink(r["audio"])
    _unlink(n["audio"])
    store.run("DELETE FROM messages WHERE id=?", n["id"])


@app.delete("/api/g/{token}/messages/{mid}")
def delete_message(token: str, mid: int):
    _delete_message(store.one("SELECT * FROM messages WHERE id=? AND group_id=?", mid, group_of(token)["id"]) or _missing("This message was deleted."))
    return {"ok": True}


@app.get("/api/g/{token}/messages/{mid}/{lang}.mp3")
def message_audio(token: str, mid: int, lang: str):
    return _message_file(group_of(token)["id"], mid, lang)


@app.get("/api/m/{token}/messages/{mid}/{lang}.mp3")
def message_for_member(token: str, mid: int, lang: str):
    return _message_file(member_of(token)["group_id"], mid, lang)


def _message_file(group_id: int, mid: int, lang: str) -> FileResponse:
    n = store.one("SELECT * FROM messages WHERE id=? AND group_id=?", mid, group_id) or _missing("This message was deleted.")
    r = n if lang == n["lang"] else store.one("SELECT audio FROM spoken WHERE message_id=? AND lang=?", mid, lang)
    if not r or not r["audio"]:
        _missing("There is no recording for this.")
    return FileResponse(config.DATA / r["audio"], media_type="audio/mpeg")


def _messages(group_id: int) -> list[dict]:
    return store.rows("SELECT n.id,n.lang,n.text,n.status,n.created,b.name FROM messages n JOIN members b ON b.id=n.member_id WHERE n.group_id=? ORDER BY n.id DESC LIMIT 5", group_id)


# ---------------------------------------------------------------- asking about past meetings
async def _question(group_id: int, text: str, file: UploadFile | None, lang: str, shared: bool) -> dict:
    asked = " ".join(text.split())
    if not sarvam.ready:
        raise Fail(503, "Asking is not switched on yet, because there is no Sarvam API key.")
    if file is None and not asked:
        raise Fail(422, "Say or type a question.")
    _cap("replies", config.VOICE_REPLIES_PER_DAY)
    if file is not None:
        asked, _ = await _dictated(file, lang, [], "Someone is asking what was decided at an earlier meeting of their community group.")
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


@app.post("/api/g/{token}/ask")
async def ask_as_organiser(token: str, text: str = Form("", max_length=300), lang: str = Form("en-IN"), file: UploadFile | None = File(None)):
    return await _question(group_of(token)["id"], text, file, _lang(lang), False)


@app.post("/api/m/{token}/ask")
async def ask_as_member(token: str, text: str = Form("", max_length=300), file: UploadFile | None = File(None)):
    b = member_of(token)
    return await _question(b["group_id"], text, file, b["lang"], True)


@app.get("/api/g/{token}")
def get_group(token: str, lang: str = "en-IN"):
    g = group_of(token)
    tr = words(pipeline.record_texts(g["id"]), _lang(lang))
    t = lambda s: tr.get(s, s)
    members = store.rows("SELECT id,token,name,lang,about FROM members WHERE group_id=? ORDER BY id", g["id"])
    meetings = store.rows("SELECT m.id,m.title,m.held_on,m.status,m.source,m.error,m.seconds,"
                          "(SELECT count(*) FROM points p WHERE p.meeting_id=m.id) AS points,"
                          "(SELECT count(*) FROM points p WHERE p.meeting_id=m.id AND p.status!='agreed') AS unsettled,"
                          "(SELECT group_concat(status) FROM (SELECT status FROM points p WHERE p.meeting_id=m.id ORDER BY p.first,p.id)) AS stamps "
                          "FROM meetings m WHERE m.group_id=? ORDER BY m.held_on DESC,m.id DESC", g["id"])
    promises = store.rows("SELECT p.id,p.task,p.due,p.due_date,p.status,p.member_id,p.meeting_id,p.accepted,b.name AS who,m.held_on,m.title AS meeting,"
                          "m.source,m.audio IS NOT NULL AS has_audio FROM promises p JOIN meetings m ON m.id=p.meeting_id "
                          "LEFT JOIN members b ON b.id=p.member_id WHERE p.group_id=? AND m.status IN ('review','publishing','ready') "
                          "ORDER BY m.held_on,p.id", g["id"])
    for p in promises:
        p |= {"accepted": p["accepted"] >= 0.6, "task": t(p["task"]), "due": "" if p["due_date"] else t(p["due"]), "meeting": t(p["meeting"])}
        r = store.one("SELECT english,intent FROM replies WHERE promise_id=? AND settled=1 ORDER BY id DESC LIMIT 1", p["id"])
        p["last_word"] = r and {"intent": r["intent"], "said": t(r["english"])}
    for m in meetings:
        m["title"] = t(m["title"])
        m["cloth"] = cloth(store.one("SELECT * FROM meetings WHERE id=?", m["id"]), store.rows("SELECT status,first,last FROM points WHERE meeting_id=? ORDER BY first", m["id"]))
    return {"name": g["name"], "lang": g["lang"], "example": g["example"], "members": members, "meetings": meetings,
            "promises": promises, "asking": _asking(g["id"], t), "contested": len(contested(g["id"])), "open": len(planner.open_points(g["id"])), "today": date.today().isoformat(), "messages": _messages(g["id"])}


def _asking(gid: int, t) -> list[dict]:
    """Who has a question about a decision. On the page of the meeting alone, nobody would see it until they went looking."""
    out = []
    for p in store.rows(f"SELECT p.* FROM points p JOIN meetings m ON m.id=p.meeting_id WHERE m.group_id=? AND {store.SHARED} "
                        "AND EXISTS (SELECT 1 FROM replies r WHERE r.point_id=p.id AND r.settled=1 AND r.intent='question') ORDER BY m.held_on DESC,p.id", gid):
        out += [{"name": s["name"], "said": s["said"], "title": t(p["title"]), "meeting_id": p["meeting_id"], "point_id": p["id"]}
                for s in signs(p, changes.of_item("point", p)["before"], t) if s["intent"] == "question" and not s["old"]]
    return out[:6]


@app.delete("/api/g/{token}")
def delete_group(token: str):
    g = group_of(token)
    for m in store.rows("SELECT * FROM meetings WHERE group_id=?", g["id"]):
        _delete_meeting(m)
    for n in store.rows("SELECT * FROM messages WHERE group_id=?", g["id"]):
        _delete_message(n)
    store.run("DELETE FROM groups WHERE id=?", g["id"])
    return {"ok": True}


@app.post("/api/g/{token}/members")
def add_member(token: str, b: NewMember):
    g = group_of(token)
    if store.one("SELECT count(*) n FROM members WHERE group_id=?", g["id"])["n"] >= 200:
        raise Fail(409, "A group can have up to 200 people.")
    _add_member(g["id"], b)
    return {"ok": True}


@app.put("/api/g/{token}/members/{mid}")
def edit_member(token: str, mid: int, b: NewMember):
    g = group_of(token)
    store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", mid, g["id"]) or _missing("This person was removed.")
    _add_member(g["id"], b, skip=mid)
    return {"ok": True}


@app.delete("/api/g/{token}/members/{mid}")
def remove_member(token: str, mid: int):
    g = group_of(token)
    for b in store.rows("SELECT audio FROM briefs WHERE member_id=?", mid):
        if b["audio"] and store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", mid, g["id"]):
            _unlink(b["audio"])
    for n in store.rows("SELECT * FROM messages WHERE member_id=? AND group_id=?", mid, g["id"]):
        _delete_message(n)
    store.run("DELETE FROM members WHERE id=? AND group_id=?", mid, g["id"])
    return {"ok": True}


# ---------------------------------------------------------------- meetings
def _date(s: str) -> str:
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        raise Fail(422, "Choose the date of the meeting.") from None


@app.post("/api/g/{token}/meetings")
async def new_meeting(token: str, file: UploadFile = File(...), title: str = Form(...), held_on: str = Form(...),
                      consent: bool = Form(False), num_speakers: int | None = Form(None), lang: str = Form("en-IN")):
    g = group_of(token)
    if not consent:
        raise Fail(422, "Confirm that everyone knew the meeting was being recorded.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so recordings cannot be processed yet.")
    _lang(lang)
    held, title = _date(held_on), " ".join(title.split())[:120] or "Meeting"
    _cap("meetings", config.MEETINGS_PER_DAY)
    raw, final = config.DATA / f"up-{store.token()}", f"meeting-{store.token()}.mp3"
    try:
        await save_upload(file, raw, config.MAX_UPLOAD_MB)

        secs = await run_in_threadpool(audio.normalise, raw, config.DATA / final, config.MAX_MINUTES * 60 + 30)
        if secs > config.MAX_MINUTES * 60 + 5:
            raise Fail(413, "This recording is longer than {n} minutes. Trim it, then upload again.", n=config.MAX_MINUTES)
        if secs < 3:
            raise Fail(422, "This recording is only a few seconds long. Choose the full meeting.")
        await _something_said(config.DATA / final)
    except BaseException:
        _unlink(final)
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


@app.post("/api/g/{token}/register")
async def read_register(token: str, file: UploadFile = File(...), held_on: str = Form(...), lang: str = Form("hi-IN")):
    """A photo or PDF of an old handwritten register: its open jobs join the same list of promises."""
    g = group_of(token)
    kinds = {"image/jpeg": ".jpg", "image/png": ".png", "application/pdf": ".pdf"}
    if file.content_type not in kinds:
        raise Fail(415, "Choose a JPG or PNG photo, or a PDF.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so pages cannot be read yet.")
    held = _date(held_on)
    _lang(lang)
    _cap("meetings", config.MEETINGS_PER_DAY)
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


@app.get("/api/g/{token}/meetings/{mid}")
def get_meeting(token: str, mid: int, lang: str = "en-IN"):
    m = meeting_of(group_of(token), mid)
    old = [r["task"] for r in store.rows("SELECT p.task FROM updates u JOIN promises p ON p.id=u.promise_id WHERE u.meeting_id=?", mid)]
    return view_meeting(m, full=True, tr=words(pipeline.record_texts(m["group_id"], mid) + old, _lang(lang))) | {"summary": pipeline.summary_of(m, lang)}


@app.post("/api/g/{token}/meetings/{mid}/summary")
def summary(token: str, mid: int, lang: str = "en-IN"):
    """The whole meeting in a few sentences, in the language the organiser is reading. The members' languages are written together with their letters."""
    m = meeting_of(group_of(token), mid)
    if m["status"] != "ready" or m["stale"]:
        raise Fail(409, "This meeting is still being processed.")
    have = pipeline.summary_of(m, _lang(lang))
    if not have:
        if not sarvam.ready:
            raise Fail(503, "No Sarvam API key is set, so voice notes cannot be made yet.")
        _cap("replies", config.VOICE_REPLIES_PER_DAY)
        have = pipeline.summary_in(m, lang)
    return {"text": have}


class Voices(BaseModel):
    voices: dict[str, int | None]


@app.post("/api/g/{token}/meetings/{mid}/voices")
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


@app.post("/api/g/{token}/meetings/{mid}/publish")
def publish(token: str, mid: int):
    m = meeting_of(group_of(token), mid)
    if m["status"] not in ("review", "ready"):
        raise Fail(409, "This meeting is still being processed.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so voice notes cannot be made yet.")
    store.update("meetings", mid, status="publishing", error=None)
    pipeline.enqueue(mid)
    return {"ok": True}


@app.post("/api/g/{token}/meetings/{mid}/retry")
def retry(token: str, mid: int):
    m = meeting_of(group_of(token), mid)
    empty = m["status"] == "review" and not store.one("SELECT 1 FROM points WHERE meeting_id=?", mid)
    if (m["status"] == "error" and m["failed_step"]) or empty:
        store.update("meetings", mid, status=m["failed_step"] if m["status"] == "error" else "analysing", error=None)
        pipeline.enqueue(mid)
    return {"ok": True}


def _unlink(name: str | None) -> None:
    if name and re.fullmatch(r"[\w-]+\.mp3", name):
        (config.DATA / name).unlink(missing_ok=True)


def _delete_meeting(m: dict) -> None:
    was_sent = changes.sent(m["id"])
    texts = pipeline.record_texts(m["group_id"], m["id"])
    texts += [pipeline.mark(t) for l in json.loads(m["lines"]) for t in {l["t"], l["t"][:220]}]  # what was said, put into other languages
    pipeline.drop_briefs(m["id"])
    for u in store.rows("SELECT promise_id FROM updates WHERE meeting_id=?", m["id"]):
        store.update("promises", u["promise_id"], status="pending")
    if m["audio"] and not store.one("SELECT 1 FROM meetings WHERE audio=? AND id!=?", m["audio"], m["id"]):
        _unlink(m["audio"])
    for f in config.DATA.glob(f"clip-{m['id']}-*.mp3"):
        f.unlink(missing_ok=True)
    store.run("DELETE FROM meetings WHERE id=?", m["id"])
    changes.meeting_deleted(m, was_sent)
    planner.forget(m["group_id"])
    for t in texts:  # cached translations hold what was decided, so they go too, unless another meeting uses the same words
        store.run("DELETE FROM translations WHERE source=?1 AND NOT EXISTS(SELECT 1 FROM meetings WHERE title=?1) "
                  "AND NOT EXISTS(SELECT 1 FROM points WHERE title=?1 OR detail=?1) AND NOT EXISTS(SELECT 1 FROM promises WHERE task=?1 OR due=?1)", t)


@app.delete("/api/g/{token}/meetings/{mid}")
def delete_meeting(token: str, mid: int):
    _delete_meeting(meeting_of(group_of(token), mid))
    return {"ok": True}


# ---------------------------------------------------------------- corrections by the organiser
class LineEdit(BaseModel):
    member_id: int


@app.patch("/api/g/{token}/meetings/{mid}/lines/{n}")
def edit_line(token: str, mid: int, n: int, b: LineEdit):
    """Two people with similar voices can be mixed up. This puts one line under the right name."""
    g = group_of(token)
    m = meeting_of(g, mid)
    lines = json.loads(m["lines"])
    if m["source"] != "audio" or not 1 <= n <= len(lines) or m["status"] not in ("review", "ready"):
        _missing("This item was deleted.")
    who = store.one("SELECT name FROM members WHERE id=? AND group_id=?", b.member_id, g["id"]) or _missing("This person was removed.")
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


@app.post("/api/g/{token}/meetings/{mid}/missed")
def add_missed(token: str, mid: int, b: Missed):
    """The organiser adds something Faisla did not find, tied to the line where it was said, so it has proof like the rest."""
    g = group_of(token)
    m = meeting_of(g, mid)
    n = len(json.loads(m["lines"]))
    if m["status"] not in ("review", "ready") or not 1 <= b.line <= n:
        _missing("This item was deleted.")
    text = pipeline.in_english(b.text, _lang(b.lang))
    spot = {"meeting_id": mid, "first": max(1, b.line - 1) if m["source"] == "audio" else b.line, "last": b.line}
    if b.status in ("agreed", "disputed", "open"):
        changes.added(g["id"], "point", store.insert("points", title=text, status=b.status, sure=1, **spot))
    else:
        if b.member_id:
            store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", b.member_id, g["id"]) or _missing("This person was removed.")
        changes.added(g["id"], "promise", store.insert("promises", group_id=g["id"], member_id=b.member_id, task=text, due_date=_date(b.due_date) if b.due_date else "", accepted=1, **spot))
    store.update("meetings", mid, stale=1)
    return {"ok": True}


class PointEdit(BaseModel):
    lang: str = "en-IN"
    title: str | None = Field(None, min_length=1, max_length=240)
    status: str | None = None


@app.patch("/api/g/{token}/points/{pid}")
def edit_point(token: str, pid: int, b: PointEdit):
    g = group_of(token)
    p = item_of("point", g["id"], pid)
    new = {}
    title = pipeline.in_english(b.title, _lang(b.lang)) if b.title else ""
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


@app.patch("/api/g/{token}/promises/{pid}")
def edit_promise(token: str, pid: int, b: PromiseEdit):
    g = group_of(token)
    p = item_of("promise", g["id"], pid)
    new = {}
    if b.task:
        new["task"] = pipeline.in_english(b.task, _lang(b.lang)) or p["task"]
    if b.due_date is not None and b.due_date != p["due_date"]:
        new |= {"due": "", "due_date": _date(b.due_date) if b.due_date else ""}
    if b.status in ("pending", "done"):
        new["status"] = b.status
    if "member_id" in b.model_fields_set:
        if b.member_id and not store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", b.member_id, g["id"]):
            _missing("This person was removed.")
        new |= {"member_id": b.member_id, "accepted": 1}
    if new:
        store.update("promises", pid, **new)
        changes.edited(g["id"], "promise", p)
        if set(new) != {"status"}:
            store.update("meetings", p["meeting_id"], stale=1)
    return {"ok": True}


@app.delete("/api/g/{token}/{kind}/{iid}")
def delete_item(token: str, kind: str, iid: int):
    if kind not in ("points", "promises"):
        _missing("Not found.")
    g = group_of(token)
    p = item_of(kind[:-1], g["id"], iid)
    changes.removed(g["id"], kind[:-1], p)
    store.run(f"DELETE FROM {kind} WHERE id=?", iid)
    store.update("meetings", p["meeting_id"], stale=1)
    return {"ok": True}


# ---------------------------------------------------------------- chasing promises
@app.post("/api/g/{token}/promises/{pid}/remind")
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
        _cap("replies", config.VOICE_REPLIES_PER_DAY)
        text = sarvam.translate(text, who["lang"])  # not cached: it holds a name
    link = f"{_origin(request)}/m/{who['token']}"
    return {"text": f"{text}\n{link}", "who": who["name"]}


def _origin(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0]
    return f"{'https' if proto == 'https' else 'http'}://{request.headers.get('host', 'localhost')}"


def contested(gid: int) -> list[dict]:
    """Decisions stamped as agreed in the room that somebody has since said no to."""
    out = {}
    for p in store.rows("SELECT p.* FROM points p JOIN meetings m ON m.id=p.meeting_id WHERE m.group_id=? AND p.status='agreed' AND m.status='ready' ORDER BY m.held_on,p.id", gid):
        no = [s["name"] for s in signs(p, changes.of_item("point", p)["before"], lambda s: s) if s["intent"] == "disagree" and not s["old"]]
        if no:
            out[p["id"]] = {"title": p["title"], "no": no}
    return list(out.values())


def _and(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


@app.post("/api/g/{token}/agenda")
def agenda(token: str):
    """The note that opens the next meeting: what was promised and is still not done."""
    g = group_of(token)
    todo = store.rows("SELECT p.task,p.due,p.due_date,b.name FROM promises p LEFT JOIN members b ON b.id=p.member_id JOIN meetings m ON m.id=p.meeting_id "
                      "WHERE p.group_id=? AND p.status='pending' ORDER BY m.held_on,p.id", g["id"])
    done = store.one("SELECT count(*) n FROM promises WHERE group_id=? AND status='done'", g["id"])["n"]
    against = contested(g["id"])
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
    _cap("replies", config.VOICE_REPLIES_PER_DAY)
    text, spoken = sarvam.translate(english, g["lang"]), None
    if config.LANGS[g["lang"]][2]:

        spoken = "data:audio/mpeg;base64," + base64.b64encode(sarvam.speak(text, g["lang"])).decode()
    return {"text": text, "audio": spoken, "lang": g["lang"]}


# ---------------------------------------------------------------- proof clips
@app.post("/api/g/{token}/plan")
def prepare(token: str):
    """Asks the agent to prepare the next meeting. It works in the background, and the page asks how far it is."""
    g = group_of(token)
    if not sarvam.ready:
        raise Fail(503, "This needs a Sarvam API key.")
    if not planner.open_points(g["id"]):
        raise Fail(409, "Everything is settled, so there is nothing to prepare.")
    _cap("plans", config.PLANS_PER_DAY)
    planner.start(g)
    return {"status": "working"}


@app.get("/api/g/{token}/plan")
def get_plan(token: str, lang: str = "en-IN"):
    g = group_of(token)
    n = store.one("SELECT * FROM plans WHERE group_id=?", g["id"])
    if not n or n["status"] == "working" and n["made"] < time.time() - planner.SECONDS - 60:
        return {"status": "none", "open": len(planner.open_points(g["id"]))}
    tr = words(pipeline.record_texts(g["id"]), _lang(lang))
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


def _clip(group_id: int, kind: str, iid: int) -> FileResponse:
    p = item_of(kind, group_id, iid)
    if not p["audio"] or not p["first"]:
        _missing("There is no recording for this.")
    lines = json.loads(p["lines"])
    out = config.DATA / f"clip-{p['meeting_id']}-{p['first']}-{p['last']}.mp3"
    if not out.exists():
        audio.clip(_source(p["audio"]), lines[p["first"] - 1]["s"], pipeline.ends(lines, p["first"], p["last"]), out)
    return FileResponse(out, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})


def _source(name: str) -> Path:
    return config.ROOT / name / "meeting.mp3" if name.startswith("sample") else config.DATA / name


@app.get("/api/g/{token}/clip/{kind}/{iid}.mp3")
def clip_for_group(token: str, kind: str, iid: int):
    return _clip(group_of(token)["id"], kind, iid)


@app.get("/api/g/{token}/recording/{mid}.mp3")
def whole_recording(token: str, mid: int):
    """The meeting from start to end. Only the organiser can hear it: members get the moments behind each decision."""
    m = meeting_of(group_of(token), mid)
    return FileResponse(_source(m["audio"]), media_type="audio/mpeg") if m["audio"] else _missing("There is no recording for this.")


@app.get("/api/g/{token}/voice/{mid}/{voice}.mp3")
def voice_sample(token: str, mid: int, voice: str):
    """A few seconds of one voice, so the organiser can tell who it is."""
    m = meeting_of(group_of(token), mid)
    mine = [(l["e"] - l["s"], i) for i, l in enumerate(json.loads(m["lines"]), 1) if l["v"] == voice]
    if not mine or not m["audio"]:
        _missing("There is no recording of this voice.")
    i = max((x for x in mine if x[0] <= 12), default=max(mine))[1]
    l = json.loads(m["lines"])[i - 1]
    out = config.DATA / f"clip-{mid}-v{i}.mp3"
    if not out.exists():
        audio.clip(_source(m["audio"]), l["s"], min(l["e"], l["s"] + 12), out)
    return FileResponse(out, media_type="audio/mpeg")


# ---------------------------------------------------------------- proof in the reader's language
def _quote_in(group_id: int, kind: str, iid: int, lang: str) -> dict:
    """The words stay as they were spoken. This adds what they mean for someone who does not know that language."""
    item, _ = item_of(kind, group_id, iid), _cap("replies", config.VOICE_REPLIES_PER_DAY)
    said = [l["text"] for l in quote(item, lambda l: "")]
    got = pipeline.means(said, _lang(lang))
    return {"lines": got, "unclear": any(not x and pipeline.foreign(t, lang) for t, x in zip(said, got))}


def _quotes_in(m: dict, lang: str) -> dict:
    """What every quoted line of a meeting means, wherever the reader could not read it: nobody should have to judge words in a script they do not know.
    While the voices are still being named, that is the line each voice is known by."""
    lines, lang = json.loads(m["lines"]), _lang(lang)
    if m["status"] == "naming":
        said = [v["says"] for v in view_meeting(m, full=True)["voices"]]
    else:
        spans = [r for k in ("points", "promises", "updates") for r in store.rows(f"SELECT first,last FROM {k} WHERE meeting_id=?", m["id"]) if r["first"]]
        spans += [{"first": n, "last": n} for p in store.rows("SELECT status,check_note FROM points WHERE meeting_id=?", m["id"]) for n in pipeline.lost_lines(p)]
        said = [l["t"] for r in spans for l in lines[r["first"] - 1:r["last"]]]
    said = [t for t in dict.fromkeys(said) if t and pipeline.foreign(t, lang)]
    got = pipeline.known(said, lang)
    if sarvam.ready and any(pipeline.mark(t) not in got for t in said):
        _cap("replies", config.VOICE_REPLIES_PER_DAY)
        try:
            got = {pipeline.mark(t): x for t, x in zip(said, pipeline.means(said, lang))}
        except SarvamError:
            pass  # what is known already is still shown
    return {"means": {t: x for t in said if (x := got.get(pipeline.mark(t), "").strip()) and x != t.strip()}}


@app.post("/api/g/{token}/meetings/{mid}/quotes")
def quotes_for_group(token: str, mid: int, lang: str = "en-IN"):
    return _quotes_in(meeting_of(group_of(token), mid), lang)


@app.post("/api/m/{token}/meetings/{mid}/quotes")
def quotes_for_member(token: str, mid: int):
    b = member_of(token)
    m = store.one(f"SELECT m.* FROM meetings m WHERE m.id=? AND m.group_id=? AND {store.SHARED}", mid, b["group_id"]) or _missing("This meeting is not shared yet.")
    return _quotes_in(m, b["lang"])


@app.post("/api/g/{token}/meaning/{kind}/{iid}")
def meaning_for_group(token: str, kind: str, iid: int, lang: str = "en-IN"):
    return _quote_in(group_of(token)["id"], kind, iid, lang)


@app.post("/api/m/{token}/meaning/{kind}/{iid}")
def meaning_for_member(token: str, kind: str, iid: int):
    b = member_of(token)
    if not item_of(kind, b["group_id"], iid)["shared"]:
        _missing("This meeting is not shared yet.")
    return _quote_in(b["group_id"], kind, iid, b["lang"])


@app.post("/api/g/{token}/meetings/{mid}/meaning")
def meaning_of_all(token: str, mid: int, lang: str = "en-IN", first: int = 0):
    """What everyone said, in the organiser's language, forty lines at a time."""
    lines = [l["t"] for l in json.loads(meeting_of(group_of(token), mid)["lines"])]
    part = lines[max(0, first):max(0, first) + 40]
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so nothing can be translated yet.")
    _cap("replies", config.VOICE_REPLIES_PER_DAY)
    said = [t for t in part if t]
    got = dict(zip(said, pipeline.means(said, _lang(lang)) if said else []))
    return {"lines": [got.get(t, "") for t in part], "next": max(0, first) + 40 if len(lines) > max(0, first) + 40 else None}


# ---------------------------------------------------------------- one member's page
class Choice(BaseModel):
    lang: str


@app.put("/api/m/{token}/lang")
def choose_language(token: str, c: Choice):
    b = member_of(token)
    store.update("members", b["id"], lang=_lang(c.lang))
    new = _messages(b["group_id"])[:1]
    if new and new[0]["status"] == "ready" and sarvam.ready and c.lang != new[0]["lang"] and not store.one("SELECT 1 FROM spoken WHERE message_id=? AND lang=?", new[0]["id"], c.lang):
        pipeline.saying.submit(pipeline.say_in, new[0]["id"], c.lang)
    return {"ok": True}


@app.post("/api/m/{token}/letter/{mid}")
def letter(token: str, mid: int):
    """Writes this meeting's letter in the language the member has just chosen."""
    b = member_of(token)
    m = store.one(f"SELECT m.* FROM meetings m WHERE m.id=? AND m.group_id=? AND {store.SHARED}", mid, b["group_id"]) or _missing("This meeting is not shared yet.")
    if not sarvam.ready:
        raise Fail(503, "No Sarvam API key is set, so voice notes cannot be made yet.")
    _cap("replies", config.VOICE_REPLIES_PER_DAY)
    pipeline.letter_in(m, b)
    return {"ok": True}


@app.get("/api/m/{token}")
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
    for n in _messages(gid)[:1]:  # the newest one only
        r = store.one("SELECT text,audio,own FROM spoken WHERE message_id=? AND lang=?", n["id"], lang)
        said = {"id": n["id"], "from": n["name"], "created": n["created"], "original": n["lang"], "lang": lang if r else n["lang"], "text": r["text"] if r else n["text"],
                "has_audio": bool(r["audio"]) if r else True, "own": bool(r and r["own"]), "coming": not r and lang != n["lang"] and n["status"] == "working"}
    return {"name": b["name"], "group": b["group_name"], "lang": lang, "jobs": jobs, "lost": lost, "deleted": changes.meetings_lost(gid), "meetings": out, "message": said, "live": sarvam.ready,
            "talk": bool(sarvam.can_talk and out and config.LANGS[lang][2]), "cast": _all_of(gid)}


def _all_of(gid: int) -> dict | None:
    g = store.one("SELECT token FROM groups WHERE id=? AND example>0", gid)
    return {"organiser": g["token"], "people": _cast(gid)} if g else None


@app.post("/api/m/{token}/talk")
async def talk(token: str):
    """Opens one live talk with the voice agent about this person's latest meeting. The agent is told what this page already shows, and nothing else."""
    b = member_of(token)
    m = store.one(f"SELECT m.* FROM meetings m WHERE m.group_id=? AND {store.SHARED} AND m.source='audio' ORDER BY m.held_on DESC,m.id DESC", b["group_id"]) or _missing("Nothing has been shared yet. Come back after the next meeting.")
    if not sarvam.can_talk or not config.LANGS[b["lang"]][2]:
        raise Fail(503, "Talking is not switched on here. Read your letter, or listen to it.")
    _cap("talks", config.TALKS_PER_DAY)
    url = await run_in_threadpool(sarvam.talk_address, f"member-{b['id']}")
    return {"url": url, "seconds": config.TALK_SECONDS, "language": config.LANGS[b["lang"]][0],
            "variables": {"member_name": b["name"], "group_name": b["group_name"], "record": pipeline.talk_facts(m, b)}}


@app.get("/api/m/{token}/clip/{kind}/{iid}.mp3")
def clip_for_member(token: str, kind: str, iid: int):
    b = member_of(token)
    if not item_of(kind, b["group_id"], iid)["shared"]:
        _missing("This meeting is not shared yet.")
    return _clip(b["group_id"], kind, iid)


@app.get("/api/m/{token}/brief/{mid}.mp3")
def brief_audio(token: str, mid: int):
    b = member_of(token)
    r = store.one("SELECT 1 FROM meetings WHERE id=? AND group_id=?", mid, b["group_id"]) and pipeline.letter_for(mid, b)
    if not r or not r["audio"]:
        _missing("There is no voice note for this meeting.")
    f = (config.ROOT if r["audio"].startswith("sample/") else config.DATA) / r["audio"]
    return FileResponse(f, media_type="audio/mpeg")


@app.post("/api/m/{token}/reply")
async def reply(token: str, kind: str = Form(...), item: int = Form(...), text: str = Form("", max_length=600),
                intent: str = Form(""), here: bool = Form(False), file: UploadFile | None = File(None)):
    b = member_of(token)
    if kind not in ("point", "promise"):
        _missing("Not found.")
    it = item_of(kind, b["group_id"], item)
    if not it["shared"]:
        _missing("This meeting is not shared yet.")
    if kind == "promise" and it["member_id"] != b["id"]:
        raise Fail(403, "This job belongs to someone else.")

    said, sign = " ".join(text.split()), {}
    if (file is not None or said) and sarvam.ready:
        _cap("replies", config.VOICE_REPLIES_PER_DAY)
    if file is not None:
        names = [r["name"] for r in store.rows("SELECT name FROM members WHERE group_id=?", b["group_id"])]
        said, _ = await _dictated(file, b["lang"], names, "Someone is saying how a job they took on is going." if kind == "promise"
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
    return {"id": rid, "heard": said, "intent": intent, "settled": bool(settled)}


class Confirm(BaseModel):
    intent: str


@app.post("/api/m/{token}/reply/{rid}/confirm")
def confirm_reply(token: str, rid: int, c: Confirm):
    b = member_of(token)
    r = store.one("SELECT * FROM replies WHERE id=? AND member_id=?", rid, b["id"]) or _missing("This reply was deleted.")
    kind = "point" if r["point_id"] else "promise"
    if c.intent not in pipeline.INTENTS[kind]:
        raise Fail(422, "Choose one of the answers.")
    store.update("replies", rid, intent=c.intent, settled=1)
    _apply(kind, r[f"{kind}_id"], c.intent, b["id"], rid)
    return {"ok": True}


@app.post("/api/m/{token}/sign/{pid}/back")
async def say_it_back(token: str, pid: int, text: str = Form("", max_length=600), file: UploadFile | None = File(None)):
    """Someone who said yes says in their own words what they said yes to. The words are kept beside the yes, the sound is not."""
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
    _cap("replies", config.VOICE_REPLIES_PER_DAY)
    if file is not None:
        names = [x["name"] for x in store.rows("SELECT name FROM members WHERE group_id=?", b["group_id"])]
        said, _ = await _dictated(file, b["lang"], names, "Someone says in their own words what was decided at their community meeting.")
    english = await run_in_threadpool(pipeline.answer_in_english, said, b["lang"], p["title"])
    sure = await run_in_threadpool(pipeline.grasped, p, english)
    store.update("replies", r["id"], back=said, back_english=english, grasp=round(sure, 3))
    return {"heard": said, "ok": sure >= 0.6}


@app.delete("/api/m/{token}/sign/{pid}")
def take_back(token: str, pid: int):
    """Everything this person ever answered to this decision goes, their voice included."""
    b = member_of(token)
    item_of("point", b["group_id"], pid)
    store.run("DELETE FROM replies WHERE member_id=? AND point_id=?", b["id"], pid)
    return {"ok": True}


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


@app.get("/api/m/{token}/sign/{rid}.mp3")
def my_signature(token: str, rid: int, request: Request):
    r = store.one("SELECT voice FROM replies WHERE id=? AND member_id=?", rid, member_of(token)["id"])
    return _sound(request, (r or {}).get("voice") or _missing("There is no recording for this."))


@app.get("/api/g/{token}/sign/{rid}.mp3")
def signature(token: str, rid: int, request: Request):
    r = store.one("SELECT r.voice FROM replies r JOIN members b ON b.id=r.member_id WHERE r.id=? AND r.settled=1 AND r.point_id IS NOT NULL AND b.group_id=?", rid, group_of(token)["id"])
    return _sound(request, (r or {}).get("voice") or _missing("There is no recording for this."))


@app.get("/api/m/{token}/ask/{pid}.mp3")
def ask_aloud(token: str, pid: int, request: Request):
    """The decision read out as a question in this person's language, so that nobody has to answer something they could not read."""
    b = member_of(token)
    p = item_of("point", b["group_id"], pid)
    if not p["shared"]:
        _missing("This meeting is not shared yet.")
    if not sarvam.ready or not config.LANGS[b["lang"]][2]:
        _missing("There is no recording for this.")
    text = pipeline.question(p, b["lang"])
    r = store.one("SELECT voice FROM asked WHERE point_id=? AND lang=? AND source=?", pid, b["lang"], text)
    if not r:
        _cap("replies", config.VOICE_REPLIES_PER_DAY)
        r = {"voice": sarvam.speak(text, b["lang"])}
        store.run("INSERT OR REPLACE INTO asked VALUES(?,?,?,?)", pid, b["lang"], text, r["voice"])
    return _sound(request, r["voice"])


def _apply(kind: str, iid: int, intent: str, member_id: int, rid: int) -> None:
    # A reply never rewrites a decision: it is attached to it, for the organiser to see.
    if kind == "promise" and intent in ("done", "not_yet", "cannot"):
        store.update("promises", iid, status="done" if intent == "done" else "pending")
    if kind == "point":  # a new answer replaces the old one, and the old voice is not kept
        store.run("UPDATE replies SET voice=NULL,shape='' WHERE point_id=? AND member_id=? AND id<?", iid, member_id, rid)


# ---------------------------------------------------------------- real results, for the front page
@app.get("/api/sample")
def sample():
    """The letters the example meeting really produced."""
    if not example.RESULT.exists():
        return {"letters": [], "cloth": None}
    d, people = json.loads(example.RESULT.read_text(encoding="utf-8")), example.SCRIPT["members"]
    m = {"source": "audio", "seconds": d["seconds"], "lines": json.dumps(d["lines"]), "voices": json.dumps(d["voices"])}
    first = lambda v: people[d["voices"][v]]["name"].split()[0] if d["voices"].get(v) is not None else ""
    said = json.loads(example.ANSWERS.read_text(encoding="utf-8")) if example.ANSWERS.exists() else []
    return {"answers": [{"who": people[a["member"]]["name"].split()[0], "lang": people[a["member"]]["lang"], "voice": a["member"], "point": a["point"], "intent": a["intent"], "text": a["text"], "shape": a["shape"],
                         "audio": f"/api/sample/answer/{n}.mp3"} for n, a in enumerate(said)],
            "cloth": cloth(m, d["points"]), "seconds": d["seconds"], "lines": [{"who": first(l["v"]), "voice": list(d["voices"]).index(l["v"]), "s": l["s"], "e": l["e"], "text": l["t"]} for l in d["lines"]],
            "letters": [{"name": people[b["member"]]["name"], "lang": people[b["member"]]["lang"], "text": b["text"], "english": b["english"],
                         "audio": f"/api/sample/{b['member']}.mp3" if b.get("audio") else None} for b in sorted(d["briefs"], key=lambda b: b["member"])]}


@app.get("/api/sample/meeting.mp3")
def sample_meeting():
    f = config.SAMPLE / "meeting.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else _missing("There is no recording for this.")


def _ward() -> tuple[dict, list[dict]]:
    x = example.SHOWS["ward"]
    if not x.result.exists():
        _missing("Not found.")
    d, true = json.loads(x.result.read_text(encoding="utf-8")), json.loads(x.true.read_text(encoding="utf-8"))
    return d, [{"from": true[a][0], "to": true[b][1], "lines": [l for l in d["lines"] if min(l["e"], true[b][1]) - max(l["s"], true[a][0]) > 0.5]} for a, b in x.script["moments"]]


@app.get("/api/sample/ward")
def sample_ward():
    """Three moments from the acted ward meeting, as Faisla wrote them down, and what people answered afterwards."""
    d, moments = _ward()
    x = example.SHOWS["ward"]
    people = [p["name"].split()[0] for p in x.script["members"]]
    who = lambda l: d["voices"].get(l["v"])
    return {"people": people, "moments": [[{"who": people[who(l)] if who(l) is not None else "", "voice": who(l) or 0, "s": max(0, l["s"] - m["from"]), "e": l["e"] - m["from"], "text": l["t"], "side": bool(l.get("side"))} for l in m["lines"]] for m in moments],
            "answers": [{"who": people[a["member"]], "voice": a["member"], "point": a["point"], "intent": a["intent"], "text": a["text"], "shape": a["shape"], "audio": f"/api/sample/ward/answer-{n}.mp3"} for n, a in enumerate(json.loads(x.answers.read_text(encoding="utf-8")))]}


@app.get("/api/sample/ward/meeting.mp3")
def sample_ward_meeting():
    return FileResponse(example.SHOWS["ward"].sound, media_type="audio/mpeg")


@app.get("/api/sample/ward/answer-{n}.mp3")
def sample_ward_answer(n: int):
    f = example.SHOWS["ward"].dir / f"answer-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else _missing("There is no recording for this.")


@app.get("/api/sample/ward/{n}.mp3")
def sample_ward_moment(n: int):
    f = example.SHOWS["ward"].dir / f"moment-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else _missing("There is no recording for this.")


@app.get("/api/sample/real")
def sample_real():
    """Three moments from two real recordings, as Faisla heard them. The recordings are from Indic DiarBench (CC BY 4.0), see README."""
    return FileResponse(config.SAMPLE / "real.json", media_type="application/json")


@app.get("/api/sample/real/{n}.mp3")
def sample_real_audio(n: int):
    f = config.SAMPLE / f"real-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else _missing("There is no recording for this.")


@app.get("/api/sample/choices")
def sample_choices():
    """The other ways the example meeting can go in the story, and what Faisla made of each. See app/choices.py."""
    return FileResponse(config.SAMPLE / "choices.json", media_type="application/json")


@app.get("/api/sample/choices.mp3")
def sample_choice_lines():
    return FileResponse(config.SAMPLE / "choices.mp3", media_type="audio/mpeg")


@app.get("/api/sample/choice/{way}.mp3")
def sample_choice_letter(way: str):
    f = config.SAMPLE / f"choice-{way}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if re.fullmatch(r"[a-z]+-[a-z]+", way) and f.exists() else _missing("There is no recording for this.")


@app.get("/api/sample/answer/{n}.mp3")
def sample_answer(n: int):
    f = config.SAMPLE / f"answer-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else _missing("There is no recording for this.")


@app.get("/api/sample/{n}.mp3")
def sample_audio(n: int):
    f = config.SAMPLE / f"brief-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else _missing("There is no recording for this.")


# ---------------------------------------------------------------- pages
mimetypes.add_type("text/javascript", ".js")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.api_route("/", methods=["GET", "HEAD"])
@app.api_route("/new", methods=["GET", "HEAD"])
@app.api_route("/login", methods=["GET", "HEAD"])
@app.api_route("/story", methods=["GET", "HEAD"])
@app.get("/g/{token}")
@app.get("/g/{token}/{rest:path}")
@app.get("/m/{token}")
def page(token: str = "", rest: str = ""):
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
