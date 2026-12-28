"""A stand-in for api.sarvam.ai, so the whole app can be tested without a key or credits.

It answers from sample/script.json and rejects any request that breaks a limit in Sarvam's documentation.
Its "voices" are plain tones. Nothing it returns is evidence of how well the real models do.
"""
import base64
import json
import re
import subprocess
import threading
import zlib
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect

SCRIPT = json.loads((Path(__file__).parent.parent / "sample" / "script.json").read_text(encoding="utf-8"))
HAND = SCRIPT["by_hand"]
SPEAKS = {"hi-IN", "en-IN", "bn-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN"}
app = FastAPI()
DUBS = {"as", "bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"}
state = {"calls": [], "fail": {}, "jobs": {}, "dubs": {}, "say": {}, "base": "", "agents": [], "chats": {}}


def reset() -> None:
    state.update(calls=[], fail={}, jobs={}, dubs={}, say={}, chats={})


@app.middleware("http")
async def gate(request: Request, call_next):
    from fastapi.responses import JSONResponse
    path = request.url.path
    state["calls"].append(path)
    if path.startswith("/blob"):
        if "api-subscription-key" in request.headers:
            return JSONResponse({"error": {"message": "the key was sent to a storage link"}}, 400)
    elif path.startswith(("/v2/agents", "/v1/conversations", "/v1/responses")):
        if request.headers.get("authorization") != "Bearer test-key" or request.headers.get("x-panja-origin") != "managed_agents":
            return JSONResponse({"error": {"message": "bad key"}}, 403)
    elif path.startswith("/api/app-runtime"):
        if request.headers.get("x-api-key") != "voice-key":  # Voice Agents has its own keys, and refuses the ordinary one
            return JSONResponse({"error": {"message": "(401) Unauthorized"}}, 401)
    elif request.headers.get("api-subscription-key") != "test-key":
        return JSONResponse({"error": {"message": "bad key"}}, 403)
    for prefix, left in state["fail"].items():
        if path.startswith(prefix) and left:
            code = left.pop(0)
            if code:
                return JSONResponse({"error": {"message": "planned failure"}}, code, {"Retry-After": "0"})
    return await call_next(request)


def need(ok: bool, why: str) -> None:
    if not ok:
        raise HTTPException(400, why)


def tone(seconds: float, hz: int = 220) -> bytes:
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency={hz}:duration={seconds}",
                           "-af", "volume=0.15", "-f", "mp3", "-"], capture_output=True, check=True).stdout


# ---------------------------------------------------------------- speech to text
@app.post("/speech-to-text/job/v1")
async def new_job(r: Request):
    p = (await r.json())["job_parameters"]
    need(p["model"] == "saaras:v4" and p["with_diarization"] is True, "model or diarization")
    need(1 <= p.get("num_speakers", 1) <= 20, "speaker limit")
    need("keyterms" not in p, "names sent as a hint turn up in recordings where nobody said them")
    job = f"job{len(state['jobs']) + 1}"
    state["jobs"][job] = {"polls": 0, "started": False, "audio": b""}
    return {"job_id": job, "job_state": "Accepted"}


@app.post("/speech-to-text/job/v1/upload-files")
async def upload(r: Request):
    b = await r.json()
    return {"upload_urls": {f: {"file_url": f"{state['base']}/blob/{b['job_id']}"} for f in b["files"]}}


@app.put("/blob/{job}")
async def put_blob(job: str, r: Request):
    need(r.headers.get("x-ms-blob-type") == "BlockBlob", "blob header")
    state["jobs"][job]["audio"] = await r.body()
    return {}


@app.post("/speech-to-text/job/v1/download-files")
async def download(r: Request):
    b = await r.json()
    need(b["files"] == ["0.json"], "file names must come from job status")
    return {"download_urls": {"0.json": {"file_url": f"{state['base']}/blob/{b['job_id']}/0.json"}}}


@app.post("/speech-to-text/job/v1/{job}/start")
def start(job: str):
    need(len(state["jobs"][job]["audio"]) > 1000, "nothing was uploaded")
    state["jobs"][job]["started"] = True
    return {"job_state": "Pending"}


@app.get("/speech-to-text/job/v1/{job}/status")
def status(job: str):
    j = state["jobs"][job]
    need(j["started"], "not started")
    j["polls"] += 1
    done = j["polls"] > 1
    return {"job_state": "Completed" if done else "Running", "job_details": [{"outputs": [{"file_name": "0.json"}]}] if done else []}


@app.get("/blob/{job}/0.json")
def transcript(job: str):
    if "transcript" in state["say"]:
        return state["say"]["transcript"]
    entries, at = [], 0.0
    for who, _, text, *_ in SCRIPT["lines"]:
        end = at + max(1.2, len(text) / 14)
        entries.append({"speaker_id": str(who), "transcript": text, "start_time_seconds": at, "end_time_seconds": end})
        at = end + 0.5
    return {"transcript": " ".join(e["transcript"] for e in entries), "language_code": "hi-IN", "diarized_transcript": {"entries": entries}}


@app.post("/v2/dictate")
async def dictate(r: Request):
    f = await r.form()
    need(f["file"].size > 200 and f["language_code"] and json.loads(f["context"])["text"], "file, language or context")
    need(len(json.loads(f.get("vocabulary", "[]"))) <= 200, "vocabulary limit")
    out = {"text": state["say"].get("reply", "हो गया, कल करवा दिया")}
    if "output_rules" in f:
        out["output"] = {"text": json.dumps({"people": state["say"].get("people", [])}, ensure_ascii=False)}
    return out


# ---------------------------------------------------------------- language
@app.post("/v2/chat/completions")
async def chat(r: Request):
    b = await r.json()
    need(b["model"] in ("sarvam-105b", "glm5.3-flash") and b["max_tokens"] <= 4096, "model or token cap")
    need(b["response_format"] == {"type": "json_object"}, "JSON mode")
    rules, user = (m["content"] for m in b["messages"])
    user, form = user.split("Answer only with JSON in exactly this shape:\n")
    form = json.loads(form)
    kind = "meeting_record" if "points" in form else "spoken_note" if "note" in form else "answer" if list(form) == ["english"] else "heading" if "proposal" in form else "entries"
    if state["say"].get("blank", 0) > 0:  # the real model often hands the form back unfilled
        state["say"]["blank"] -= 1
        out = form
    elif kind == "meeting_record" and b["model"] == "glm5.3-flash" and "second_opinion" in state["say"]:
        out = state["say"]["second_opinion"]
    elif kind in state["say"]:
        out = state["say"][kind]
        if isinstance(out, list):  # a different answer each time it is asked
            out = out.pop(0) if len(out) > 1 else out[0]
    else:
        out = {"meeting_record": _record, "spoken_note": _note, "entries": _entries}.get(kind, lambda *_: form)(user, rules)
    return {"choices": [{"message": {"content": json.dumps(out, ensure_ascii=False)}, "finish_reason": "stop"}]}


def _lang(rules: str) -> str:
    from app import config  # not at the top: it reads the environment, which the tests set after importing this file
    return next((c for c, (name, *_) in config.LANGS.items() if re.search(rf"(Write it in|everyday) {name}\b", rules)), "en-IN")


def _native(english: str, lang: str) -> str:
    """Not a translation: the language's own name, so the script is right, with every number of the sentence kept."""
    from app import config
    own = config.LANGS[lang][1]
    return english if lang == "en-IN" and all(c.isascii() for c in english if c.isalpha()) else " ".join([own] * 8 + re.findall(r"\d[\d,]*", english)) + f". {own}" * (len(re.findall(r"[.।?!](?=\s)", english)))


def _record(user: str, rules: str) -> dict:
    names = [m["name"] for m in SCRIPT["members"]]
    old = {t: int(i) for i, t in re.findall(r"^(\d+)\. [^:\n]+: (.+)$", user, re.M)}
    past = SCRIPT["earlier"]["promises"]
    if "Page:" in user:
        return {"points": [], "old_promises": [], "promises": [
            {"owner": names[p["member"]], "task": p["task"], "due": "", "due_date": "", "start_line": p["first"], "end_line": p["last"]} for p in past]}
    return {"points": [{"title": p["title"], "detail": p["detail"], "start_line": p["first"], "end_line": p["last"], "revises": 0} for p in HAND["points"]],
            "promises": [{"owner": names[p["member"]], "task": p["task"], "due": p["due"], "due_date": p["due_date"],
                          "start_line": p["first"], "end_line": p["last"]} for p in HAND["promises"]],
            "old_promises": [{"id": old[past[u["earlier"]]["task"]], "state": u["state"], "start_line": u["first"], "end_line": u["last"]}
                             for u in HAND["updates"] if past[u["earlier"]]["task"] in old]}


def _note(facts: str, rules: str) -> dict:
    if "short summary of a community meeting" in rules:  # whole sentences, as asked: a copied label with its colon is turned down
        note = facts.replace(":", " this,").replace("\n", " ")
        return {"note": _native(note, _lang(rules)), "english": note}
    who = re.search(r"This note is for ([^.]+)\.", facts)
    note = f"Hello {who[1] if who else 'everyone'}. " + " ".join(l for l in facts.splitlines()[1:] if not l.startswith("This note"))[:700]
    return {"note": _native(note, _lang(rules)), "english": note}


def _entries(user: str, rules: str) -> dict:
    lang = _lang(rules)
    known = HAND["translations"].get(lang, {})
    return {n: known.get(t) or _native(t, lang) for n, t in json.loads(user).items()}


@app.post("/v2/systemone")
async def prism(r: Request):
    b = await r.json()
    need(b["model"] == "sarvam-prism", "model")
    past, out = SCRIPT["earlier"]["promises"], {}
    for name, q in b["questions"].items():
        about = q["instructions"] + "\n" + b["state"]
        if name in state["say"]:
            out[name] = state["say"][name]
        elif name == "objection":  # the last line in which someone says "I don't agree"
            line = next((k for k, t in reversed(q["criteria"].items()) if k != "none" and "don't agree" in t), "none")
            out[name] = {"type": "choice", "choice": line, "confidence": 0.8, "probabilities": {k: 0.9 if k == line else 0.0 for k in q["criteria"]}}
        elif q["type"] == "noul":
            no = name in ("more", "about", "twice", "yet", "mistake", "settled") or name == "to" and q["instructions"].startswith("Does the note greet") or q["instructions"].startswith(("Does any sentence", "Does any one sentence")) or name.isdigit() and name not in b["state"].replace(",", "")
            out[name] = {"type": "noul", "noul": 0.02 if no else 0.93}
        else:
            pick = _who(name, q["criteria"], b["state"]) if name.startswith(("voice", "name", "doer")) else "nothing" if name == "work" else "decided" if "finished" in q["criteria"] else next((p["status"] for p in HAND["points"] if p["title"] in q["instructions"]), None) or next(
                (p["status"] for p in HAND["points"] if p["title"] in about), None) or next(
                (u["state"] for u in HAND["updates"] if past[u["earlier"]]["task"] in about), None)
            pick = pick if pick in q["criteria"] else next(iter(q["criteria"]))
            rest = [k for k in q["criteria"] if k != pick]
            out[name] = {"type": "choice", "choice": pick, "confidence": 0.8, "probabilities": {pick: 0.9, **{k: 0.1 / len(rest) for k in rest}}}
    return {"answers": out}


def _who(name: str, options: dict, state: str) -> str:
    """The first three people in the script are the first three voices, and the fourth never gives a name. A job is its owner's."""
    if name == "doer":
        owner = next((HAND_NAMES[p["member"]] for p in HAND["promises"] + SCRIPT["earlier"]["promises"] if p["task"] in state), "")
        return next((k for k, text in options.items() if owner and text.startswith(owner)), "unclear")
    want = re.search(r"\d+", name)[0]
    if int(want) > 2:
        return "unknown"
    return next((k for k in options if re.fullmatch(rf"[nv]{want}", k)), "unknown")


HAND_NAMES = [m["name"] for m in SCRIPT["members"]]


@app.post("/v2/embeddings")
async def embed(r: Request):
    """Not a real embedding: one place for each word, so entries that share words are near each other."""
    b = await r.json()
    need(b["model"] == "embeddinggemma-2" and 0 < len(b["input"]) <= 64 and all(t.startswith(("title: none | text: ", "task: search result | query: ")) for t in b["input"]), "model or prefix")
    out = []
    for i, t in enumerate(b["input"]):
        v = [0.0] * 768
        for word in re.findall(r"\w+", t.split(": ", 2)[2].lower()):
            v[zlib.crc32(word.encode()) % 768] += 1
        size = sum(x * x for x in v) ** 0.5 or 1
        out.append({"index": i, "embedding": [x / size for x in v]})
    return {"data": out[::-1]}


# ---------------------------------------------------------------- dubbing
@app.post("/dubbing/jobs")
async def new_dub(r: Request):
    b = await r.json()
    need({b["src_lang"].split("-")[0], *(t.split("-")[0] for t in b["target_langs"])} <= DUBS and b["src_lang"] not in b["target_langs"], "dubbing languages")
    need(b["voice_cloning"] is True and b["export_options"] == ["audio_vocals", "srt"], "dubbing options")
    job = f"dub{len(state['dubs']) + 1}"
    state["dubs"][job] = {"to": b["target_langs"], "polls": 0}
    state["jobs"][job] = {"audio": b""}
    return {"data": {"job_id": job, "upload_url": f"{state['base']}/blob/{job}"}}


@app.post("/dubbing/jobs/{job}/start")
def start_dub(job: str):
    need(len(state["jobs"][job]["audio"]) > 1000, "nothing was uploaded")
    return {"data": {}}


@app.get("/dubbing/jobs/{job}/live-status")
def dub_status(job: str):
    state["dubs"][job]["polls"] += 1
    return {"data": {"status": "completed" if state["dubs"][job]["polls"] > 1 else "processing"}}


@app.get("/dubbing/jobs/{job}/export-status")
def dub_files(job: str):
    """Like the real one, the files come a little after the job calls itself completed."""
    d = state["dubs"][job]
    ready = d["polls"] > 2
    return {"data": {"exports": [{"target_language": t, "export_type": kind, "status": "failed" if t in state["say"].get("undubbed", []) and ready else "completed" if ready else "in_progress",
                                  "download_url": f"{state['base']}/blob/{job}/{t}.{end}" if ready else None} for t in d["to"] for kind, end in (("audio_vocals", "wav"), ("srt", "srt"))]}}


@app.get("/blob/{job}/{lang}.{kind}")
def dubbed(job: str, lang: str, kind: str):
    from fastapi import Response
    return Response(tone(2) if kind == "wav" else f"1\n00:00:00,000 --> 00:00:02,000\n[{lang}] The lift people come on Sunday\n".encode())


@app.post("/translate")
async def translate(r: Request):
    b = await r.json()
    need(b["source_language_code"] != b["target_language_code"], "same language")
    if b["source_language_code"] == "auto" and re.search("[\u0600-\u06ffৰৱ]", b["input"]):
        raise HTTPException(422, "Unable to detect the language")  # as the real one does for Urdu and Assamese
    if b["model"] == "mayura:v1":
        need(len(b["input"]) <= 1000 and {b["source_language_code"], b["target_language_code"]} <= SPEAKS | {"auto"}, "mayura limits")
    else:
        need(b["model"] == "sarvam-translate:v1" and b["mode"] == "formal" and len(b["input"]) <= 2000, "sarvam-translate limits")
    known = HAND["translations"].get(b["target_language_code"], {})
    tag = b["target_language_code"][:2]
    return {"translated_text": "\n".join(known.get(l, f"[{tag}] {l}") for l in b["input"].split("\n"))}


@app.post("/text-to-speech")
async def speak(r: Request):
    b = await r.json()
    need(0 < len(b["text"]) <= 2500 and b["language_code"] in SPEAKS and b["speaker"], "text, language or voice")
    return {"audios": [base64.b64encode(tone(max(1.0, len(b["text"]) / 40))).decode()]}


# ---------------------------------------------------------------- documents
@app.post("/doc-ai/v1/job/parse")
async def parse(r: Request):
    f = await r.form()
    need(f["output_format"] == "md" and f["language"] in SPEAKS and f["file"].size > 0, "document fields")
    return {"job_id": "doc1"}


@app.get("/doc-ai/v1/job/{job}/status")
def doc_status(job: str):
    return {"status": "completed"}


@app.get("/doc-ai/v1/job/{job}/results")
def doc_results(job: str):
    return {"documents": [{"pages": [{"blocks": [{"text": t, "reading_order": i} for i, t in enumerate(SCRIPT["earlier"]["lines"])]}]}]}


# ---------------------------------------------------------------- voice agents, as the web kit (0.0.42) talks to them
@app.get("/api/app-runtime/orgs/{org}/workspaces/{space}/apps/{agent}/url")
def talk_address(org: str, space: str, agent: str, interaction_type: str):
    need((org, space, agent, interaction_type) == ("org1", "space1", "agent1", "call"), "which agent")
    return {"url": state["base"].replace("http", "ws") + "/live?signed=a%2Fb%2Bc", "reference_id": "ref1"}


@app.websocket("/live")
async def live(ws: WebSocket):
    try:
        await _live(ws)
    except WebSocketDisconnect:  # they hung up
        pass


async def _live(ws: WebSocket):
    """Greets, waits for two seconds of real sound, answers with the first line of the record it was given, then says goodbye."""
    q, now = ws.query_params, 1.0
    if (q.get("signed"), q.get("interaction_type"), q.get("input_sample_rate"), q.get("user_identifier_type")) != ("a/b+c", "call", "16000", "custom"):
        return await ws.close(4000)
    await ws.accept()
    send = lambda kind, **more: ws.send_json({"type": kind, "origin": "server", "timestamp": now, **more})
    beep = base64.b64encode(subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=330:duration=0.5", "-af", "volume=0.8", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout).decode()
    async def speak(words):
        await send("server.event.transcription", role="bot", content=words)
        for _ in range(3):
            await send("server.media.audio_chunk", audio_base64=beep, status="pending")
        await send("server.media.audio_chunk", audio_base64="", status="completed")
    hello, heard = await ws.receive_json(), 0
    state["talk"] = {"hello": hello, "bytes": 0, "loud": 0}
    if hello["type"] != "client.action.interaction_start" or set(hello["agent_variables"]) != {"member_name", "group_name", "record"}:
        return await ws.close(4001)
    await send("server.action.interaction_connected", interaction_id="i1")
    await send("server.system.ping", event_id=7)
    await speak(f"Namaste {hello['agent_variables']['member_name']}")
    while heard < 64000:  # two seconds
        m = await ws.receive_json()
        if m["type"] == "client.system.pong":
            state["talk"]["pong"] = m["event_id"]
        else:
            need(m["type"] == "client.media.audio_chunk" and m["sample_rate"] == 16000 and m["format"] == "audio/wav", "sound message")
            sound = base64.b64decode(m["audio_base64"])
            heard += len(sound)
            state["talk"]["bytes"] = heard
            state["talk"]["loud"] = max(state["talk"]["loud"], *memoryview(sound).cast("h"))
    await send("server.event.transcription", role="user", content="What was decided?")
    await speak(hello["agent_variables"]["record"].split("\n")[1])
    await send("server.action.interaction_end")
    await ws.close()


# ---------------------------------------------------------------- Managed Agents: it asks for everything the real one asked for in trials, then answers
@app.get("/v2/agents")
def agents():
    return {"data": state["agents"]}


@app.post("/v2/agents")
async def new_agent(r: Request):
    b = await r.json()
    need(b["name"] and b["instructions"] and b["settings"]["output_schema"]["type"] == "object" and not any(b["settings"]["builtin_tools"].values()), "settings")
    state["agents"].append({"id": f"agent{len(state['agents'])}", "name": b["name"], "live": False})
    return state["agents"][-1]


@app.post("/v2/agents/{aid}/versions")
def agent_version(aid: str):
    return {"version": 1}


@app.post("/v2/agents/{aid}/deploy")
def agent_live(aid: str):
    next(a for a in state["agents"] if a["id"] == aid)["live"] = True
    return {"version": 1}


@app.post("/v1/conversations")
async def new_chat(r: Request):
    aid = (await r.json())["agentId"]
    need(any(a["id"] == aid and a["live"] for a in state["agents"]), "the agent is not deployed")
    sid = f"chat{len(state['chats'])}"
    state["chats"][sid] = {"turn": 0, "got": {}, "gone": False}
    return {"id": sid}


@app.post("/v1/responses")
async def new_response(r: Request):
    b = await r.json()
    need(b["id"] in state["chats"] and b["message"]["role"] == "user", "conversation")
    return {"responseId": "r1"}


def _calls(chat: dict) -> list:
    ids = [m["id"] for m in chat["got"].get("open_matters", [])]
    turns = [[("open_matters", {}), ("unfinished_jobs", {})], [("read_matter", {"id": i}) for i in ids] + [("search_register", {"about": "the lift"}), ("read_matter", {"id": "P999999"})]]
    return [{"requestId": f"q{chat['turn']}", "toolCallId": f"c{chat['turn']}-{n}", "name": name, "arguments": given} for n, (name, given) in enumerate(turns[chat["turn"]])] if chat["turn"] < 2 else []


@app.get("/v1/conversations/{sid}/responses/{rid}/status")
def chat_status(sid: str, rid: str):
    calls = _calls(state["chats"][sid])
    return {"status": "requires_action", "requiredActions": calls} if calls else {"status": "completed"}


@app.post("/v1/conversations/{sid}/tool-results")
async def tool_results(sid: str, r: Request):
    b, chat = await r.json(), state["chats"][sid]
    calls = _calls(chat)
    need(r.headers.get("idempotency-key") == b["requestId"] and [c["toolCallId"] for c in calls] == [x["toolCallId"] for x in b["results"]], "every waiting call must be answered once")
    for c, x in zip(calls, b["results"]):
        if x["isError"]:
            chat.setdefault("refused", []).append(c["arguments"])
        else:
            chat["got"][c["name"]] = json.loads(x["output"])
    chat["turn"] += 1
    return {}


@app.get("/v1/conversations/{sid}/responses/{rid}")
def chat_answer(sid: str, rid: str):
    got = state["chats"][sid]["got"]
    plan = [{"id": m["id"], "ask": f"What should the group do about this: {m['matter'].rstrip('.?')}?", "because": f"This matter was {m['stands']}.", "needs": [j["id"] for j in got["unfinished_jobs"]] + ["J424242"]} for m in got["open_matters"]]
    return {"status": "completed", "structuredOutput": {"plan": state["say"]["plan"](plan) if "plan" in state["say"] else plan}}


@app.delete("/v1/conversations/{sid}")
def end_chat(sid: str):
    state["chats"][sid]["gone"] = True
    return {}


def serve(port: int = 0) -> str:
    """Start in the background and return its address."""
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        threading.Event().wait(0.02)
    state["base"] = f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    return state["base"]
