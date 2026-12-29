"""A group and its members."""
import time
from datetime import date

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field

from .. import config, consent, example, login, pipeline, planner, store
from .base import cap, dictated, Fail, group_of, language, missing
from .logins import Key
from .meetings import forget_meeting, unlink
from .messages import forget_message, messages_of
from .views import cloth, words

router = APIRouter()


class NewMember(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    lang: str
    about: str = Field("", max_length=160)


class NewGroup(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    lang: str = "hi-IN"
    members: list[NewMember] = Field(default=[], max_length=60)


def _add_member(group_id: int, x: NewMember, skip: int = 0) -> None:
    name = " ".join(x.name.split())
    if not name:
        raise Fail(422, "Type a name.")
    if store.one("SELECT 1 FROM members WHERE group_id=? AND lower(name)=lower(?) AND id!=?", group_id, name, skip):
        raise Fail(409, "There is already a {name}. Add a surname or flat number to tell them apart.", name=name)
    if skip:
        store.update("members", skip, name=name, lang=language(x.lang), about=x.about.strip())
    else:
        store.insert("members", group_id=group_id, token=store.token(), name=name, lang=language(x.lang), about=x.about.strip())


@router.post("/api/groups")
def new_group(b: NewGroup, key: Key = None):
    cap("groups", 500)
    if len({" ".join(x.name.lower().split()) for x in b.members}) < len(b.members):
        raise Fail(409, "Two people have the same name. Add a surname or flat number to tell them apart.")
    for x in b.members:
        language(x.lang)
    t = store.token()
    gid = store.insert("groups", token=t, name=b.name.strip(), lang=language(b.lang), created=time.time())
    for x in b.members:
        _add_member(gid, x)
    if me := login.who(key):
        login.keep(me["id"], group_id=gid)
    return {"token": t}


@router.post("/api/example")
def new_example(which: str = "society"):
    if which not in example.SHOWS:
        missing("Not found.")
    cap("examples", 1000)
    t = example.create(which)
    gid = group_of(t)["id"]
    return {"token": t, "people": cast(gid), "meeting": store.one("SELECT max(id) AS id FROM meetings WHERE group_id=?", gid)["id"]}


def cast(gid: int) -> list[dict]:
    """The people of an example society. Its pages are open to whoever holds one of them, so a visitor can see it through each person's eyes."""
    return store.rows("SELECT b.token,b.name,b.lang,b.about FROM members b JOIN groups g ON g.id=b.group_id WHERE g.id=? AND g.example>0 ORDER BY b.id", gid)


class Person(BaseModel):
    name: str = ""
    lang: str = "hi-IN"
    about: str = ""


ROLL = ('Return JSON: {"people": [{"name": the person\'s name in English letters, "language": the English name of the language they prefer, '
        'or "", "about": anything else said about them, such as flat number, role or needs, in short English, or ""}]}. '
        "One entry for each person mentioned. Never add a person who was not mentioned.")


@router.post("/api/roll")
async def spoken_roll(file: UploadFile = File(...), lang: str = Form("hi-IN")):
    """Say who is in the group instead of typing it. Nothing is stored: the names go back into the form to be checked."""
    language(lang)
    cap("replies", config.VOICE_REPLIES_PER_DAY)
    said, got = await dictated(file, lang, [], "The organiser of a community group in India is listing the people in it.", ROLL)
    codes = {n.lower(): c for c, (n, *_) in config.LANGS.items()}
    people = [{"name": pipeline._text(x, "name")[:60], "lang": codes.get(pipeline._text(x, "language").lower(), lang), "about": pipeline._text(x, "about")[:160]}
              for x in pipeline._list(got, "people")[:30]]
    people = [x for x in people if x["name"]]
    if not people:
        raise Fail(422, "No names were heard. Say each name slowly, then their language.")
    return {"heard": said, "people": people}


@router.get("/api/g/{token}")
def get_group(token: str, lang: str = "en-IN"):
    g = group_of(token)
    tr = words(pipeline.record_texts(g["id"]), language(lang))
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
            "promises": promises, "asking": consent.to_talk_to(g["id"], t), "contested": len(consent.contested(g["id"])), "open": len(planner.open_points(g["id"])), "today": date.today().isoformat(), "messages": messages_of(g["id"])}


@router.delete("/api/g/{token}")
def delete_group(token: str):
    g = group_of(token)
    for m in store.rows("SELECT * FROM meetings WHERE group_id=?", g["id"]):
        forget_meeting(m)
    for n in store.rows("SELECT * FROM messages WHERE group_id=?", g["id"]):
        forget_message(n)
    store.run("DELETE FROM groups WHERE id=?", g["id"])
    return {"ok": True}


@router.post("/api/g/{token}/members")
def add_member(token: str, b: NewMember):
    g = group_of(token)
    if store.one("SELECT count(*) n FROM members WHERE group_id=?", g["id"])["n"] >= 200:
        raise Fail(409, "A group can have up to 200 people.")
    _add_member(g["id"], b)
    return {"ok": True}


@router.put("/api/g/{token}/members/{mid}")
def edit_member(token: str, mid: int, b: NewMember):
    g = group_of(token)
    store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", mid, g["id"]) or missing("This person was removed.")
    _add_member(g["id"], b, skip=mid)
    return {"ok": True}


@router.delete("/api/g/{token}/members/{mid}")
def remove_member(token: str, mid: int):
    g = group_of(token)
    for b in store.rows("SELECT audio FROM briefs WHERE member_id=?", mid):
        if b["audio"] and store.one("SELECT 1 FROM members WHERE id=? AND group_id=?", mid, g["id"]):
            unlink(b["audio"])
    for n in store.rows("SELECT * FROM messages WHERE member_id=? AND group_id=?", mid, g["id"]):
        forget_message(n)
    store.run("DELETE FROM members WHERE id=? AND group_id=?", mid, g["id"])
    return {"ok": True}
