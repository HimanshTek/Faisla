"""The two examples and the three real recordings, for the front page."""
import json
import re

from fastapi import APIRouter
from fastapi.responses import FileResponse

from .. import config, example
from .base import missing
from .views import cloth

router = APIRouter()


@router.get("/api/sample")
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


@router.get("/api/sample/meeting.mp3")
def sample_meeting():
    f = config.SAMPLE / "meeting.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else missing("There is no recording for this.")


def _ward() -> tuple[dict, list[dict]]:
    x = example.SHOWS["ward"]
    if not x.result.exists():
        missing("Not found.")
    d, true = json.loads(x.result.read_text(encoding="utf-8")), json.loads(x.true.read_text(encoding="utf-8"))
    return d, [{"from": true[a][0], "to": true[b][1], "lines": [l for l in d["lines"] if min(l["e"], true[b][1]) - max(l["s"], true[a][0]) > 0.5]} for a, b in x.script["moments"]]


@router.get("/api/sample/ward")
def sample_ward():
    """Three moments from the acted ward meeting, as Faisla wrote them down, and what people answered afterwards."""
    d, moments = _ward()
    x = example.SHOWS["ward"]
    people = [p["name"].split()[0] for p in x.script["members"]]
    who = lambda l: d["voices"].get(l["v"])
    return {"people": people, "moments": [[{"who": people[who(l)] if who(l) is not None else "", "voice": who(l) or 0, "s": max(0, l["s"] - m["from"]), "e": l["e"] - m["from"], "text": l["t"], "side": bool(l.get("side"))} for l in m["lines"]] for m in moments],
            "answers": [{"who": people[a["member"]], "voice": a["member"], "point": a["point"], "intent": a["intent"], "text": a["text"], "shape": a["shape"], "audio": f"/api/sample/ward/answer-{n}.mp3"} for n, a in enumerate(json.loads(x.answers.read_text(encoding="utf-8")))]}


@router.get("/api/sample/ward/meeting.mp3")
def sample_ward_meeting():
    return FileResponse(example.SHOWS["ward"].sound, media_type="audio/mpeg")


@router.get("/api/sample/ward/answer-{n}.mp3")
def sample_ward_answer(n: int):
    f = example.SHOWS["ward"].dir / f"answer-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else missing("There is no recording for this.")


@router.get("/api/sample/ward/{n}.mp3")
def sample_ward_moment(n: int):
    f = example.SHOWS["ward"].dir / f"moment-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else missing("There is no recording for this.")


@router.get("/api/sample/real")
def sample_real():
    """Three moments from two real recordings, as Faisla heard them. The recordings are from Indic DiarBench (CC BY 4.0), see README."""
    return FileResponse(config.SAMPLE / "real.json", media_type="application/json")


@router.get("/api/sample/real/{n}.mp3")
def sample_real_audio(n: int):
    f = config.SAMPLE / f"real-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else missing("There is no recording for this.")


@router.get("/api/sample/choices")
def sample_choices():
    """The other ways the example meeting can go in the story, and what Faisla made of each. See app/choices.py."""
    return FileResponse(config.SAMPLE / "choices.json", media_type="application/json")


@router.get("/api/sample/choices.mp3")
def sample_choice_lines():
    return FileResponse(config.SAMPLE / "choices.mp3", media_type="audio/mpeg")


@router.get("/api/sample/choice/{way}.mp3")
def sample_choice_letter(way: str):
    f = config.SAMPLE / f"choice-{way}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if re.fullmatch(r"[a-z]+-[a-z]+", way) and f.exists() else missing("There is no recording for this.")


@router.get("/api/sample/answer/{n}.mp3")
def sample_answer(n: int):
    f = config.SAMPLE / f"answer-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else missing("There is no recording for this.")


@router.get("/api/sample/{n}.mp3")
def sample_audio(n: int):
    f = config.SAMPLE / f"brief-{n}.mp3"
    return FileResponse(f, media_type="audio/mpeg") if f.exists() else missing("There is no recording for this.")
