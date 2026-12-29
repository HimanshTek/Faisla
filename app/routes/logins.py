"""An optional login. It only keeps a person's links for them; every page works without one."""
from typing import Annotated

from fastapi import APIRouter, Cookie, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .. import login, store
from .base import cap, Fail, group_of, member_of

router = APIRouter()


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


@router.post("/api/login/new")
def new_login(b: Login, request: Request, key: Key = None):
    if len(login.key_of(b.name)) < 3:
        raise Fail(422, "Choose a name of at least 3 letters.")
    if len(b.password) < login.SHORTEST or login.key_of(b.password) == login.key_of(b.name):
        raise Fail(422, "Choose a password of at least {n} letters or numbers, and not the name itself.", n=login.SHORTEST)
    cap("logins", 500)
    lid = login.make(b.name, b.password)
    if not lid:
        raise Fail(409, "Someone already uses this name. Choose another, or log in if it is yours.")
    login.end(key)
    return _welcome(request, lid)


@router.post("/api/login")
def log_in(b: Login, request: Request, key: Key = None):
    who = ("name " + login.key_of(b.name), "from " + (request.client.host if request.client else "?"))
    if login.tired(*who):
        raise Fail(429, "Too many wrong tries. Wait 15 minutes, or open your page from its link.")
    lid = login.check(b.name, b.password, *who)
    if not lid:
        raise Fail(401, "The name or the password is not right.")
    login.end(key)
    return _welcome(request, lid)


@router.post("/api/logout")
def log_out(key: Key = None):
    login.end(key)
    r = JSONResponse({"ok": True})
    r.delete_cookie(login.COOKIE, path="/api")
    return r


@router.get("/api/me")
def me(key: Key = None):
    who = login.who(key)
    return {"name": who["name"], **login.pages(who["id"])} if who else {"name": None}


@router.delete("/api/me")
def delete_login(key: Key = None):
    """The login and its list go. The registers and the letters themselves stay where they are."""
    store.run("DELETE FROM logins WHERE id=?", _me(key)["id"])
    return log_out(None)


def _which(b: Keep) -> dict:
    return {"member_id": member_of(b.token)["id"]} if b.as_member else {"group_id": group_of(b.token)["id"]}


@router.post("/api/me/keep")
def keep_page(b: Keep, key: Key = None):
    """Whoever holds a private link can already open the page, so keeping it gives them nothing new."""
    login.keep(_me(key)["id"], **_which(b))
    return {"ok": True}


@router.post("/api/me/drop")
def drop_page(b: Keep, key: Key = None):
    login.drop(_me(key)["id"], **_which(b))
    return {"ok": True}
