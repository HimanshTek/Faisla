"""The whole journey, from recording to reply, against tests/fake_sarvam.py. Run: python -X utf8 -m unittest -v"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests import fake_sarvam as fake

TMP = Path(tempfile.mkdtemp())
BASE = fake.serve()
os.environ |= {"VOICE_AGENT_ORG": "org1", "VOICE_AGENT_WORKSPACE": "space1", "VOICE_AGENT_APP": "agent1", "VOICE_AGENT_KEY": "voice-key", "VOICE_AGENT_URL": BASE + "/api/app-runtime", "TALKS_PER_DAY": "2",
               "SARVAM_API_KEY": "test-key", "SARVAM_BASE_URL": BASE, "SARVAM_AGENTS_URL": BASE, "PLANS_PER_DAY": "50", "FAISLA_DATA": str(TMP), "POLL_SECONDS": "0.05", "SARVAM_RATE": "1000",
               "MAX_MINUTES": "4", "MEETINGS_PER_DAY": "500", "VOICE_REPLIES_PER_DAY": "500"}

from fastapi.testclient import TestClient  # noqa: E402

from app import config, login, consent, pipeline, store, words  # noqa: E402
from app.main import app  # noqa: E402
from app.sarvam import SarvamError  # noqa: E402

# These tests delete every group they can see, so they must never run on the real database or with the real key.
if config.DATA.resolve() != TMP.resolve() or config.API_KEY != "test-key":
    raise SystemExit("Stopped: the tests are not using their own folder and key.")

REC = TMP / "rec.webm"
PEOPLE = [{"name": m["name"], "lang": m["lang"], "about": m["about"]} for m in fake.SCRIPT["members"]] + [
    {"name": "Anil", "lang": "hi-IN", "about": ""}, {"name": "Bina", "lang": "hi-IN", "about": ""}, {"name": "Zoya", "lang": "ur-IN", "about": ""}]


def setUpModule():
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=120", "-c:a", "libopus", "-b:a", "24k", str(REC)], check=True)


def tearDownModule():
    pipeline.jobs.shutdown(wait=True)
    pipeline.saying.shutdown(wait=True)
    shutil.rmtree(TMP, ignore_errors=True)


class Base(unittest.TestCase):
    def setUp(self):
        fake.reset()
        self.cm = TestClient(app)
        self.c = self.cm.__enter__()
        self.addCleanup(self.cm.__exit__, None, None, None)
        self.addCleanup(self.leave_nothing)
        self.g = "/api/g/" + self.ok(self.c.post("/api/groups", json={"name": "Shanti Heights", "lang": "hi-IN", "members": PEOPLE}))["token"]

    def leave_nothing(self):
        """Every test ends by deleting its groups through the app, so a leftover file or row fails that test."""
        for g in store.rows("SELECT token FROM groups"):
            self.ok(self.c.delete("/api/g/" + g["token"]))
        left = [f.name for f in TMP.iterdir() if f.suffix == ".mp3" and f.name != "long.mp3" or f.name.startswith("up-")]
        self.assertEqual(left, [])
        for t in ("groups", "members", "meetings", "points", "promises", "updates", "briefs", "summaries", "replies", "asked", "vectors", "messages", "spoken", "changes", "plans"):
            self.assertEqual(store.one(f"SELECT count(*) n FROM {t}")["n"], 0, t)

    def ok(self, r, code=200):
        self.assertEqual(r.status_code, code, r.text)
        return r.json()

    def who(self, name):
        return next(m for m in self.ok(self.c.get(self.g))["members"] if m["name"].startswith(name))

    def upload(self, **extra):
        data = {"title": "December meeting", "held_on": "2026-12-20", "consent": "true", "num_speakers": "4"} | extra
        with open(REC, "rb") as f:
            return self.c.post(self.g + "/meetings", data=data, files={"file": ("meeting", f, "audio/webm")})

    def wait(self, mid, *states):
        for _ in range(400):
            m = self.ok(self.c.get(f"{self.g}/meetings/{mid}"))
            if m["status"] in states:
                return m
            if m["status"] == "error" and "error" not in states:
                self.fail(m["error"])
            time.sleep(0.03)
        self.fail(f"still {m['status']}")

    def register(self):
        r = self.ok(self.c.post(self.g + "/register", data={"held_on": "2026-11-22", "lang": "hi-IN"}, files={"file": ("p.jpg", b"\xff\xd8page", "image/jpeg")}))
        self.wait(r["id"], "review")
        self.ok(self.c.post(f"{self.g}/meetings/{r['id']}/publish"))
        self.wait(r["id"], "ready")
        return r["id"]

    def to_review(self):
        mid = self.ok(self.upload())["id"]
        m = self.wait(mid, "naming")
        picks = {v["voice"]: self.who(fake.SCRIPT["members"][int(v["voice"])]["name"])["id"] for v in m["voices"]}
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/voices", json={"voices": picks}))
        return mid, self.wait(mid, "review")

    def to_ready(self):
        mid, _ = self.to_review()
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        return mid, self.wait(mid, "ready")


class Journey(Base):
    def test_whole_journey(self):
        self.register()
        pending = [p["task"] for p in self.ok(self.c.get(self.g))["promises"]]
        self.assertEqual(len(pending), 2)

        mid = self.ok(self.upload())["id"]
        m = self.wait(mid, "naming")
        self.assertEqual([v["member_id"] is not None for v in m["voices"]], [True, True, True, False])
        self.assertEqual(self.c.get(f"{self.g}/voice/{mid}/0.mp3").headers["content-type"], "audio/mpeg")
        picks = {v["voice"]: self.who(fake.SCRIPT["members"][int(v["voice"])]["name"])["id"] for v in m["voices"]}
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/voices", json={"voices": picks}))
        m = self.wait(mid, "review")
        self.assertEqual([p["status"] for p in m["points"]], ["agreed", "disputed", "open"])
        self.assertIn("18,000", m["points"][0]["quote"][0]["text"])  # quotes are the real transcript lines
        self.assertEqual({(u["task"][:12], u["state"]) for u in m["updates"]}, {("Get the wate", "done"), ("Call an elec", "pending")})

        farida = "/api/m/" + self.who("Farida")["token"]
        self.assertEqual(self.ok(self.c.get(farida))["meetings"], [])  # nothing is shared before the organiser checks it
        self.assertEqual(self.c.get(f"{farida}/clip/point/{m['points'][0]['id']}.mp3").status_code, 404)

        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        self.wait(mid, "ready")
        page = self.ok(self.c.get(farida))
        self.assertIn("Farida", page["meetings"][0]["brief"]["text"])
        self.assertIn("two more quotes", page["jobs"][0]["task"])
        self.assertGreater(len(self.c.get(f"{farida}/brief/{mid}.mp3").content), 1000)
        self.assertGreater(len(self.c.get(f"{farida}/clip/point/{m['points'][0]['id']}.mp3").content), 1000)

        tamil = self.ok(self.c.get("/api/m/" + self.who("Raman")["token"]))
        self.assertIn("லிஃப்ட்", tamil["meetings"][0]["points"][0]["title"])
        urdu = self.ok(self.c.get("/api/m/" + self.who("Zoya")["token"]))
        self.assertFalse(urdu["meetings"][0]["brief"]["audio"])  # Bulbul does not speak Urdu: text only
        shared = store.rows("SELECT * FROM briefs WHERE meeting_id=? AND member_id IS NULL AND lang='hi-IN'", mid)
        self.assertEqual(len(shared), 1)  # Anil and Bina have nothing personal, so one note serves both

    def test_spoken_reply_marks_job_done(self):
        mid, m = self.to_ready()
        meena = "/api/m/" + self.who("Meena")["token"]
        job = self.ok(self.c.get(meena))["jobs"][0]
        fake.state["say"]["intent"] = {"choice": "done", "probabilities": {"done": .95, "not_yet": .03, "cannot": .01, "other": .01}}
        with open(REC, "rb") as f:
            r = self.ok(self.c.post(meena + "/reply", data={"kind": "promise", "item": job["id"]}, files={"file": ("r", f, "audio/webm")}))
        self.assertEqual((r["intent"], r["settled"]), ("done", True))
        p = next(p for p in self.ok(self.c.get(self.g))["promises"] if p["id"] == job["id"])
        self.assertEqual((p["status"], p["last_word"]["intent"]), ("done", "done"))
        self.assertEqual(list(TMP.glob("up-*")), [])  # reply recordings are not kept

    def test_unsure_reply_asks_and_never_changes_the_decision(self):
        mid, m = self.to_ready()
        suresh, pid = "/api/m/" + self.who("Suresh")["token"], m["points"][0]["id"]
        fake.state["say"]["intent"] = {"choice": "disagree", "probabilities": {"accept": .3, "disagree": .5, "question": .1, "other": .1}}
        with open(REC, "rb") as f:
            r = self.ok(self.c.post(suresh + "/reply", data={"kind": "point", "item": pid}, files={"file": ("r", f, "audio/webm")}))
        self.assertFalse(r["settled"])
        first = lambda: self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]
        self.assertEqual(first()["signs"], [])
        self.ok(self.c.post(f"{suresh}/reply/{r['id']}/confirm", json={"intent": "disagree"}))
        self.assertEqual((first()["signs"][0]["name"], first()["signs"][0]["intent"]), ("Suresh Gowda", "disagree"))
        self.assertEqual(first()["status"], "agreed")

    def test_an_answer_is_signed_with_the_voice(self):
        mid, m = self.to_ready()
        suresh, farida, pid = "/api/m/" + self.who("Suresh")["token"], "/api/m/" + self.who("Farida")["token"], m["points"][0]["id"]
        point = lambda: self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]
        mine = lambda link: next(p for x in self.ok(self.c.get(link))["meetings"] for p in x["points"] if p["id"] == pid)
        def say(link, intent):
            fake.state["say"]["intent"] = {"choice": intent, "probabilities": {k: .91 if k == intent else .03 for k in ("accept", "disagree", "question", "other")}}
            with open(REC, "rb") as f:
                return self.ok(self.c.post(link + "/reply", data={"kind": "point", "item": pid}, files={"file": ("r", f, "audio/webm")}))["id"]
        everyone = len(self.ok(self.c.get(self.g))["members"])
        self.assertEqual((point()["tally"], mine(suresh)["mine"]), ({"yes": 0, "pencil": 0, "no": 0, "ask": 0, "left": everyone}, None))
        rid = say(suresh, "accept")
        s = point()["signs"][0]
        self.assertEqual((s["name"], s["intent"], s["voice"], s["old"]), ("Suresh Gowda", "accept", True, False))
        self.assertTrue(10 < len(s["shape"]) <= 72 and max(s["shape"]) == 99 and min(s["shape"]) >= 0)
        # The organiser can hear it, and so can the person who said it. Nobody else can.
        whole = self.c.get(f"{self.g}/sign/{rid}.mp3")
        self.assertEqual((whole.status_code, whole.headers["content-type"]), (200, "audio/mpeg"))
        self.assertEqual(self.c.get(f"{suresh}/sign/{rid}.mp3").content, whole.content)
        self.assertEqual(self.c.get(f"{farida}/sign/{rid}.mp3").status_code, 404)
        self.assertNotIn("signs", mine(farida))
        piece = self.c.get(f"{self.g}/sign/{rid}.mp3", headers={"Range": "bytes=0-1"})
        self.assertEqual((piece.status_code, piece.content, piece.headers["content-range"]), (206, whole.content[:2], f"bytes 0-1/{len(whole.content)}"))
        self.assertEqual(self.c.get(f"{self.g}/sign/{rid}.mp3", headers={"Range": f"bytes={len(whole.content)}-"}).status_code, 416)
        # A new answer replaces the old one, and the old voice is gone.
        new = say(suresh, "disagree")
        self.assertEqual((point()["tally"], self.c.get(f"{self.g}/sign/{rid}.mp3").status_code), ({"yes": 0, "pencil": 0, "no": 1, "ask": 0, "left": everyone - 1}, 404))
        self.assertEqual(point()["status"], "agreed")  # an answer never moves the stamp
        # If the organiser changes the decision, this was an answer to other words, and the person is asked again.
        self.ok(self.c.patch(f"{self.g}/points/{pid}", json={"title": "Repair the lift for up to ₹20,000"}))
        self.assertEqual((point()["signs"][0]["old"], point()["tally"]["left"], mine(suresh)["mine"]["old"]), (True, everyone, True))
        # Taking it back removes the words and the voice.
        self.ok(self.c.delete(f"{suresh}/sign/{pid}"))
        self.assertEqual((point()["signs"], mine(suresh)["mine"], self.c.get(f"{self.g}/sign/{new}.mp3").status_code), ([], None, 404))
        self.assertEqual(store.one("SELECT count(*) n FROM replies")["n"], 0)

    def test_a_question_reaches_the_organiser(self):
        """"I have a question" is saved at once. What the question is comes after it, and the first page of the register shows it until it is answered."""
        mid, m = self.to_ready()
        link, pid = "/api/m/" + self.who("Suresh")["token"], m["points"][0]["id"]
        tap = lambda **more: self.ok(self.c.post(link + "/reply", data={"kind": "point", "item": pid} | more))
        asking = lambda: self.ok(self.c.get(self.g))["asking"]
        self.assertEqual(asking(), [])
        tap(intent="question")
        self.assertEqual([(x["name"], x["said"], x["meeting_id"], x["point_id"]) for x in asking()], [("Suresh Gowda", "", mid, pid)])
        fake.state["say"]["answer"] = {"english": "How much is it for each house?"}
        tap(intent="question", text="ಪ್ರತಿ ಮನೆಗೆ ಎಷ್ಟು?")
        self.assertEqual([x["said"] for x in asking()], ["How much is it for each house?"])
        s = self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]["signs"][0]
        self.assertEqual((s["intent"], s["words"]), ("question", "ಪ್ರತಿ ಮನೆಗೆ ಎಷ್ಟು?"))
        # Someone whose letters are in English may still ask in Tamil. The organiser reads what it means.
        with mock.patch.dict(fake.state["say"], {"answer": {"english": "Is it every month?"}}):
            self.assertEqual(pipeline.answer_in_english("மாதமா?", "en-IN", "The lift"), "Is it every month?")
            self.assertEqual(pipeline.answer_in_english("Every month?", "en-IN", "The lift"), "Every month?")
            self.assertEqual((pipeline.answer_in_english("??", "kn-IN", "The lift"), pipeline.translate_many(["??"], "hi-IN")), ("??", {"??": "??"}))  # no words, so none are made up
        tap(intent="accept")
        self.assertEqual(asking(), [])

    def test_a_site_that_forgets_says_so_on_a_dead_link(self):
        for forgets, words in ((True, "This free site deletes groups when it restarts."), (False, None)):
            with mock.patch.object(config, "FORGETS", forgets):
                r = self.c.get("/api/m/" + "A" * 22)
                self.assertEqual((r.status_code, words in r.text if words else "free site" in r.text), (404, bool(words)))

    def test_the_question_is_read_out_before_the_answer(self):
        mid, m = self.to_ready()
        suresh, pid = "/api/m/" + self.who("Suresh")["token"], m["points"][0]["id"]
        a = self.c.get(f"{suresh}/ask/{pid}.mp3")
        self.assertEqual((a.status_code, a.headers["content-type"]), (200, "audio/mpeg"))
        kept = store.one("SELECT * FROM asked WHERE point_id=?", pid)
        self.assertEqual((kept["lang"], bytes(kept["voice"])), ("kn-IN", a.content))
        self.assertTrue(pipeline.in_script(kept["source"], "kn-IN", 0.4) and kept["source"].endswith(pipeline.phrases("kn-IN")[pipeline.ASKS[m["points"][0]["status"]]]), kept["source"])  # the matter and the question, both in Kannada
        self.assertEqual(self.c.get("/api/m/" + self.who("Zoya")["token"] + f"/ask/{pid}.mp3").status_code, 404)  # Bulbul has no Urdu voice

    def test_a_yes_can_say_what_it_is_for(self):
        """After a yes, the person is asked what they said yes to. Until their words fit, the yes is in pencil and does not count."""
        mid, m = self.to_ready()
        link, pid = "/api/m/" + self.who("Suresh")["token"], m["points"][0]["id"]
        sign = lambda: self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]["signs"][0]
        back = lambda text: self.c.post(f"{link}/sign/{pid}/back", data={"text": text})
        tap = lambda **more: self.ok(self.c.post(link + "/reply", data={"kind": "point", "item": pid, "intent": "accept"} | more))
        tally = lambda: self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]["tally"]
        slip = lambda kind: fake.state["say"].update(grasp={"type": "noul", "noul": 0.1 if kind else 0.9}, slip={"type": "choice", "choice": kind or "knows", "confidence": 0.9, "probabilities": {kind or "knows": 0.9}})
        talk_to = lambda: [(x["name"], x["why"], x["said"]) for x in self.ok(self.c.get(self.g))["asking"]]
        self.assertEqual(back("The lift").status_code, 409)  # there is no yes to explain yet
        tap()
        self.assertEqual((sign()["voice"], sign()["here"], sign()["counts"]), (False, False, "pencil"))
        self.assertEqual((tally()["yes"], tally()["pencil"]), (0, 1))
        self.assertEqual(back(" ").status_code, 422)
        self.assertTrue(self.ok(back("The lift will be repaired"))["ok"])
        self.assertEqual((sign()["back_words"], sign()["counts"], tally()["yes"], tally()["pencil"], talk_to()), ("The lift will be repaired", "yes", 1, 0, []))
        # What is different is named, to them and to the organiser. "I just said yes" is not another matter, only not enough.
        slip("matter")
        self.assertEqual(self.ok(back("The garden")), {"heard": "The garden", "ok": False, "slip": "matter"})
        self.assertEqual((sign()["back_words"], sign()["counts"], tally()["yes"], talk_to()), ("The garden", "mixed", 0, [("Suresh Gowda", "mixed", "[en] The garden")]))
        slip("vague")
        self.ok(back("I just said yes"))
        self.assertEqual((sign()["counts"], talk_to()), ("pencil", []))
        # Someone without a phone answers on the organiser's. The record says so, and a new answer starts afresh.
        tap(here="true")
        self.assertEqual((sign()["here"], sign()["back_words"], sign()["counts"]), (True, "", "pencil"))
        with open(REC, "rb") as f:
            fake.state["say"] |= {"reply": "लिफ़्ट ठीक होगी", "answer": {"english": "The lift will be repaired"}, "grasp": {"type": "noul", "noul": 0.9}}
            self.assertEqual(self.ok(self.c.post(f"{link}/sign/{pid}/back", files={"file": ("r", f, "audio/webm")})), {"heard": "लिफ़्ट ठीक होगी", "ok": True, "slip": ""})
        self.assertEqual(sign()["back"], "The lift will be repaired")

    def test_a_yes_that_names_the_matter_is_enough(self):
        """Nobody is asked twice: "Yes, repair the lift" is in ink at once, a bare "yes" is not. A no never has to be explained."""
        mid, m = self.to_ready()
        link, pid = "/api/m/" + self.who("Suresh")["token"], m["points"][0]["id"]
        say = lambda intent, text, slip="": fake.state["say"].update(answer={"english": text}, grasp={"type": "noul", "noul": 0.1 if slip else 0.9},
                slip={"type": "choice", "choice": slip or "knows", "confidence": 0.9, "probabilities": {slip or "knows": 0.9}}) or self.ok(self.c.post(link + "/reply", data={"kind": "point", "item": pid, "intent": intent, "text": text}))
        see = lambda: (lambda p: (p["signs"][0]["counts"], p["tally"]))(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0])
        people = len(self.ok(self.c.get(self.g))["members"])
        for intent, text, slip, counts in (("accept", "Yes, repair the lift", "", "yes"), ("accept", "Yes", "vague", "pencil"), ("disagree", "No", "vague", "no")):
            say(intent, text, slip)
            self.assertEqual(see(), (counts, {k: int(k == counts) for k in ("yes", "pencil", "no", "ask")} | {"left": people - 1}))
        # Prism once let ₹80,000 pass for ₹18,000, so a figure the decision does not have keeps a yes in pencil whatever Prism says.
        lift = {"title": "Repair the lift for up to ₹18,000", "detail": "Two quotes first"}
        self.assertEqual([consent.other_amount(lift, w) for w in ("लिफ्ट के लिए ₹80,000", "Repair it for ₹18,000, 2 quotes", "Repair the lift")], [True, False, False])
        # If Prism cannot be reached, the yes is still saved. It waits in pencil.
        with mock.patch("app.consent.explained", side_effect=SarvamError("The line is busy.")):
            say("accept", "Yes, repair the lift")
        self.assertEqual(see()[0], "pencil")

    def test_a_no_after_the_meeting_comes_up_at_the_next_one(self):
        mid, m = self.to_ready()
        for p in self.ok(self.c.get(self.g))["promises"]:
            self.ok(self.c.patch(f"{self.g}/promises/{p['id']}", json={"status": "done"}))
        self.assertEqual(self.c.post(self.g + "/agenda").status_code, 409)
        point = next(p for p in m["points"] if p["status"] == "agreed")
        say = lambda who, intent: self.ok(self.c.post(f"/api/m/{self.who(who)['token']}/reply", data={"kind": "point", "item": point["id"], "intent": intent}))
        say("Farida", "disagree"), say("Suresh", "accept")
        self.assertEqual(self.ok(self.c.get(self.g))["contested"], 1)
        text = self.ok(self.c.post(self.g + "/agenda"))["text"]
        self.assertTrue("To talk about again: " + point["title"] in text and "Farida Shaikh said no to it" in text and "Suresh" not in text, text)
        self.assertEqual(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]["status"], "agreed")  # the stamp keeps saying how it ended in the room
        say("Farida", "accept")
        self.assertEqual(self.ok(self.c.get(self.g))["contested"], 0)

    def test_reminder_and_agenda(self):
        self.to_ready()
        p = self.ok(self.c.get(self.g))["promises"][0]
        r = self.ok(self.c.post(f"{self.g}/promises/{p['id']}/remind", headers={"x-forwarded-proto": "https", "host": "faisla.example"}))
        self.assertIn("https://faisla.example/m/" + self.who("Farida")["token"], r["text"])
        a = self.ok(self.c.post(self.g + "/agenda"))
        self.assertTrue(a["audio"].startswith("data:audio/mpeg;base64,"))
        for p in self.ok(self.c.get(self.g))["promises"]:
            self.ok(self.c.patch(f"{self.g}/promises/{p['id']}", json={"status": "done"}))
        self.assertEqual(self.c.post(self.g + "/agenda").status_code, 409)


class Trust(Base):
    def test_model_cannot_invent_proof_or_people(self):
        fake.state["say"]["meeting_record"] = {
            "points": [{"title": "Made up", "detail": "", "start_line": 900, "end_line": 901, "revises": 0},
                       {"title": "Repair the lift for ₹99,000", "detail": "", "start_line": 6, "end_line": 9, "revises": 0}],
            "promises": [{"owner": "unknown", "task": "Do something", "due": "soon", "due_date": "1999-01-01", "start_line": 9, "end_line": 9}],
            "old_promises": [{"id": 424242, "state": "done", "start_line": 1, "end_line": 1}]}
        _, m = self.to_review()
        self.assertEqual([p["title"] for p in m["points"]], ["Repair the lift for ₹99,000"])
        self.assertEqual(m["points"][0]["check"], "number")
        self.assertEqual((m["promises"][0]["member_id"], m["promises"][0]["due_date"]), (None, ""))
        self.assertEqual(m["updates"], [])

    def test_note_with_a_wrong_number_is_replaced(self):
        fake.state["say"]["spoken_note"] = {"note": "Hello. The lift will cost 81,000 rupees."}
        mid, _ = self.to_ready()
        for b in store.rows("SELECT * FROM briefs WHERE meeting_id=?", mid):
            self.assertNotIn("81,000", b["english"])
            self.assertIn("18,000", b["english"])

    def test_a_yes_from_someone_who_did_not_follow_is_no_yes(self):
        """"I did not understand", said one neighbour, "everyone has agreed", said the chair, and the matter used to be stamped Agreed."""
        lost = {"type": "choice", "choice": "lost", "confidence": 0.9, "probabilities": {"yes": 0.02, "no": 0.02, "lost": 0.94, "silent": 0.02}}
        fake.state["say"]["stand1"] = lost
        mid, m = self.to_ready()
        point = lambda: self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]
        p = point()
        self.assertEqual((p["status"], p["check"], len(p["lost"])), ("open", "", 1))
        name, row = p["lost"][0]["who"], store.one("SELECT * FROM meetings WHERE id=?", mid)
        mine = lambda who: next(x for y in self.ok(self.c.get("/api/m/" + self.who(who)["token"]))["meetings"] for x in y["points"] if x["id"] == p["id"])
        self.assertEqual((mine(name)["missed"], {mine(x["name"])["missed"] for x in self.ok(self.c.get(self.g))["members"] if x["name"] != name}), ("you", {"some"}))
        self.assertFalse({"check", "lost"} & set(mine(name)))  # who else was lost, and in which words, is the organiser's to see
        # No letter and no summary may say that it was decided, or that it was left for later.
        self.assertIn("NOT settled yet, because one person or more in the meeting said they did not understand it: " + p["title"], pipeline.facts(row, None))
        self.assertIn("NOT settled yet", pipeline.summary_facts(row))
        self.assertIn("This is not settled yet, because one person or more did not understand it: " + p["title"], pipeline.plain_brief(row, None, "en-IN"))
        # A bare yes from the person who did not follow is not enough. Once they have said what it is for it counts, and still does when the organiser then stamps the same words Agreed.
        self.ok(self.c.post(f"/api/m/{self.who(name)['token']}/reply", data={"kind": "point", "item": p["id"], "intent": "accept"}))
        self.assertEqual((point()["tally"]["yes"], point()["tally"]["pencil"]), (0, 1))
        self.ok(self.c.post(f"/api/m/{self.who(name)['token']}/sign/{p['id']}/back", data={"text": p["title"]}))
        self.ok(self.c.patch(f"{self.g}/points/{p['id']}", json={"status": "agreed"}))
        p = point()
        self.assertEqual((p["status"], p["lost"], p["signs"][0]["old"], p["tally"]["yes"]), ("agreed", [], False, 1))

    def test_a_letter_never_says_the_whole_group_was_lost(self):
        """One neighbour had not understood, and a summary said "the group did not understand". Nobody is named either: the letter goes to the whole street."""
        lost = {"type": "choice", "choice": "lost", "confidence": 0.9, "probabilities": {"yes": 0.02, "no": 0.02, "lost": 0.94, "silent": 0.02}}
        everyone = {"type": "choice", "choice": "all", "confidence": 0.9, "probabilities": {"some": 0.05, "all": 0.9, "unsaid": 0.05}}
        fake.state["say"] |= {"stand1": lost, "l0": everyone}
        mid, m = self.to_ready()
        row, p = store.one("SELECT * FROM meetings WHERE id=?", mid), m["points"][0]
        self.assertTrue(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["summary"].count("one person or more did not understand it: " + p["title"]))
        for b in store.rows("SELECT * FROM briefs WHERE meeting_id=?", mid):
            self.assertIn("one person or more did not understand it: " + p["title"], b["english"])
        detail = store.one("SELECT detail FROM points WHERE id=?", p["id"])["detail"]
        self.assertTrue(detail and detail not in pipeline.facts(row, None))

    def test_a_letter_that_mixes_up_two_matters_is_not_sent(self):
        """One sent somebody to fetch "a quote for ₹300", when the ₹300 belonged to another matter. Then the plain letter goes out, made of the record's own entries."""
        mid, _ = self.to_ready()
        self.assertFalse(store.one("SELECT 1 FROM briefs WHERE meeting_id=? AND english LIKE '%This was decided:%'", mid))
        fake.state["say"]["mistake"] = {"type": "noul", "noul": 0.6}
        mid, _ = self.to_ready()
        for b in store.rows("SELECT * FROM briefs WHERE meeting_id=?", mid):
            self.assertIn("This was decided:", b["english"])

    def test_better_words_do_not_make_anybody_understand(self):
        """Only the organiser's own stamp settles a matter that somebody did not follow. New words alone leave the warning, and ask everyone again."""
        fake.state["say"]["stand1"] = {"type": "choice", "choice": "lost", "confidence": 0.9, "probabilities": {"yes": 0.02, "no": 0.02, "lost": 0.94, "silent": 0.02}}
        mid, m = self.to_ready()
        point = lambda: self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]
        pid = m["points"][0]["id"]
        self.ok(self.c.post(f"/api/m/{self.who('Suresh')['token']}/reply", data={"kind": "point", "item": pid, "intent": "accept"}))
        self.ok(self.c.patch(f"{self.g}/points/{pid}", json={"title": "Repair the lift for up to ₹18,000 this week"}))
        self.assertEqual((len(point()["lost"]), point()["status"], point()["signs"][0]["old"]), (1, "open", True))
        self.ok(self.c.patch(f"{self.g}/points/{pid}", json={"status": "disputed"}))
        self.assertEqual((point()["lost"], point()["status"]), ([], "disputed"))

    def test_not_understanding_another_matter_changes_nothing(self):
        fake.state["say"] |= {"stand1": {"type": "choice", "choice": "lost", "confidence": 0.9, "probabilities": {"yes": 0.02, "no": 0.02, "lost": 0.94, "silent": 0.02}},
                              "at0": {"type": "choice", "choice": "other", "confidence": 0.9, "probabilities": {"other": 0.9}}}
        _, m = self.to_review()
        self.assertEqual((m["points"][0]["status"], m["points"][0]["lost"]), ("agreed", []))

    def test_an_argument_is_never_dropped_in_silence(self):
        """One question out of two called a plain argument over a gate "nothing to settle", in 9 readings of 27, and it left the record without a word."""
        sure = lambda matter, act: {"kind": {"type": "choice", "choice": "matter", "confidence": 0.9, "probabilities": {"matter": matter, "story": 1 - matter, "own": 0, "absent": 0}}, "act": {"type": "noul", "noul": act}}
        fake.state["say"] |= sure(0.94, 0.05)
        _, m = self.to_review()
        self.assertIn("disputed", [p["status"] for p in m["points"]])
        fake.state["say"] |= sure(0.5, 0.05)  # unsure on both counts: chat
        _, m = self.to_review()
        self.assertEqual(m["points"], [])

    def test_a_garbled_reading_is_mended(self):
        """Sarvam 105B wrote "start_summary": 6 for "start_line": 6, and "a night watch003 watchman"."""
        self.assertEqual(pipeline._range({"start_summary": 6, "end_line": 8}, 16, 1, 16), (6, 8))
        self.assertEqual(pipeline._range({"start_date": "2026-12-30", "end_line": 9}, 16, 1, 16), (9, 9))
        self.assertIsNone(pipeline._range({"title": "No lines at all"}, 16, 1, 16))
        lines = [{"t": "Block12 needs a watchman, from COVID19 days"}]
        for text, want in (("Hire a night watch003 watchman from January", "Hire a night watchman from January"), ("A night watch00:00 watchman.", "A night watchman."), ("Block12 pays ₹300 by 10pm", "Block12 pays ₹300 by 10pm"),
                           ("The gate005x is shut", ""), ("Pay ₹1,000 in 2027", "Pay ₹1,000 in 2027")):
            self.assertEqual(pipeline._mended(text, lines), want)

    def test_a_summary_never_reads_like_an_order(self):
        fake.state["say"]["tone"] = {"type": "choice", "choice": "ordered", "confidence": 0.9, "probabilities": {"reported": 0.1, "ordered": 0.9}}
        mid, m = self.to_ready()
        self.assertTrue(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["summary"].startswith("This was decided: "))

    def test_unclear_yes_is_shown_as_unclear(self):
        fake.state["say"]["accepted"] = {"type": "noul", "noul": 0.2}
        mid, m = self.to_ready()
        self.assertFalse(m["promises"][0]["accepted"])
        self.assertIn("did not clearly agree", pipeline.facts(store.one("SELECT * FROM meetings WHERE id=?", mid),
                                                              store.one("SELECT * FROM members WHERE id=?", self.who("Farida")["id"])))

    def test_talk_is_not_put_on_the_record(self):
        """Real recordings are mostly chat. A ghost story is not a decision, and a joke is not a job."""
        fake.state["say"] |= {
            "kind": {"type": "choice", "choice": "story", "confidence": 0.9, "probabilities": {"matter": 0.05, "story": 0.9, "own": 0.03, "absent": 0.02}},
            "shown": {"type": "choice", "choice": "chat", "confidence": 0.9, "probabilities": {"promised": 0.05, "asked": 0.02, "done": 0.02, "chat": 0.9, "absent": 0.01}}}
        _, m = self.to_review()
        self.assertEqual((m["points"], m["promises"]), ([], []))

    def test_names_nobody_said_are_left_blank(self):
        """Both questions must point at the same pair. Here three voices each claim a name, but only one name points back."""
        sure = lambda pick: {"type": "choice", "choice": pick, "confidence": 0.9, "probabilities": {pick: 0.95, "unknown": 0.05}}
        fake.state["say"] |= {f"voice{v}": sure(f"n{v}" if v < 3 else "unknown") for v in range(4)}
        fake.state["say"] |= {f"name{i}": sure({0: "v0", 1: "v2"}.get(i, "unknown")) for i in range(len(PEOPLE))}
        mid = self.ok(self.upload())["id"]
        got = {x["voice"]: x["member_id"] for x in self.wait(mid, "naming")["voices"]}
        self.assertEqual([v for v, who in got.items() if who], ["0"])

    def test_a_repeated_matter_is_one_matter(self):
        self.assertTrue(pipeline._same("Visit the highway McDonald's in Jaipur this Saturday", "Visit highway McDonald's in Jaipur this Saturday"))
        self.assertFalse(pipeline._same("Repair the lift for up to ₹18,000", "Repair the water tank for up to ₹12,000"))
        self.assertEqual([pipeline.HOW_IT_WENT.sub("", s) for s in ("Argue over who pays for petrol", "Discuss the new gate timings", "Decorate the hall")],
                         ["who pays for petrol", "new gate timings", "Decorate the hall"])

    def test_a_late_objection_is_seen(self):
        """People answer in half-second turns, so the lines shown to the judge reach 20 seconds on, not just five lines."""
        lines = [{"v": "0", "s": i * 1.0, "e": i + 0.9, "t": f"line {i + 1}"} for i in range(40)]
        seen = pipeline._around({"first": 4, "last": 5}, lines, lambda l: "A")
        self.assertIn("line 20", seen)
        self.assertNotIn("line 30", seen)

    def test_a_disputed_clip_holds_the_objection(self):
        """One reading in four pointed only at the proposal, so the Disputed stamp played nobody disagreeing."""
        full = fake._record("", "")
        at = full["points"][1]["start_line"]
        short = full | {"points": [p | ({"end_line": at} if p is full["points"][1] else {}) for p in full["points"]]}
        fake.state["say"]["meeting_record"] = short
        mid, m = self.to_review()
        fight = m["points"][1]
        self.assertEqual(fight["status"], "disputed")
        self.assertIn("don't agree", " ".join(l["text"] for l in fight["quote"]))
        # The other stamps are left as the readings had them, until the organiser says that one was disputed too.
        lift = m["points"][0]
        self.assertNotIn("don't agree", " ".join(l["text"] for l in lift["quote"]))
        fake.state["say"]["objection"] = {"type": "choice", "choice": f"l{at + 2}", "confidence": 0.9, "probabilities": {f"l{at + 2}": 0.95, "none": 0.05}}
        self.ok(self.c.patch(f"{self.g}/points/{lift['id']}", json={"status": "disputed"}))
        lift = next(p for p in self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"] if p["id"] == lift["id"])
        self.assertIn("don't agree", " ".join(l["text"] for l in lift["quote"]))

    def test_an_objection_is_never_cut_off_the_end(self):
        """A clip stops after 45 seconds. A long one loses what came after the objection, then what came before it."""
        lines = [{"v": "0", "s": i * 10.0, "e": i * 10 + 9.0, "t": f"line {i + 1}"} for i in range(12)]
        for no, clip in ((3, (1, 4)), (8, (5, 8)), (12, (9, 12))):
            fake.state["say"]["objection"] = {"type": "choice", "choice": f"l{no}", "confidence": 0.9, "probabilities": {f"l{no}": 0.9, "none": 0.1}}
            self.assertEqual(pipeline.with_objection({"title": "Paint the hall", "first": 1, "last": 10}, lines, lambda l: "A"), clip)
        fake.state["say"]["objection"] = {"type": "choice", "choice": "none", "confidence": 0.9, "probabilities": {"none": 1.0}}
        self.assertEqual(pipeline.with_objection({"title": "Paint the hall", "first": 2, "last": 3}, lines, lambda l: "A"), (2, 3))
        lines[1]["e"] = 45.0  # someone talking over the next speaker, and finishing later
        self.assertEqual(pipeline.ends(lines, 1, 3), 45.0)

    def test_numbers_match_across_scripts(self):
        self.assertEqual(pipeline.numbers("₹18,000 और २,५०० by 5 January"), {"18000", "2500", "5"})
        self.assertEqual(pipeline.numbers("௧௮,௦௦௦ ೩೦೦೦ 12.50 7.00"), {"18000", "3000", "12.50", "7"})

    def test_a_day_of_the_week_stays_the_same_day(self):
        """A Tamil summary once said Tuesday for "by Wednesday", with the right date beside it."""
        self.assertEqual(pipeline.days("Call the plumber by Wednesday"), {2})
        for wednesday in ("बुधवार तक", "বুধবারের মধ্যে", "બુધવાર સુધીમાં", "ಬುಧವಾರದೊಳಗೆ", "ബുധനാഴ്ചയ്ക്കുള്ളിൽ", "ବୁଧବାର ସୁଦ୍ଧା", "ਬੁੱਧਵਾਰ ਤੱਕ", "புதன்கிழமைக்குள்", "బుధవారం లోపు", "بدھ تک"):
            self.assertEqual(pipeline.days(wednesday), {2}, wednesday)
        self.assertEqual(pipeline.days("செவ்வாய்க்கிழமைக்குள்"), {1})
        self.assertEqual(pipeline.days("The sun was out, a silver சனி ring, गुरु जी, he sat down"), set())  # words that only look like days
        f = "The plumber comes on Wednesday to look at the tank."
        self.assertTrue(pipeline.sound("प्लंबर बुधवार को टंकी देखने के लिए आएगा, यह बैठक में तय हुआ है।", f, "hi-IN"))
        self.assertFalse(pipeline.sound("प्लंबर मंगलवार को टंकी देखने के लिए आएगा, यह बैठक में तय हुआ है।", f, "hi-IN"))

    def test_a_letter_calls_people_by_their_names(self):
        names = {"Arun": "अरुण", "Nasreen": "नसरीन"}
        self.assertTrue(pipeline.names_kept("अरुणने दर आणले.", "Arun got the rates.", names))
        self.assertFalse(pipeline.names_kept("अर्जुन दर लाएंगे।", "Arun will get the rates.", names))
        self.assertTrue(pipeline.names_kept("टंकी ठीक होगी।", "The tank will be repaired.", names))  # nobody is spoken of

    def test_jobs_read_as_headings(self):
        self.assertEqual(pipeline.heading("ग्रुप में हिसाब साझा करने के लिए"), "ग्रुप में हिसाब साझा करना")
        self.assertEqual(pipeline.heading("आगंतुकों के लिए"), "आगंतुकों के लिए")  # "for visitors" is whole as it is

    def test_letters_are_respectful(self):
        self.assertTrue(pipeline.polite("मीना जी, आपने हिसाब भेजने को कहा।", "hi-IN"))
        self.assertFalse(pipeline.polite("मीना, तुमने हिसाब भेजने को कहा।", "hi-IN"))
        self.assertFalse(pipeline.polite("मीना, तू अकाउंट्स शेअर कर.", "mr-IN"))
        self.assertFalse(pipeline.polite("இது உன்னுடைய சொந்த நகல்", "ta-IN"))  # the ending is joined on
        self.assertTrue(pipeline.polite("ఆ పంప్ నీరు నిన్న ఆగింది", "te-IN"))  # "water" and "yesterday" only look like "you"
        f = "The lift will be repaired."
        self.assertTrue(pipeline.sound("শান্তি হাইটসের সবাইকে নমস্কার। লিফট মেরামত করা হবে বলে ঠিক হয়েছে।", f, "bn-IN"))
        self.assertFalse(pipeline.sound("শান্তHeights-এর সবাইকে নমস্কার। লিফট মেরামত করা হবে বলে ঠিক হয়েছে।", f, "bn-IN"))

    def test_shared_letters_greet_nobody_by_name(self):
        fake.state["say"]["to"] = {"type": "noul", "noul": 0.97}  # every letter seems to greet one named person
        mid, _ = self.to_ready()
        shared = store.one("SELECT * FROM briefs WHERE meeting_id=? AND member_id IS NULL AND lang='hi-IN'", mid)
        self.assertTrue(shared["english"].startswith("This was decided"), shared["english"])  # so the plain one is sent instead

    def test_the_summary_follows_the_record(self):
        mid, m = self.to_ready()
        self.assertIn("Farida Shaikh agreed to this, Get two more quotes", m["summary"])  # written with the letters, in each member's language
        raman = "/api/m/" + self.who("Raman")["token"]
        self.assertIn("தமிழ்", self.ok(self.c.get(raman))["meetings"][0]["summary"])
        bengali = f"{self.g}/meetings/{mid}/summary?lang=bn-IN"
        self.assertIsNone(self.ok(self.c.get(f"{self.g}/meetings/{mid}?lang=bn-IN"))["summary"])
        first = self.ok(self.c.post(bengali))["text"]
        asked = len(fake.state["calls"])
        self.assertEqual(self.ok(self.c.post(bengali))["text"], first)  # written once, then kept
        self.assertEqual(len(fake.state["calls"]), asked)
        self.ok(self.c.patch(f"{self.g}/points/{m['points'][1]['id']}", json={"status": "agreed"}))
        self.assertIsNone(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["summary"])  # it no longer says what the record says
        self.assertIsNone(self.ok(self.c.get(raman))["meetings"][0]["summary"])
        self.assertEqual(self.c.post(bengali).status_code, 409)
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        new = self.wait(mid, "ready")["summary"]
        self.assertIn(m["points"][1]["title"], new[new.index("This was decided"):new.index("This was left for later")])  # the stand-in judge still thinks it is disputed, so the plain one is shown

    def test_a_summary_with_a_job_in_the_wrong_hands_is_replaced(self):
        fake.state["say"]["w0"] = {"type": "choice", "choice": "other"}
        _, m = self.to_ready()
        self.assertTrue(m["summary"].startswith("This was decided"), m["summary"])
        self.assertIn("Who will do what: Farida Shaikh, Get two more quotes", m["summary"])

    def test_a_summary_with_something_added_is_replaced(self):
        fake.state["say"]["new"] = {"type": "choice", "choice": "yes", "probabilities": {"yes": 0.34, "no": 0.66}}
        _, m = self.to_ready()
        self.assertTrue(m["summary"].startswith("This was decided"), m["summary"])

    def test_a_summary_never_turns_a_request_into_a_promise(self):
        fake.state["say"]["accepted"] = {"type": "noul", "noul": 0.2}
        _, m = self.to_ready()
        self.assertNotIn("Who will do what", m["summary"])
        self.assertNotIn("Farida", m["summary"])

    def test_long_turns_split_only_when_words_match(self):
        words = [{"text": f"w{i}" + ("." if i % 10 == 9 else ""), "start": i * 1.0, "end": i + 0.9} for i in range(40)]
        entry = {"speaker_id": "0", "transcript": " ".join(w["text"] for w in words), "start_time_seconds": 0, "end_time_seconds": 40}
        r = {"words": words, "diarized_transcript": {"entries": [entry]}}
        self.assertEqual(len(pipeline.to_lines(r)), 4)
        r["words"] = words + [{"text": "other", "start": 5.2, "end": 5.6}]  # somebody else's word at the same time
        self.assertEqual(len(pipeline.to_lines(r)), 4)
        r["words"] = [w | {"text": "x"} for w in words]
        self.assertEqual(len(pipeline.to_lines(r)), 1)

    def turns(self, *said):
        """(voice, start, "words…") for each turn, half a second a word, the way Saaras lists them."""
        words, entries = [], []
        for v, s, text in said:
            mine = [{"text": w, "start": round(s + i * 0.5, 2), "end": round(s + i * 0.5 + 0.4, 2)} for i, w in enumerate(text.split())]
            words += mine
            entries.append({"speaker_id": v, "transcript": text, "start_time_seconds": s, "end_time_seconds": mine[-1]["end"]})
        return pipeline.to_lines({"words": words, "diarized_transcript": {"entries": entries}})

    def test_nobody_is_quoted_with_someone_elses_words(self):
        """Two people murmur while a third talks, and Saaras writes the third one's words down under all three names."""
        loud = "Hundred rupees is fine for me, they came every week and there was no smell."
        out = self.turns(("0", 0, "ಎಲ್ಲರಿಗೂ ನಮಸ್ಕಾರ ಸಾವಿತ್ರಿ"), ("1", 2, loud), ("0", 3.5, "fine for me, they came"), ("2", 6, "every week and"), ("0", 12, "ಹಾಗಾದ್ರೆ start ಮಾಡೋಣ"), ("1", 12, "Haagaadre"))
        self.assertEqual([l["t"] for l in out if l["v"]], ["ಎಲ್ಲರಿಗೂ ನಮಸ್ಕಾರ ಸಾವಿತ್ರಿ", loud, "ಹಾಗಾದ್ರೆ start ಮಾಡೋಣ"])
        murmur = [l for l in out if l.get("side")]
        self.assertEqual([(l["v"], l["t"]) for l in murmur], [("", "")])  # one murmur, with nobody's name on it
        self.assertNotIn("Someone: \n", pipeline._numbered(out, lambda l: l["v"]))
        # Two copied words at the start of a Kannada sentence go too, however much English is mixed into it.
        out = self.turns(("1", 0, "We can all pay and start from January itself."), ("0", 3.5, "January itself. ಹಾಗಾದ್ರೆ January start okay ಮಾಡೋಣ"))
        self.assertEqual([l["t"] for l in out], ["We can all pay and start from January itself.", "ಹಾಗಾದ್ರೆ January start okay ಮಾಡೋಣ"])

    def test_a_decision_is_worded_so_that_people_can_agree_or_not(self):
        """Nobody can say yes or no to "Drain cleaning and monthly charge"."""
        lines = [{"v": "0", "s": 0, "e": 4, "t": "Let us collect ₹100 from each house for the drain"}, {"v": "1", "s": 4, "e": 6, "t": "I do not agree"}]
        p, topic = {"title": "Drain cleaning and monthly charge", "first": 1, "last": 2}, {"type": "choice", "choice": "topic", "confidence": 0.9, "probabilities": {"action": 0.03, "topic": 0.97}}
        who = lambda l: "Savitri"
        self.assertEqual(pipeline._a_question(p, lines, who), p["title"])  # it already says what would be done, as far as the stand-in knows
        real = pipeline.sarvam.decide
        pipeline.sarvam.decide = lambda state, q: {"says": topic} if "charge" in state else real(state, q)
        try:
            fake.state["say"]["heading"] = {"proposal": "", "title": "Collect ₹100 from each house to clean the drain."}
            self.assertEqual(pipeline._a_question(p, lines, who), "Collect ₹100 from each house to clean the drain")
            self.assertEqual(pipeline._a_question(p | {"title": "Clean the drain"}, lines, who), "Collect ₹100 from each house to clean the drain")  # the money is what they argued about
            fake.state["say"]["heading"] = {"proposal": "", "title": "Clean the whole drain"}
            self.assertEqual(pipeline._a_question(p | {"title": "Clean the drain"}, lines, who), "Clean the drain")
            fake.state["say"]["heading"] = {"proposal": "", "title": "Collect ₹900 from each house to clean the drain"}
            self.assertEqual(pipeline._a_question(p, lines, who), p["title"])  # an amount nobody said
        finally:
            pipeline.sarvam.decide = real

    def test_an_answer_keeps_its_meaning_in_english(self):
        fake.state["say"]["answer"] = {"english": "No, I do not agree. I cannot pay ₹100."}
        self.assertEqual(pipeline.answer_in_english("இல்ல, எனக்கு ஒப்புதல் இல்ல. 100 ரூபாய் முடியாது.", "ta-IN", "Collect ₹100"), "No, I do not agree. I cannot pay ₹100.")
        fake.state["say"]["answer"] = {"english": "No, I cannot pay ₹900."}  # an amount that was not said: the plain translation is used
        self.assertNotIn("900", pipeline.answer_in_english("100 ரூபாய் முடியாது.", "ta-IN", "Collect ₹100"))

    def test_words_said_on_the_side_lose_a_name_that_cannot_be_right(self):
        out = self.turns(("0", 0, "ಎಲ್ಲರಿಗೂ ನಮಸ್ಕಾರ ಸಾವಿತ್ರಿ"), ("1", 2, "The private company did good work in the next ward last year"), ("0", 2.2, "என்னால முடியாது நீயே சொல்லு"))
        self.assertEqual(out[-1], {"v": "", "s": 2.2, "e": 4.1, "t": "என்னால முடியாது நீயே சொல்லு", "side": 1})
        out = self.turns(("0", 0, "ಎಲ್ಲರಿಗೂ ನಮಸ್ಕಾರ ಸಾವಿತ್ರಿ"), ("1", 2, "The private company did good work in the next ward last year"), ("0", 2.2, "ಹೌದು ಒಳ್ಳೆ ಕೆಲಸ"))
        self.assertEqual(out[-1]["v"], "0")  # the chair agreeing in her own language is still the chair

    def test_a_name_that_was_never_said_is_flagged(self):
        """"Madam, street light" was once written down as "Adam Street light"."""
        lines = [{"v": "0", "s": 0, "e": 4, "t": "Adam Street light is gone near the bus stop"}, {"v": "1", "s": 4, "e": 6, "t": "Yes, two poles"}]
        p = {"title": "Complain about the light on Adam Street", "detail": "Irfan raised it.", "first": 1, "last": 2}
        self.assertFalse(pipeline._misheard(p, lines, lambda l: "Irfan"))
        odds = {"type": "choice", "choice": "misheard", "confidence": 0.9, "probabilities": {"said": 0.06, "misheard": 0.92, "absent": 0.02}}
        fake.state["say"]["n0"] = odds
        try:
            self.assertTrue(pipeline._misheard(p, lines, lambda l: "Irfan"))
            self.assertFalse(pipeline._misheard(p | {"title": "Complain about two lights"}, lines, lambda l: "Irfan"))  # nothing to ask about
        finally:
            fake.state["say"].pop("n0")


class Safety(Base):
    def test_links_do_not_reach_other_groups(self):
        mid, m = self.to_ready()
        other = "/api/g/" + self.ok(self.c.post("/api/groups", json={"name": "Other", "members": [{"name": "X", "lang": "hi-IN"}]}))["token"]
        x = "/api/m/" + self.ok(self.c.get(other))["members"][0]["token"]
        pid, job = m["points"][0]["id"], m["promises"][0]["id"]
        for r in (self.c.get(f"{other}/meetings/{mid}"), self.c.get(f"{other}/clip/point/{pid}.mp3"), self.c.get(f"{x}/clip/point/{pid}.mp3"), self.c.get(f"{x}/brief/{mid}.mp3"),
                  self.c.patch(f"{other}/points/{pid}", json={"title": "hacked"}), self.c.delete(f"{other}/points/{pid}"), self.c.delete(f"{other}/meetings/{mid}"),
                  self.c.post(f"{x}/reply", data={"kind": "point", "item": pid, "intent": "disagree"})):
            self.assertEqual(r.status_code, 404, r.text)
        suresh = "/api/m/" + self.who("Suresh")["token"]
        self.assertEqual(self.c.post(f"{suresh}/reply", data={"kind": "promise", "item": job, "intent": "done"}).status_code, 403)
        self.assertEqual(self.c.get("/api/g/" + self.who("Suresh")["token"]).status_code, 404)  # a member link is not an organiser link

    def test_uploads_are_checked(self):
        self.assertEqual(self.upload(consent="false").status_code, 422)
        self.assertEqual(self.upload(held_on="yesterday").status_code, 422)
        bad = self.c.post(self.g + "/meetings", data={"title": "x", "held_on": "2026-12-20", "consent": "true"}, files={"file": ("m.mp3", b"not audio at all", "audio/mpeg")})
        self.assertEqual(bad.status_code, 400)
        playlist = b"#EXTM3U\n#EXT-X-TARGETDURATION:5\n#EXTINF:5,\n" + REC.as_posix().encode() + b"\n#EXT-X-ENDLIST\n"
        self.assertEqual(self.c.post(self.g + "/meetings", data={"title": "x", "held_on": "2026-12-20", "consent": "true"}, files={"file": ("m.m3u8", playlist, "audio/mpeg")}).status_code, 400)
        long = TMP / "long.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=duration=260", "-b:a", "32k", str(long)], check=True)
        with open(long, "rb") as f:
            self.assertEqual(self.c.post(self.g + "/meetings", data={"title": "x", "held_on": "2026-12-20", "consent": "true"}, files={"file": ("m.mp3", f, "audio/mpeg")}).status_code, 413)
        self.assertEqual(list(TMP.glob("meeting-*")) + list(TMP.glob("up-*")), [])

    def test_silence_is_never_an_answer(self):
        """A speech model given silence can still write "yes". So silence is turned away before one hears it."""
        mid, m = self.to_ready()
        link, pid, hush = "/api/m/" + self.who("Meena")["token"], m["points"][0]["id"], TMP / "hush.webm"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "5", "-c:a", "libopus", str(hush)], check=True)
        send = lambda to, **data: self.c.post(to, data=data, files={"file": ("r", hush.read_bytes(), "audio/webm")})
        for r in (send(link + "/reply", kind="point", item=pid), send(self.g + "/messages", member_id=self.who("Meena")["id"], lang="hi-IN", own="true"),
                  send(self.g + "/meetings", title="x", held_on="2026-12-20", consent="true")):
            self.assertEqual((r.status_code, "Nothing was heard" in r.text), (422, True), r.text)
        self.assertFalse(self.ok(self.c.get(link))["meetings"][0]["points"][0].get("mine"))
        self.assertEqual(list(TMP.glob("up-*")), [])

    def test_deleting_removes_files_and_words(self):
        mid, m = self.to_ready()
        self.c.get(f"{self.g}/clip/point/{m['points'][0]['id']}.mp3")
        self.assertTrue(list(TMP.glob("brief-*")) and list(TMP.glob("clip-*")))
        self.leave_nothing()
        self.assertIsNone(store.one("SELECT 1 FROM translations WHERE source LIKE '%lift%'"))

    def test_failure_can_be_retried_and_keeps_old_notes(self):
        fake.state["fail"]["/v2/chat"] = [402] * 8  # the credits run out while the meeting is being read
        mid = self.ok(self.upload())["id"]
        self.wait(mid, "naming")
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/voices", json={"voices": {}}))
        self.assertIn("credits", self.wait(mid, "error")["error"])
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/retry"))
        self.wait(mid, "review")
        fake.state["fail"]["/translate"] = [503, 429]  # brief trouble is ridden out without anyone noticing
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        self.wait(mid, "ready")
        fake.state["fail"]["/text-to-speech"] = [402] * 9
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        self.wait(mid, "error")
        page = self.ok(self.c.get("/api/m/" + self.who("Meena")["token"]))
        self.assertTrue(page["meetings"][0]["brief"]["audio"])

    def test_edits_mark_notes_out_of_date(self):
        mid, m = self.to_ready()
        self.assertFalse(m["stale"])
        self.ok(self.c.patch(f"{self.g}/points/{m['points'][1]['id']}", json={"status": "agreed"}))
        self.assertTrue(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["stale"])

    def test_example_copies_are_separate(self):
        a, b = (self.ok(self.c.post("/api/example"))["token"] for _ in range(2))
        g = self.ok(self.c.get("/api/g/" + a))
        self.assertEqual((len(g["members"]), len(g["meetings"]), len(g["promises"])), (4, 2, 4))
        self.ok(self.c.delete("/api/g/" + a))
        g = self.ok(self.c.get("/api/g/" + b))
        title = self.ok(self.c.get("/api/m/" + g["members"][3]["token"]))["meetings"][0]["points"][0]["title"]
        self.assertTrue(pipeline.in_script(title, "ta-IN", 0) and "18" in title, title)


    def test_the_ward_meeting(self):
        """The second example: people who mix languages, and two who talk among themselves."""
        x = self.ok(self.c.post("/api/example?which=ward"))
        g = self.ok(self.c.get("/api/g/" + x["token"]))
        self.assertEqual((g["name"], len(g["members"]), len(g["meetings"])), ("Lake Road ward", 5, 1))
        m = self.ok(self.c.get(f"/api/g/{x['token']}/meetings/{x['meeting']}"))
        self.assertEqual([p["status"] for p in m["points"]], ["disputed", "agreed"])
        self.assertTrue(any(not l["v"] and not l["t"] for l in m["lines"]))  # people talking on the side: no name, no words
        for s in (s for p in m["points"] for s in p["signs"]):
            self.assertEqual(self.c.get(f"/api/g/{x['token']}/sign/{s['id']}.mp3").status_code, 200)
        selvi = self.ok(self.c.get("/api/m/" + g["members"][2]["token"]))
        self.assertEqual(sum(p["mine"] is None for p in selvi["meetings"][0]["points"]), 1)  # one decision is still waiting for her
        self.assertEqual(self.c.post("/api/example?which=nothing").status_code, 404)
        d = self.ok(self.c.get("/api/sample/ward"))
        self.assertEqual((len(d["moments"]), len(d["answers"])), (3, 5))
        self.assertTrue(all(l["e"] > l["s"] and (l["who"] or l["side"]) for part in d["moments"] for l in part))
        for url in ("meeting", *range(3), *(f"answer-{n}" for n in range(5))):
            self.assertEqual(self.c.get(f"/api/sample/ward/{url}.mp3").headers["content-type"], "audio/mpeg")
        self.assertEqual(self.c.get("/api/sample/ward/9.mp3").status_code, 404)


class Languages(Base):
    def unprepared(self):
        """The example comes with its meanings worked out. Without them, its lines are treated like anybody's meeting."""
        p = mock.patch.dict(pipeline._ours, {"none": {}}, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def test_quoted_lines_are_explained(self):
        """A quote nobody can read is no proof: each one comes with its meaning, for the organiser and for each member, and only once it is shared."""
        self.unprepared()
        mid, m = self.to_review()
        farida = f"/api/m/{self.who('Farida')['token']}/meetings/{mid}/quotes"
        self.assertEqual(self.c.post(farida).status_code, 404)
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        self.wait(mid, "ready")
        quoted = {q["text"] for p in m["points"] for q in p["quote"] if pipeline.foreign(q["text"], "mr-IN")}
        got = self.ok(self.c.post(f"{self.g}/meetings/{mid}/quotes?lang=mr-IN"))["means"]
        self.assertTrue(quoted)
        self.assertLessEqual(quoted, set(got))
        self.assertTrue(all("मराठी" in x for x in got.values()))
        lang = self.who("Farida")["lang"]
        self.assertLessEqual({q["text"] for p in m["points"] for q in p["quote"] if pipeline.foreign(q["text"], lang)}, set(self.ok(self.c.post(farida))["means"]))
        kept = lambda: [t for t in quoted if store.one("SELECT 1 FROM translations WHERE source=?", pipeline.mark(t))]
        self.assertTrue(kept())
        self.ok(self.c.delete(f"{self.g}/meetings/{mid}"))
        self.assertEqual(kept(), [])  # what was said goes with the meeting, in every language

    def test_a_meaning_that_lost_a_sentence_is_asked_for_again(self):
        self.unprepared()
        line, whole = "Last year we paid. Nothing happened. First clean. Now I do not agree.", "पिछले साल हमने दिए। कुछ नहीं हुआ। पहले सफाई। अब मैं सहमत नहीं हूँ।"
        fake.state["say"]["entries"] = [{"1": "पिछले साल हमने दिए।"}, {"1": whole}]
        self.assertEqual(pipeline.means([line], "hi-IN"), [whole])
        fake.state["say"]["entries"] = {"1": "रेंट इज़ हाई। आई डू नॉट एग्री।"}  # the sounds only, in other letters
        self.assertNotIn("एग्री", pipeline.means(["Rent is high. I do not agree."], "hi-IN")[0])

    def test_the_examples_come_with_their_meanings(self):
        ready = json.loads((config.SAMPLE / "meanings.json").read_text(encoding="utf-8"))
        lines = {l["t"] for d in (config.SAMPLE, config.SAMPLE / "ward") for l in json.loads((d / "example.json").read_text(encoding="utf-8"))["lines"] if l["t"]}
        for lang in config.LANGS:
            want = {t for t in lines if pipeline.foreign(t, lang)}
            self.assertEqual(want - set(ready[lang]), set(), lang)
            blank = [t for t in want if not ready[lang][t]]
            self.assertLessEqual(len(blank), 2, (lang, blank))  # two murmurs that nobody could make out
            self.assertEqual([t for t in want if pipeline.foreign(ready[lang][t], lang)], [], lang)

    def test_a_site_that_forgets_says_so(self):
        self.assertFalse(self.ok(self.c.get("/api/config"))["forgets"])
        with mock.patch.object(config, "FORGETS", True):
            self.assertTrue(self.ok(self.c.get("/api/config"))["forgets"])
        ask = "from app import config; print(config.FORGETS)"
        tried = [subprocess.run(["python", "-c", ask], cwd=config.ROOT, env={k: v for k, v in os.environ.items() if k not in ("RENDER", "FORGETS")} | extra, capture_output=True, text=True).stdout.strip()
                 for extra in ({}, {"RENDER": "true"}, {"RENDER": "true", "FORGETS": "0"})]
        self.assertEqual(tried, ["False", "True", "False"])

    def test_the_organiser_can_read_what_everyone_said(self):
        self.unprepared()
        mid, m = self.to_ready()
        ask = lambda first: self.ok(self.c.post(f"{self.g}/meetings/{mid}/meaning?lang=mr-IN&first={first}"))
        out = ask(0)
        self.assertEqual(len(out["lines"]), min(40, len(m["lines"])))
        self.assertTrue(all("मराठी" in t for t in out["lines"]))
        self.assertEqual(ask(0), out)
        n = fake.state["calls"].count("/v2/chat/completions")
        ask(0)
        self.assertEqual(fake.state["calls"].count("/v2/chat/completions"), n)  # worked out once, then kept

    def test_a_member_can_change_the_language_of_their_page(self):
        mid, _ = self.to_ready()
        farida = "/api/m/" + self.who("Farida")["token"]
        self.ok(self.c.put(farida + "/lang", json={"lang": "bn-IN"}))
        page = self.ok(self.c.get(farida))
        self.assertEqual((page["lang"], page["meetings"][0]["brief"], page["meetings"][0]["unwritten"]), ("bn-IN", None, True))
        for _ in range(2):  # tapping twice writes it once
            self.ok(self.c.post(f"{farida}/letter/{mid}"))
        page = self.ok(self.c.get(farida))
        self.assertIn("বাংলা", page["meetings"][0]["brief"]["text"])
        self.assertIn("বাংলা", page["jobs"][0]["task"])
        self.assertEqual(len(store.rows("SELECT 1 FROM briefs WHERE meeting_id=? AND lang='bn-IN'", mid)), 1)
        self.assertEqual(self.c.put(farida + "/lang", json={"lang": "xx"}).status_code, 422)

    def test_the_organiser_reads_the_record_in_any_language(self):
        mid, _ = self.to_ready()
        self.assertIn("லிஃப்ட்", self.ok(self.c.get(f"{self.g}/meetings/{mid}?lang=ta-IN"))["points"][0]["title"])
        self.assertIn("मराठी", self.ok(self.c.get(self.g + "?lang=mr-IN"))["promises"][0]["task"])

    def test_words_typed_in_another_language_are_kept_exactly(self):
        mid, m = self.to_ready()
        mine = "लिफ्ट की मरम्मत, 18,000 तक"
        self.ok(self.c.patch(f"{self.g}/points/{m['points'][0]['id']}", json={"title": mine, "lang": "hi-IN"}))
        self.assertEqual(self.ok(self.c.get(f"{self.g}/meetings/{mid}?lang=hi-IN"))["points"][0]["title"], mine)
        self.assertNotEqual(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"][0]["title"], mine)

    def test_a_quote_can_be_read_in_your_language(self):
        _, m = self.to_ready()
        r = self.ok(self.c.post(f"{self.g}/meaning/point/{m['points'][0]['id']}?lang=en-IN"))
        self.assertTrue(r["lines"] and all(r["lines"]))

    def test_errors_can_be_translated(self):
        r = self.upload(consent="false").json()
        self.assertIn(r["say"], words.strings())


class Everyone(Base):
    """Asking the record, and one person's news for the whole group."""
    def say(self, who="Meena", lang="hi-IN", own="true"):
        with open(REC, "rb") as f:
            return self.c.post(self.g + "/messages", data={"member_id": self.who(who)["id"], "lang": lang, "own": own}, files={"file": ("m", f, "audio/webm")})

    def sent(self, mid):
        for _ in range(400):
            n = next(n for n in self.ok(self.c.get(self.g))["messages"] if n["id"] == mid)
            if n["status"] != "working":
                return n["status"]
            time.sleep(0.03)
        self.fail("the message never arrived")

    def page(self, name):
        url = "/api/m/" + self.who(name)["token"]
        return url, self.ok(self.c.get(url))["message"]

    def test_a_matter_that_comes_up_twice_is_listed_once(self):
        def point(title, status="agreed", note=""):
            return {"title": title, "status": status, "check_note": note}
        titles = lambda points: [p["title"] for p in pipeline._once_each(points)]
        twice = [point("Repair the lift for up to 18,000 rupees now"), point("Parking for visitors", "open"), point("Repair the lift for up to 18,000 rupees")]
        self.assertEqual(titles(twice), [p["title"] for p in twice])  # Sarvam Prism says they are two matters
        fake.state["say"]["twice"] = {"type": "noul", "noul": 0.9}
        self.assertEqual(titles(twice), [p["title"] for p in twice[1:]])  # the later one stays
        self.assertEqual(titles([twice[0], twice[1], twice[2] | {"check_note": "once"}]), [p["title"] for p in twice[:2]])  # unless the earlier one is surer
        self.assertEqual(len(titles([twice[0], twice[2] | {"status": "disputed"}])), 2)  # a dispute is never swallowed
        fake.state["fail"]["/v2/embeddings"] = [400]
        self.assertEqual(len(titles(twice)), 3)  # only a tidy-up: the record survives without it

    def test_one_person_never_gets_the_same_job_twice(self):
        def job(owner, task, accepted=0.9, due=""):
            return {"owner": owner, "task": task, "accepted": accepted, "due_date": due}
        a, b = job("Meena", "Pay for petrol and momos", 0.7), job("Meena", "Pay for petrol and momos.", 0.9)
        self.assertEqual(pipeline._one_job_each([a, b]), [b])  # the clearer yes
        dated = job("Meena", "Pay for petrol and momos", 0.6, "2026-12-24")
        self.assertEqual(pipeline._one_job_each([a, b, dated]), [dated])  # the one that says when
        different = [b, job("Raman", "Pay for petrol and momos"), job("Meena", "Pay for petrol"), dated, job("Meena", "Pay for petrol and momos", 0.9, "2026-12-31")]
        self.assertEqual(pipeline._one_job_each(different), different[1:])  # other people, other jobs and other days all stay

    def test_a_line_in_urdu_or_assamese_can_be_explained(self):
        for line in ("کیا فیس بڑھ گئی؟", "কেঁচা ৰাস্তা"):
            self.assertEqual(pipeline.sarvam.translate(line, "en-IN", "auto"), f"[en] {line}")
        self.assertEqual(pipeline.sarvam.translate("کیا فیس بڑھ گئی؟", "ur-IN", "auto"), "کیا فیس بڑھ گئی؟")

    def test_a_live_talk_about_the_letter(self):
        meena, url = self.who("Meena"), "/api/m/" + self.who("Meena")["token"]
        self.assertFalse(self.ok(self.c.get(url))["talk"])
        self.assertEqual(self.c.post(url + "/talk").status_code, 404)  # nothing shared yet
        mid, m = self.to_review()
        self.assertEqual(self.c.post(url + "/talk").status_code, 404)  # the organiser has not checked it
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        self.wait(mid, "ready")
        self.assertTrue(self.ok(self.c.get(url))["talk"])
        r = self.ok(self.c.post(url + "/talk"))
        self.assertNotIn("voice-key", json.dumps(r))
        self.assertTrue(r["url"].startswith("ws://") and "signed=a%2Fb%2Bc&user_identifier=member-" in r["url"])
        self.assertEqual((r["language"], r["variables"]["member_name"]), (config.LANGS[meena["lang"]][0], meena["name"]))
        said = r["variables"]["record"]
        self.assertTrue(all(p["title"] in said for p in m["points"]))
        for x in fake.SCRIPT["members"]:  # the organiser's private notes never reach a member's browser
            self.assertFalse(x["about"] and x["about"] in said)
        zoya = "/api/m/" + self.who("Zoya")["token"]  # Urdu: no voice for it yet
        self.assertEqual((self.ok(self.c.get(zoya))["talk"], self.c.post(zoya + "/talk").status_code), (False, 503))
        with mock.patch.object(config, "VOICE_AGENT", ("", "", "")):
            self.assertEqual((self.ok(self.c.get(url))["talk"], self.c.post(url + "/talk").status_code), (False, 503))
        with mock.patch.object(config, "VOICE_AGENT_KEY", ""):  # the ordinary key is refused there, so no button without this one
            self.assertEqual((self.ok(self.c.get(url))["talk"], self.c.post(url + "/talk").status_code), (False, 503))
        fake.state["fail"]["/api/app-runtime"] = [500]
        self.assertEqual(self.c.post(url + "/talk").status_code, 502)
        self.assertEqual(self.c.post(url + "/talk").status_code, 429)  # two a day here
        self.assertIn("connect-src 'self' ws://127.0.0.1", self.c.get("/").headers["Content-Security-Policy"])

    def test_the_record_answers_with_itself(self):
        mid, m = self.to_review()
        fake.state["say"] |= {f"r{i}": {"type": "noul", "noul": 0.9 if i == 0 else 0.02} for i in range(8)}
        r = self.ok(self.c.post(self.g + "/ask", data={"text": "lift repair", "lang": "en-IN"}))
        self.assertEqual((r["found"][0]["title"], r["found"][0]["status"], r["found"][0]["meeting"]), (m["points"][0]["title"], "agreed", mid))
        self.assertEqual(self.c.get(f"{self.g}/clip/point/{r['found'][0]['id']}.mp3").status_code, 200)
        meena = "/api/m/" + self.who("Meena")["token"]
        self.assertEqual(self.ok(self.c.post(meena + "/ask", data={"text": "lift repair"}))["found"], [])  # not shared with members yet
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        self.wait(mid, "ready")
        embedded = fake.state["calls"].count("/v2/embeddings")
        with open(REC, "rb") as f:
            fake.state["say"]["reply"] = "lift repair"
            r = self.ok(self.c.post(meena + "/ask", files={"file": ("q", f, "audio/webm")}))
        self.assertEqual((r["asked"], len(r["found"])), ("lift repair", 1))
        self.assertEqual(fake.state["calls"].count("/v2/embeddings"), embedded + 1)
        fake.state["say"] |= {f"r{i}": {"type": "noul", "noul": 0.1} for i in range(8)}
        self.assertEqual(self.ok(self.c.post(self.g + "/ask", data={"text": "who won the match"}))["found"], [])
        self.assertEqual(self.c.post(self.g + "/ask", data={"text": "  "}).status_code, 422)

    def test_news_reaches_everyone_in_their_language(self):
        self.assertEqual(self.say(own="false").status_code, 422)  # nobody's voice is copied unless they say so
        r = self.ok(self.say())
        url, early = self.page("Suresh")
        self.assertEqual(self.sent(r["id"]), "ready")
        for name, lang, own, sound in (("Suresh", "kn-IN", True, True), ("Meena", "hi-IN", False, True), ("Zoya", "ur-IN", False, False)):  # nothing speaks Urdu, so it is read
            url, n = self.page(name)
            self.assertEqual((n["from"], n["lang"], n["own"], n["has_audio"], n["coming"]), (self.who("Meena")["name"], lang, own, sound, False), name)
            self.assertEqual(self.c.get(f"{url}/messages/{n['id']}/{lang}.mp3").status_code, 200 if sound else 404)
        self.assertEqual(self.c.get(f"{url}/messages/{r['id']}/hi-IN.mp3").status_code, 200)  # the recording itself is there for everyone
        other = "/api/g/" + self.ok(self.c.post("/api/groups", json={"name": "Other", "members": [{"name": "X", "lang": "hi-IN"}]}))["token"]
        x = "/api/m/" + self.ok(self.c.get(other))["members"][0]["token"]
        self.assertEqual([self.c.get(f"{x}/messages/{r['id']}/hi-IN.mp3").status_code, self.c.delete(f"{other}/messages/{r['id']}").status_code], [404, 404])
        self.ok(self.c.delete(f"{self.g}/messages/{r['id']}"))
        self.assertIsNone(self.page("Suresh")[1])
        self.assertEqual([f.name for f in TMP.glob("say-*")], [])

    def test_a_copied_voice_that_says_something_else_is_not_used(self):
        fake.state["say"] |= {"same": {"type": "noul", "noul": 0.2}}
        self.assertEqual(self.sent(self.ok(self.say())["id"]), "ready")
        _, n = self.page("Suresh")
        self.assertEqual((n["lang"], n["own"], n["has_audio"]), ("kn-IN", False, True))
        self.assertEqual(n["text"], store.one("SELECT text FROM spoken WHERE lang='kn-IN'")["text"])

    def test_news_still_goes_out_when_dubbing_fails(self):
        fake.state["fail"]["/dubbing/jobs"] = [402]
        self.assertEqual(self.sent(self.ok(self.say())["id"]), "ready")
        self.assertEqual({x["own"] for x in store.rows("SELECT own FROM spoken")}, {0})
        fake.state["say"]["undubbed"] = ["ta-IN"]
        self.assertEqual(self.sent(self.ok(self.say())["id"]), "ready")
        self.assertEqual([self.page(n)[1]["own"] for n in ("Suresh", "Raman")], [True, False])
        self.ok(self.c.delete(f"{self.g}/members/{self.who('Meena')['id']}"))  # their voice goes with them
        self.assertEqual(list(TMP.glob("say-*")), [])


class NextMeeting(Base):
    """An agent reads the register and puts what is still open in order. It only reads, and nothing it writes is shown unchecked."""
    def plan(self, lang="en-IN"):
        for _ in range(400):
            p = self.ok(self.c.get(f"{self.g}/plan?lang={lang}"))
            if p["status"] != "working":
                return p
            time.sleep(0.03)
        self.fail("the plan was never ready")

    def prepare(self):
        self.ok(self.c.post(self.g + "/plan"))
        return self.plan()

    def test_every_open_matter_is_in_it_once(self):
        self.assertIn("settled", self.c.post(self.g + "/plan").text)
        mid, m = self.to_ready()
        opened = [p["id"] for p in m["points"] if p["status"] != "agreed"]
        self.assertTrue(opened)
        self.assertEqual(self.plan(), {"status": "none", "open": len(opened)})
        p = self.prepare()
        self.assertEqual((p["status"], sorted(x["id"] for x in p["items"]), p["old"]), ("agent", sorted(opened), False))
        self.assertTrue(all(x["ask"].endswith("?") and x["because"] for x in p["items"]))
        self.assertTrue(all(n["id"] != 424242 for x in p["items"] for n in x["needs"]))  # a job that does not exist
        chat = fake.state["chats"]["chat0"]
        self.assertEqual(chat["refused"], [{"id": "P999999"}])  # it cannot read what is not in this register
        self.assertTrue(chat["gone"])  # what people said is not left behind there
        self.assertEqual(len(fake.state["agents"]), 1)  # made once, then found again
        fake.state["say"]["plan"] = lambda plan: []  # the agent forgets everything: the matters are still there
        self.assertEqual(sorted(x["id"] for x in self.prepare()["items"]), sorted(opened))
        fake.state["say"]["plan"] = lambda plan: plan + plan + [plan[0] | {"id": "P424242"}]
        self.assertEqual(sorted(x["id"] for x in self.prepare()["items"]), sorted(opened))

    def test_wrong_words_are_not_shown(self):
        self.to_ready()
        for wrong in ({"ask": "Should everyone pay ₹98765?"}, {"ask": "Shall we meet on Tuesday?"}, {"ask": "What about P1?"}, {"ask": "First this? Then that?"}, {"ask": "यह कब होगा?"}, {"because": ""}):
            fake.state["say"]["plan"] = lambda plan: [x | wrong for x in plan]
            self.assertEqual({(x["ask"], x["because"]) for x in self.prepare()["items"]}, {("", "")}, wrong)
        fake.state["say"].pop("plan")
        for name in ("mistake", "settled"):  # Sarvam Prism finds a wrong fact, or a matter written about as decided
            fake.state["say"][name] = {"type": "noul", "noul": 0.9}
            self.assertEqual({x["ask"] for x in self.prepare()["items"]}, {""}, name)
            fake.state["say"].pop(name)
        self.assertNotIn("", {x["ask"] for x in self.prepare()["items"]})

    def test_the_plan_follows_the_register(self):
        mid, m = self.to_ready()
        first = self.prepare()["items"]
        self.assertNotEqual(self.plan("hi-IN")["items"][0]["ask"], first[0]["ask"])
        self.assertTrue(store.one("SELECT 1 FROM translations WHERE source=?", first[0]["ask"]))
        self.ok(self.c.patch(f"{self.g}/points/{first[0]['id']}", json={"status": "agreed"}))
        now = self.plan()
        self.assertTrue(now["old"])
        self.assertNotIn(first[0]["id"], [x["id"] for x in now["items"]])
        self.ok(self.c.delete(f"{self.g}/meetings/{mid}"))  # a plan repeats what people said, so it goes with the meeting
        self.assertEqual(self.plan(), {"status": "none", "open": 0})
        self.assertIsNone(store.one("SELECT 1 FROM translations WHERE source=?", first[0]["ask"]))

    def test_the_list_comes_without_the_agent_too(self):
        self.to_ready()
        fake.state["fail"]["/v1/conversations"] = [402] * 9
        p = self.prepare()
        self.assertEqual((p["status"], {x["ask"] for x in p["items"]}), ("record", {""}))
        other = self.ok(self.c.post("/api/groups", json={"name": "Other", "lang": "hi-IN", "members": PEOPLE}))["token"]
        self.assertEqual(self.ok(self.c.get(f"/api/g/{other}/plan")), {"status": "none", "open": 0})


class Repairs(Base):
    """What people do when the machine, or the room, got something wrong."""
    def test_names_can_be_spoken(self):
        fake.state["say"] |= {"reply": "Meena speaks Hindi, Raman speaks Tamil", "people": [
            {"name": "Meena", "language": "Hindi", "about": "secretary"}, {"name": "Raman", "language": "Tamil", "about": ""}, {"name": "", "language": "", "about": ""}]}
        with open(REC, "rb") as f:
            r = self.ok(self.c.post("/api/roll", data={"lang": "en-IN"}, files={"file": ("r", f, "audio/webm")}))
        self.assertEqual([(p["name"], p["lang"]) for p in r["people"]], [("Meena", "hi-IN"), ("Raman", "ta-IN")])

    def test_wrong_speaker_and_missed_matter(self):
        mid, m = self.to_review()
        anil = self.who("Anil")
        self.ok(self.c.patch(f"{self.g}/meetings/{mid}/lines/2", json={"member_id": anil["id"]}))
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/missed", json={"line": 3, "text": "Buy a new gate lock", "status": "agreed"}))
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/missed", json={"line": 3, "text": "Get the gate keys copied", "member_id": anil["id"], "due_date": "2027-01-02"}))
        now = self.ok(self.c.get(f"{self.g}/meetings/{mid}"))
        self.assertEqual(now["lines"][1]["who"], "Anil")
        self.assertIn("Buy a new gate lock", [p["title"] for p in now["points"]])
        self.assertIn(("Get the gate keys copied", "2027-01-02"), [(p["task"], p["due_date"]) for p in now["promises"]])
        self.assertEqual(self.c.post(f"{self.g}/meetings/{mid}/missed", json={"line": 9999, "text": "x", "status": "agreed"}).status_code, 404)

    def test_nothing_found_can_be_looked_at_again(self):
        fake.state["say"]["meeting_record"] = {"summary": "They met.", "points": [], "promises": [], "old_promises": []}
        mid, m = self.to_review()
        self.assertEqual(m["points"], [])
        fake.state["say"].clear()
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/retry"))
        for _ in range(100):
            m = self.wait(mid, "review")
            if m["points"]:
                break
        self.assertEqual(len(m["points"]), 3)

    def test_an_unfilled_form_is_asked_for_again(self):
        fake.state["say"]["blank"] = 5
        _, m = self.to_review()
        self.assertEqual([p["status"] for p in m["points"]], ["agreed", "disputed", "open"])

    def test_a_matter_only_one_reading_found_is_flagged(self):
        full = fake._record("", "")
        less = full | {"points": [p for p in full["points"] if p is not full["points"][1]]}
        fake.state["say"]["meeting_record"] = [full, less, less, less]
        _, m = self.to_review()
        self.assertEqual([p["check"] for p in m["points"]], ["", "once", ""])

    def test_two_readings_by_one_model_do_not_back_each_other_up(self):
        """The other model read the meeting and found nothing. That is a "no", unlike a form it hands back unfilled."""
        nothing = {"summary": "They only chatted.", "points": [], "promises": [], "old_promises": []}
        for second, check in ((nothing, "once"), (nothing | {"summary": ""}, "")):
            fake.state["say"]["second_opinion"] = second
            self.assertEqual({p["check"] for p in self.to_review()[1]["points"]}, {check})

    def test_the_border_shows_the_whole_meeting(self):
        _, m = self.to_ready()
        c = m["cloth"]
        self.assertEqual((len(c["slots"]), len(c["over"])), (240, 240))
        self.assertEqual([k for k, *_ in c["marks"]], ["agreed", "disputed", "open"])
        self.assertEqual(len({s for s in c["slots"] if s >= 0}), 4)


class Changes(Base):
    """A record that has been sent cannot be altered without the members seeing it."""
    def page(self, name):
        return self.ok(self.c.get("/api/m/" + self.who(name)["token"]))

    def send(self, mid):
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/publish"))
        return self.wait(mid, "ready")

    def test_corrections_before_the_letters_are_nobodys_business(self):
        mid, m = self.to_review()
        self.ok(self.c.patch(f"{self.g}/points/{m['points'][0]['id']}", json={"title": "Fix the lift soon", "status": "open"}))
        self.ok(self.c.delete(f"{self.g}/points/{m['points'][1]['id']}"))
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/missed", json={"line": 3, "text": "Buy a new gate lock", "status": "agreed"}))
        self.send(mid)
        now = self.page("Raman")["meetings"][0]
        self.assertEqual(now["removed"], [])
        self.assertTrue(all(not p["before"] and not p["added"] for p in now["points"]))
        self.assertEqual(store.rows("SELECT * FROM changes"), [])

    def test_members_see_what_a_decision_said_before(self):
        mid, m = self.to_ready()
        p = m["points"][1]
        url = f"{self.g}/points/{p['id']}"
        see = lambda name="Raman": next(x for x in self.page(name)["meetings"][0]["points"] if x["id"] == p["id"])
        first = see()
        self.ok(self.c.patch(url, json={"status": p["status"]}))
        self.assertFalse(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["stale"])  # saved without a change
        self.ok(self.c.patch(url, json={"status": "agreed"}))
        self.assertEqual([(b["status"], b["title"]) for b in see()["before"]], [("disputed", first["title"])])  # at once, and in Tamil
        self.ok(self.c.patch(url, json={"status": "open"}))
        self.assertEqual([b["status"] for b in see()["before"]], ["disputed"])  # only what members were told, not every try
        self.ok(self.c.patch(url, json={"status": "disputed"}))
        self.assertEqual(see()["before"], [])  # put back before the next letter
        self.ok(self.c.patch(url, json={"status": "agreed"}))
        self.send(mid)
        self.assertEqual([b["status"] for b in see()["before"]], ["disputed"])  # still there after new letters
        self.ok(self.c.patch(url, json={"title": "Fee of 3,000 from January", "status": "agreed"}))
        self.send(mid)
        self.assertEqual([b["status"] for b in see()["before"]], ["disputed", "agreed"])
        full = next(x for x in self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["points"] if x["id"] == p["id"])
        self.assertEqual(len(full["before"]), 2)  # the organiser sees the same

    def test_a_removed_decision_stays_as_removed(self):
        mid, m = self.to_ready()
        a, b = m["points"][:2]
        self.ok(self.c.patch(f"{self.g}/points/{b['id']}", json={"status": "agreed"}))
        self.send(mid)
        self.ok(self.c.delete(f"{self.g}/points/{b['id']}"))
        self.ok(self.c.delete(f"{self.g}/points/{m['points'][-1]['id']}")) if len(m["points"]) > 2 else None
        gone = self.page("Farida")["meetings"][0]["removed"]
        self.assertEqual((gone[0]["title"], gone[0]["status"]), (b["title"], "disputed"))  # as it was first sent
        # The next matter may be given the same number inside. It must not inherit anything.
        self.ok(self.c.post(f"{self.g}/meetings/{mid}/missed", json={"line": 3, "text": "Buy a new gate lock", "status": "agreed"}))
        new = next(x for x in self.page("Farida")["meetings"][0]["points"] if x["title"] == "Buy a new gate lock")
        self.assertTrue(new["added"])
        self.assertEqual(new["before"], [])
        self.ok(self.c.delete(f"{self.g}/points/{new['id']}"))  # added and taken out between two letters
        self.assertNotIn("Buy a new gate lock", [x["title"] for x in self.page("Farida")["meetings"][0]["removed"]])

    def test_a_job_cannot_be_moved_quietly(self):
        mid, m = self.to_ready()
        job = m["promises"][0]
        had, gets = next(x for x in PEOPLE if x["name"] == job["who"])["name"], "Anil"
        self.ok(self.c.patch(f"{self.g}/promises/{job['id']}", json={"due_date": "2027-02-01"}))
        mine = next(j for j in self.page(had)["jobs"] if j["id"] == job["id"])
        self.assertEqual(len(mine["before"]), 1)
        self.ok(self.c.patch(f"{self.g}/promises/{job['id']}", json={"status": "done"}))
        self.ok(self.c.patch(f"{self.g}/promises/{job['id']}", json={"status": "pending"}))
        self.assertEqual(len(store.rows("SELECT * FROM changes")), 1)  # finishing a job is not a correction
        self.ok(self.c.patch(f"{self.g}/promises/{job['id']}", json={"member_id": self.who(gets)["id"]}))
        self.assertEqual([x["moved"] for x in self.page(had)["lost"]], [True])
        given = next(j for j in self.page(gets)["jobs"] if j["id"] == job["id"])
        self.assertTrue(given["given"])
        self.assertEqual(given["before"], [])  # someone else's wording is not theirs to answer for
        self.send(mid)
        self.ok(self.c.delete(f"{self.g}/promises/{job['id']}"))
        for name in (had, gets):  # both were told it was theirs
            self.assertEqual([x["moved"] for x in self.page(name)["lost"]], [False], name)
        self.assertEqual(len(self.ok(self.c.get(f"{self.g}/meetings/{mid}"))["removed_jobs"]), 2)
        self.assertEqual(self.page("Bina")["lost"], [])

    def test_a_name_on_a_line_and_the_whole_reading_again(self):
        mid, m = self.to_ready()
        n = m["points"][0]
        line = next(i for i, l in enumerate(m["lines"], 1) if l["t"] == n["quote"][0]["text"])
        self.assertNotIn("renamed", n["quote"][0])
        self.ok(self.c.patch(f"{self.g}/meetings/{mid}/lines/{line}", json={"member_id": self.who("Anil")["id"]}))
        q = next(x for x in self.page("Raman")["meetings"][0]["points"] if x["id"] == n["id"])["quote"][0]
        self.assertEqual(q["who"], "Anil")
        self.assertTrue(q["renamed"])
        self.assertEqual(self.c.post(f"{self.g}/meetings/{mid}/voices", json={"voices": {}}).status_code, 409)

    def test_a_deleted_meeting_leaves_only_its_date(self):
        mid, m = self.to_ready()
        self.ok(self.c.delete(f"{self.g}/points/{m['points'][0]['id']}"))
        self.ok(self.c.delete(f"{self.g}/meetings/{mid}"))
        page = self.page("Raman")
        self.assertEqual((page["meetings"], [x["held_on"] for x in page["deleted"]]), ([], ["2026-12-20"]))
        left = json.dumps(store.rows("SELECT * FROM changes"))
        self.assertNotIn(m["points"][0]["title"], left)
        self.assertNotIn(m["title"], left)
        self.assertIsNone(store.one("SELECT 1 FROM translations WHERE source=?", m["points"][0]["title"]))
        mid, _ = self.to_review()  # one that was never sent disappears without a word
        self.ok(self.c.delete(f"{self.g}/meetings/{mid}"))
        self.assertEqual(len(self.page("Raman")["deleted"]), 1)


class Story(Base):
    def test_the_story_says_what_the_example_says(self):
        """The page at /story is timed to the example's recording, so its words, people and dates must match it."""
        for path in ("/", "/new", "/login", "/story", "/api/health"):  # link checkers ask with HEAD
            self.assertEqual(self.c.head(path).status_code, 200, path)
        r = self.c.get("/story")
        self.assertEqual((r.status_code, r.headers["X-Robots-Tag"]), (200, "all"))
        page = (config.ROOT / "static" / "story.js").read_text(encoding="utf-8")
        said = re.findall(r"^  \[(MEENA|SURESH|FARIDA|YOU), \"(\w+)\", ([\d.]+), ([\d.]+), \"(.+?)\", w\(", page, re.M)
        self.assertGreater(len(said), 15)
        script = json.loads((config.ROOT / "sample" / "script.json").read_text(encoding="utf-8"))
        plain = lambda s: re.sub(r"\W", "", s)
        lines = {plain(text): script["members"][n]["name"].split()[0] for n, _, text, *_ in script["lines"]}
        for who, _, start, end, words_ in said:
            self.assertLess(float(start), float(end))
            self.assertEqual(lines.get(plain(words_)), "Raman" if who == "YOU" else who.title(), words_)
        found = json.loads((config.ROOT / "sample" / "example.json").read_text(encoding="utf-8"))
        # What the three questions show for someone who says yes. The other endings come from sample/choices.json, see below.
        self.assertEqual([p["status"] for p in found["points"]][:2], [re.search(p, page, re.S)[1] for p in (r'repair = \(\) => entry\("(\w+)"', r'  more: .*?entry\("(\w+)"')])
        self.assertIn(re.search(r'slip\(\{ due_date: "([\d-]+)"', page)[1], [p["due_date"] for p in found["promises"]])


    def test_every_answer_in_the_story_has_its_own_ending(self):
        """Twice the visitor picks an answer. Each of the six ways the meeting can go has Faisla's own result and letter, and the page says the same."""
        page = (config.ROOT / "static" / "story.js").read_text(encoding="utf-8")
        got = self.ok(self.c.get("/api/sample/choices"))
        turns = [set(re.findall(r"(\w+): w\(", x)) for x in re.findall(r"can: \{(.*?)\} \}", page)]
        self.assertEqual(turns, [{"yes", "ask", "wait", "quiet"}, {"accounts", "nothing"}])
        self.assertEqual(set(got["ways"]), {f"{a}-{b}" for a in turns[0] - {"ask"} for b in turns[1]})
        for way, x in got["ways"].items():
            lift, money = way.split("-")
            self.assertEqual([p["status"] for p in x["points"]], ["disputed" if lift == "wait" else "agreed", "disputed", "open"], way)
            self.assertEqual(any("account" in p["task"].lower() for p in x["promises"]), money == "accounts", way)
            self.assertEqual(self.c.get(f"/api/sample/choice/{way}.mp3").headers["content-type"], "audio/mpeg")
        for k, lines in got["lines"].items():
            self.assertEqual(len(lines), len(re.findall(r'w\("', re.search(rf"^  {k}: \[(.*)\],$", page, re.M)[1])))
        self.assertEqual(self.c.get("/api/sample/choice/..%2Fscript.mp3").status_code, 404)

    def test_the_real_recordings_match_their_page(self):
        page = (config.ROOT / "static" / "home.js").read_text(encoding="utf-8").split("const WARD")[0]
        shown = [len(re.findall(r'w\("', x)) for x in re.findall(r"means: \[(.*?)\] \}", page)]
        real = self.ok(self.c.get("/api/sample/real"))
        self.assertEqual([len(x["lines"]) for x in real], shown)
        for n, x in enumerate(real):
            r = self.c.get(f"/api/sample/real/{n}.mp3", headers={"Range": "bytes=0-99"})
            self.assertEqual((r.status_code, len(r.content)), (206, 100))  # a phone can skip ahead without loading it all
            self.assertLessEqual(x["lines"][-1]["s"], x["seconds"])


class Logins(Base):
    WHO = {"name": "Meena K", "password": "a long test one"}

    def setUp(self):
        super().setUp()
        login._wrong.clear()
        self.addCleanup(store.run, "DELETE FROM logins")

    def token(self):
        return self.g.rsplit("/", 1)[1]

    def test_a_login_keeps_registers_and_letters(self):
        self.assertEqual(self.ok(self.c.get("/api/me")), {"name": None})
        self.assertEqual(self.c.post("/api/me/keep", json={"token": self.token()}).status_code, 401)
        r = self.c.post("/api/login/new", json=self.WHO)
        self.ok(r)
        cookie = r.headers["set-cookie"].lower()
        for must in ("httponly", "samesite=lax", "path=/api"):
            self.assertIn(must, cookie)
        self.assertIn("secure", self.c.post("/api/login", json=self.WHO, headers={"x-forwarded-proto": "https"}).headers["set-cookie"].lower())
        self.ok(self.c.post("/api/login", json=self.WHO))
        raman = self.who("Raman")["token"]
        for _ in range(2):  # keeping a page twice keeps it once
            self.ok(self.c.post("/api/me/keep", json={"token": self.token()}))
            self.ok(self.c.post("/api/me/keep", json={"token": raman, "as_member": True}))
        made = self.ok(self.c.post("/api/groups", json={"name": "Made while logged in", "lang": "hi-IN", "members": []}))["token"]
        me = self.ok(self.c.get("/api/me"))
        self.assertEqual((me["name"], {g["token"] for g in me["groups"]}, [x["token"] for x in me["letters"]]), ("Meena K", {self.token(), made}, [raman]))
        self.ok(self.c.post("/api/me/drop", json={"token": made}))
        self.ok(self.c.post("/api/logout"))
        self.assertEqual(self.ok(self.c.get("/api/me")), {"name": None})
        self.ok(self.c.get(self.g))  # the link never needed a login
        self.ok(self.c.post("/api/login", json={"name": "  meena   K ", "password": self.WHO["password"]}))  # another phone, typed another way
        self.assertEqual([g["token"] for g in self.ok(self.c.get("/api/me"))["groups"]], [self.token()])
        self.ok(self.c.delete("/api/me"))
        self.assertEqual(self.ok(self.c.get("/api/me")), {"name": None})
        self.assertEqual([len(store.rows(f"SELECT * FROM {t}")) for t in ("logins", "sessions", "kept")], [0, 0, 0])
        self.ok(self.c.get(self.g))  # and deleting the login deletes nothing else

    def test_passwords_are_not_stored_or_guessable(self):
        for name, password in (("Al", "long enough"), ("Meena", "short"), ("Meenakshi", "MEENAKSHI")):
            self.assertEqual(self.c.post("/api/login/new", json={"name": name, "password": password}).status_code, 422)
        self.ok(self.c.post("/api/login/new", json=self.WHO))
        self.assertEqual(self.c.post("/api/login/new", json=self.WHO | {"name": "MEENA K"}).status_code, 409)
        row = store.one("SELECT * FROM logins")
        self.assertNotIn(self.WHO["password"], str(row))
        self.assertNotIn(self.c.cookies[login.COOKIE], str(store.rows("SELECT * FROM sessions")))
        wrong = [self.c.post("/api/login", json=self.WHO | {"password": f"guess number {i}"}) for i in range(login.TRIES + 1)]
        self.assertEqual([r.status_code for r in wrong], [401] * login.TRIES + [429])
        self.assertEqual(self.c.post("/api/login", json=self.WHO).status_code, 429)  # even the right one has to wait now
        login._wrong.clear()
        self.assertEqual(self.c.post("/api/login", json={"name": "Nobody here", "password": "long enough"}).json()["say"], wrong[0].json()["say"])
        self.ok(self.c.post("/api/login", json=self.WHO))

    def test_a_deleted_group_leaves_the_list(self):
        self.ok(self.c.post("/api/login/new", json=self.WHO))
        self.ok(self.c.post("/api/me/keep", json={"token": self.token()}))
        self.ok(self.c.delete(self.g))
        self.assertEqual(self.ok(self.c.get("/api/me"))["groups"], [])
        self.g = "/api/g/" + self.ok(self.c.post("/api/groups", json={"name": "Next", "lang": "hi-IN", "members": PEOPLE}))["token"]

    def test_only_the_example_can_be_seen_through_other_eyes(self):
        x = self.ok(self.c.post("/api/example"))
        self.assertEqual([p["name"].split()[0] for p in x["people"]], ["Meena", "Suresh", "Farida", "Raman"])
        cast = self.ok(self.c.get("/api/m/" + x["people"][3]["token"]))["cast"]
        self.assertEqual((cast["organiser"], len(cast["people"])), (x["token"], 4))
        self.assertIsNone(self.ok(self.c.get("/api/m/" + self.who("Raman")["token"]))["cast"])  # a real member never gets anybody else's link

    def test_the_whole_recording_is_for_the_organiser(self):
        x = self.ok(self.c.post("/api/example"))
        mid = next(m["id"] for m in self.ok(self.c.get("/api/g/" + x["token"]))["meetings"] if m["cloth"])
        r = self.c.get(f"/api/g/{x['token']}/recording/{mid}.mp3", headers={"Range": "bytes=1000-1099"})
        self.assertEqual((r.status_code, len(r.content)), (206, 100))
        self.assertEqual(self.c.get(f"{self.g}/recording/{mid}.mp3").status_code, 404)
        self.assertEqual(self.c.get(f"/api/m/{x['people'][3]['token']}/recording/{mid}.mp3").status_code, 404)


class Words(unittest.TestCase):
    def test_every_page_is_ready_in_every_language(self):
        want = words.strings()
        self.assertGreater(len(want), 250)
        for lang in config.LANGS:
            if lang != "en-IN":
                have = json.loads((words.OUT / f"{lang}.json").read_text(encoding="utf-8"))
                self.assertEqual([s for s in want if s not in have or not words.fits(s, have[s], lang)], [], lang)


if __name__ == "__main__":
    unittest.main()
