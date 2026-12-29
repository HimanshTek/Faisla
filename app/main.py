"""The app itself: start-up, headers, errors and the pages. What the pages ask for is in routes/, and when a yes counts is in consent.py."""
import mimetypes
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import audio, config, example, pipeline, store
from .pipeline import sarvam
from .routes import ROUTERS
from .routes.base import Fail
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
for r in ROUTERS:
    app.include_router(r)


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


# ---------------------------------------------------------------- basics
@app.get("/api/config")
def get_config():
    return {"live": sarvam.ready, "max_minutes": config.MAX_MINUTES, "forgets": config.FORGETS,
            "langs": [{"code": c, "name": n, "own": o, "speaks": bool(v)} for c, (n, o, v) in config.LANGS.items()]}


@app.api_route("/api/health", methods=["GET", "HEAD"])
def health():
    return {"ok": True}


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
