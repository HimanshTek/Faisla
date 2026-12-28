"""A small client for the Sarvam APIs this app uses. All calls run on the server; the key never reaches a browser."""
import base64
import json
import logging
import random
import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

import httpx

from . import config

log = logging.getLogger("faisla")


class SarvamError(Exception):
    """Carries a message that is safe and useful to show a person."""


def _explain(status: int, body: str) -> str:
    if status == 402:
        return "The Sarvam credits for this app have run out."
    if status in (401, 403):
        return "Sarvam rejected the API key. Check SARVAM_API_KEY in .env."
    if status == 429:
        return "Sarvam is busy right now. Wait a minute, then try again."
    if status >= 500:
        return "Sarvam had a problem on its side. Try again in a minute."
    detail = ""
    try:
        detail = (json.loads(body).get("error") or {}).get("message", "")
    except (ValueError, AttributeError):
        pass
    return f"Sarvam could not process this ({status}). {detail[:200]}".strip()


def _words(x) -> set[str]:
    """Every piece of text inside an answer."""
    if isinstance(x, (dict, list)):
        return set().union(*map(_words, x.values() if isinstance(x, dict) else x))
    return {x.strip()} - {"", "..."} if isinstance(x, str) else set()


_sent: dict[str, deque] = defaultdict(deque)
_turn = threading.Lock()


def _pace(kind: str) -> None:
    """Hold a call back while this minute's share for its model is used up."""
    limit = config.PER_MINUTE.get(kind)
    while limit:
        with _turn:
            sent, now = _sent[kind], time.monotonic()
            while sent and sent[0] < now - 60:
                sent.popleft()
            if len(sent) < limit:
                sent.append(now)
                return
            wait = sent[0] + 60 - now
        time.sleep(wait + random.uniform(0.01, 0.3))


class Sarvam:
    def __init__(self, key: str = config.API_KEY, base: str = config.API_BASE):
        self.key = key
        self.http = httpx.Client(base_url=base, timeout=httpx.Timeout(120, connect=15),
                                 headers={"api-subscription-key": key})
        self.plain = httpx.Client(timeout=httpx.Timeout(300, connect=15))  # presigned URLs: no key attached

    @property
    def ready(self) -> bool:
        return bool(self.key)

    def _call(self, method: str, path: str, tries: int = 6, **kw) -> dict:
        if not self.ready:
            raise SarvamError("No Sarvam API key is set. Add SARVAM_API_KEY to .env and restart.")
        for n in range(tries):
            last = n == tries - 1
            _pace((kw.get("json") or {}).get("model") if path.startswith("/v2") else path)
            try:
                r = self.http.request(method, path, **kw)
            except httpx.TransportError:
                if last:
                    raise SarvamError("Could not reach Sarvam. Check the internet connection.") from None
                time.sleep(2 ** n)
                continue
            if r.status_code < 300:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504) and not last:
                try:
                    wait = float(r.headers.get("retry-after", ""))
                except ValueError:
                    wait = 2 ** n
                time.sleep(min(wait, 30) * random.uniform(0.7, 1.5))  # spread out, so calls made together do not collide again
                continue
            raise SarvamError(_explain(r.status_code, r.text))
        raise SarvamError("Sarvam did not answer.")

    # Sarvam 105B -----------------------------------------------------------
    def chat_json(self, system: str, user: str, shape: str, heat: float = 0.1, model: str = config.CHAT_MODEL) -> dict:
        """Ask for JSON in a described shape. JSON mode, not a strict schema: forced into a schema, the model skips
        its working and returns blanks. So the shape is only asked for here, last of all because a shape given first is
        sometimes just copied back unfilled, and callers check every value they use."""
        got = None
        for warmth in (heat, heat + 0.2, heat + 0.4, heat + 0.5):
            choice = self._call("POST", "/v2/chat/completions", json={
                "model": model, "temperature": warmth, "max_tokens": 4096,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": f"{user}\n\nAnswer only with JSON in exactly this shape:\n{shape}"}],
                "response_format": {"type": "json_object"}})["choices"][0]
            text = (choice.get("message") or {}).get("content") or ""
            try:
                new = json.loads(text[text.index("{"):text.rindex("}") + 1])
            except ValueError:
                continue
            if isinstance(new, dict):
                got = new
                if _words(new) - _words(json.loads(shape)):
                    return got  # otherwise the empty form came back, which happens often enough to ask again
        if got is not None:
            return got
        raise SarvamError("Sarvam 105B did not return a usable answer. Try again.")

    # Token Factory: text as numbers, to compare by meaning -------------------
    def embed(self, entries: list[str] = (), question: str = "") -> list[list[float]]:
        """One vector for each entry, then one for the question. They all have length 1, so a dot product compares them."""
        texts = [f"title: none | text: {e}" for e in entries] + ([f"task: search result | query: {question}"] if question else [])
        out = []
        for i in range(0, len(texts), 64):
            got = self._call("POST", "/v2/embeddings", json={"model": config.EMBED_MODEL, "input": texts[i:i + 64]})["data"]
            out += [x["embedding"] for x in sorted(got, key=lambda x: x["index"])]
        return out

    # Sarvam Prism ----------------------------------------------------------
    def decide(self, state: str, questions: dict) -> dict:
        return self._call("POST", "/v2/systemone",
                          json={"model": config.PRISM_MODEL, "state": state, "questions": questions})["answers"]

    # Mayura and Sarvam Translate -------------------------------------------
    def translate(self, text: str, target: str, source: str = "en-IN", second: bool = False) -> str:
        """Mayura first, in its formal mode: the casual modes leave English words in English letters, which is no help
        to someone who reads only their own script. Sarvam Translate covers the other languages, and is the second opinion."""
        if not text.strip() or target == source:
            return text
        if source == "auto":  # Mayura cannot recognise these two, but their letters give them away
            source = "ur-IN" if re.search("[\u0600-\u06ff]", text) else "as-IN" if re.search("[ৰৱ]", text) else "auto"
            if source == target:
                return text
        knows = lambda c: c == "auto" or bool(config.LANGS.get(c, (0, 0, None))[2])
        mayura = knows(target) and knows(source) and not second and len(text) <= 1000
        if source == "auto" and not mayura:  # only Mayura can work out the language by itself
            text, source = self.translate(text[:1000], "en-IN", "auto"), "en-IN"
        return self._call("POST", "/translate", json={
            "input": text, "source_language_code": source, "target_language_code": target, "mode": "formal",
            "numerals_format": "international", "model": "mayura:v1" if mayura else "sarvam-translate:v1"})["translated_text"].strip()

    # Bulbul ----------------------------------------------------------------
    def speak(self, text: str, lang: str, voice: str | None = None) -> bytes:
        r = self._call("POST", "/text-to-speech", json={
            "text": text[:2400], "language_code": lang, "speaker": voice or config.LANGS[lang][2],
            "model": config.TTS_MODEL, "output_audio_codec": "mp3", "enable_preprocessing": True})
        return b"".join(base64.b64decode(a) for a in r["audios"])

    # Dictate ---------------------------------------------------------------
    def dictate(self, path: Path, lang: str, names: list[str], situation: str, output: str = "") -> tuple[str, dict]:
        """Up to 30 seconds of speech into clean text with names spelt our way, and a JSON record of it when asked."""
        data = {"language_code": lang, "context": json.dumps({"text": situation})}
        if names:
            data["vocabulary"] = json.dumps([{"word": n[:64]} for n in names[:200]], ensure_ascii=False)
        if output:
            data["output_rules"] = output
        with open(path, "rb") as f:
            r = self._call("POST", "/v2/dictate", tries=2, files={"file": ("reply.mp3", f.read(), "audio/mpeg")}, data=data)
        text = (r.get("output") or {}).get("text") or ""
        try:
            got = json.loads(text[text.index("{"):text.rindex("}") + 1])
        except ValueError:
            got = {}
        return (r.get("text") or r.get("transcript") or "").strip(), got if isinstance(got, dict) else {}

    # Saaras, whole meetings ------------------------------------------------
    def start_meeting(self, path: Path, speakers: int | None) -> str:
        """No "keyterms" here on purpose. Given the members' names, Saaras wrote them into real recordings where nobody had
        said them: 10 times in 15 minutes of one, 16 in another. Without the hint: none, and every real name still heard."""
        params = {"model": config.STT_MODEL, "mode": "codemix", "language_code": "unknown",
                  "with_diarization": True, "timestamp_granularity": "word"}
        if speakers:
            params["num_speakers"] = max(1, min(20, speakers))
        job = self._call("POST", "/speech-to-text/job/v1", json={"job_parameters": params})["job_id"]
        urls = self._call("POST", "/speech-to-text/job/v1/upload-files",
                          json={"job_id": job, "files": ["meeting.mp3"]})["upload_urls"]
        up = self.plain.put(_url(urls["meeting.mp3"]), content=path.read_bytes(),
                            headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "audio/mpeg"})
        if up.status_code >= 300:
            raise SarvamError("The recording could not be uploaded to Sarvam. Try again.")
        self._call("POST", f"/speech-to-text/job/v1/{job}/start")
        return job

    def finish_meeting(self, job: str, max_wait: int = 3600) -> dict:
        end = time.time() + max_wait
        while time.time() < end:
            s = self._call("GET", f"/speech-to-text/job/v1/{job}/status")
            if s["job_state"] in ("Completed", "Failed"):
                break
            time.sleep(config.POLL_SECONDS)
        else:
            raise SarvamError("Sarvam is taking unusually long with this recording. Try again later.")
        outs = [o["file_name"] for d in s.get("job_details") or [] for o in d.get("outputs") or []]
        if s["job_state"] == "Failed" or not outs:
            why = next((d.get("error_message") for d in s.get("job_details") or [] if d.get("error_message")), "")
            raise SarvamError(f"Sarvam could not transcribe this recording. {why or s.get('error_message') or ''}".strip())
        links = self._call("POST", "/speech-to-text/job/v1/download-files", json={"job_id": job, "files": outs})["download_urls"]
        r = self.plain.get(_url(links[outs[0]]))
        r.raise_for_status()
        return r.json()

    # Content Studio: one voice, many languages -----------------------------
    def start_dub(self, path: Path, spoken: str, targets: list[str]) -> str:
        d = self._call("POST", "/dubbing/jobs", json={
            "src_lang": config.DUBS[spoken], "target_langs": [config.DUBS[t] for t in targets], "export_options": ["audio_vocals", "srt"],
            "voice_cloning": True, "num_speakers": 1, "register": "formal", "job_name": "message"})["data"]
        up = self.plain.put(d["upload_url"], content=path.read_bytes(), headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "audio/mpeg"})
        if up.status_code >= 300:
            raise SarvamError("The recording could not be uploaded to Sarvam. Try again.")
        self._call("POST", f"/dubbing/jobs/{d['job_id']}/start")
        return d["job_id"]

    def finish_dub(self, job: str, targets: list[str], max_wait: int = 900) -> dict[str, tuple[bytes, str]]:
        """language -> (sound, words). The job says "completed" before its files exist, so wait for the files themselves.
        A language that fails is left out."""
        end, ended, got = time.time() + max_wait, 0, {}
        while time.time() < end:
            state = self._call("GET", f"/dubbing/jobs/{job}/live-status")["data"]["status"]
            got = {(e["target_language"], e["export_type"]): e for e in self._call("GET", f"/dubbing/jobs/{job}/export-status")["data"]["exports"] if e["status"] in ("completed", "failed")}
            if state in ("failed", "deleted") or len(got) >= 2 * len(targets):
                break
            ended += state in ("completed", "partial_failure")
            if state == "partial_failure" and ended > 24:  # four minutes on, the missing language is not coming
                break
            time.sleep(config.POLL_SECONDS * 2)
        out = {}
        for t in targets:
            sound, words = got.get((config.DUBS[t], "audio_vocals")), got.get((config.DUBS[t], "srt"))
            if sound and words and sound["status"] == words["status"] == "completed":
                files = [self.plain.get(x["download_url"]).raise_for_status().content for x in (sound, words)]
                lines = files[1].decode("utf-8-sig").splitlines()
                out[t] = files[0], " ".join(l.strip() for l in lines if l.strip() and "-->" not in l and not l.strip().isdigit())
        return out

    # Voice Agents ----------------------------------------------------------
    @property
    def can_talk(self) -> bool:
        return bool(self.ready and all(config.VOICE_AGENT) and config.VOICE_AGENT_KEY)

    def talk_address(self, visitor: str) -> str:
        """The address of one live talk, good for one use. The key stays here: the browser only ever sees this address."""
        org, space, agent = config.VOICE_AGENT
        try:
            r = self.plain.get(f"{config.VOICE_AGENT_URL}/orgs/{org}/workspaces/{space}/apps/{agent}/url", params={"interaction_type": "call"},
                               headers={"X-API-Key": config.VOICE_AGENT_KEY}, timeout=20)
        except httpx.TransportError:
            raise SarvamError("Could not reach Sarvam. Check the internet connection.") from None
        if r.status_code >= 300:
            log.warning("voice agent: %s %s", r.status_code, r.text[:300])
            raise SarvamError("The voice agent could not be reached. Read your letter above, or listen to it." if r.status_code != 429 else _explain(429, ""))
        # Added on the end, the way Sarvam's own kit does it, so the signed part stays exactly as it was.
        url = r.json()["url"]
        return f"{url}{'&' if '?' in url else '?'}user_identifier={visitor}&user_identifier_type=custom&input_sample_rate=16000&output_sample_rate=16000&interaction_type=call"

    # Document AI -----------------------------------------------------------
    def read_document(self, path: Path, name: str, mime: str, lang: str, max_wait: int = 300) -> str:
        with open(path, "rb") as f:
            job = self._call("POST", "/doc-ai/v1/job/parse", tries=1, files={"file": (name, f, mime)},
                             data={"language": lang, "output_format": "md", "content_type": "mixed", "auto_orient": "true"})["job_id"]
        end = time.time() + max_wait
        while time.time() < end:
            st = self._call("GET", f"/doc-ai/v1/job/{job}/status")["status"]
            if st in ("completed", "partially_completed"):
                break
            if st in ("failed", "rejected"):
                raise SarvamError("This page could not be read. Take the photo again in better light.")
            time.sleep(min(config.POLL_SECONDS, 3))
        else:
            raise SarvamError("Reading this page took too long. Try again.")
        res = self._call("GET", f"/doc-ai/v1/job/{job}/results")
        out = []
        for d in res.get("documents") or []:
            for p in d.get("pages") or []:
                out += [b.get("text") or "" for b in sorted(p.get("blocks") or [], key=lambda b: b.get("reading_order") or 0)]
        return "\n".join(t.strip() for t in out if t.strip())


def _url(v) -> str:
    return v if isinstance(v, str) else v["file_url"]
