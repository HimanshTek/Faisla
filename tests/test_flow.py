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
os.environ |= {"VOICE_AGENT_ORG": "org1", "VOICE_AGENT_WORKSPACE": "space1", "VOICE_AGENT_APP": "agent1", "VOICE_AGENT_URL": BASE + "/api/app-runtime", "TALKS_PER_DAY": "2",
               "SARVAM_API_KEY": "test-key", "SARVAM_BASE_URL": BASE, "FAISLA_DATA": str(TMP), "POLL_SECONDS": "0.05", "SARVAM_RATE": "1000",
               "MAX_MINUTES": "4", "MEETINGS_PER_DAY": "500", "VOICE_REPLIES_PER_DAY": "500"}

from fastapi.testclient import TestClient  # noqa: E402

from app import config, login, pipeline, store, words  # noqa: E402
from app.main import app  # noqa: E402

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
        for t in ("groups", "members", "meetings", "points", "promises", "updates", "briefs", "summaries", "replies", "vectors", "messages", "spoken", "changes"):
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
        self.assertEqual(first()["objections"], [])
        self.ok(self.c.post(f"{suresh}/reply/{r['id']}/confirm", json={"intent": "disagree"}))
        self.assertEqual(first()["objections"][0]["name"], "Suresh Gowda")
        self.assertEqual(first()["status"], "agreed")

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
        r["words"] = words + [{"text": "other", "start": 5.2, "end": 5.6}]
        self.assertEqual(len(pipeline.to_lines(r)), 1)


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


class Languages(Base):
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
        self.assertNotIn("test-key", json.dumps(r))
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
        page = (config.ROOT / "static" / "home.js").read_text(encoding="utf-8")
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
