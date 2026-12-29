"""When a yes counts. This is the rule Faisla is built around, and the only place it is written down.

A yes is kept as soon as it is given, but it stands in pencil until the person has shown, in their own words, that they know
what it was for. A no and a question count at once: nobody has to pass a test to object. An answer to words that the
organiser has since changed counts for nothing until it is given again.
"""
import json
from collections import Counter

from . import changes, pipeline, store
from .pipeline import sarvam

SURE = 0.6  # tried on 20 answers in English and 42 spoken in six Indian languages: no wrong one gets through, and one right one is asked to say it again

YES, PENCIL, MIXED, NO, ASK = "yes", "pencil", "mixed", "no", "ask"  # what one person's answer comes to

SLIPS = {
    "matter": "They describe a different matter from this decision",
    "amount": "The matter is right, but the amount, how often it is paid, or the date they say is different from the decision",
    "outcome": "The matter is right, but they have the result the wrong way round, such as saying it will not be done",
    "vague": "They only repeat that they agree, or say nothing that shows what it was about",
}


# ---------------------------------------------------------------- does this person know what they said yes to?
def explained(p: dict, words: str, lang: str) -> tuple[float, str, str]:
    """How surely their words fit the decision, what is different if they do not, and the words in English. Prism judges both in one call.
    The translator is not told what the decision was, or it would help them pass."""
    english = pipeline.answer_in_english(words, lang)
    ended = {"agreed": "the group agreed to it", "disputed": "people objected, so it is not settled", "open": "it was put off, so it is not settled",
             "lost": "one person or more did not understand it, so it is not settled"}[pipeline.stands(p)]
    got = sarvam.decide(f"Decision at a community meeting: {p['title']}. {p['detail']}\nHow it ended: {ended}\n"
                        f"A member was asked to say in their own words what they said yes to. They said: {english}", {
        "grasp": {"type": "noul", "instructions": "Do their words show that they know what the decision is about?", "criteria": {
            "true": "They name the same matter in their own way. It can be short, leave out details or have clumsy grammar",
            "false": "They name another matter, get the amount or the outcome wrong, or say nothing that shows what it was about, such as only repeating yes"}},
        "slip": {"type": "choice", "instructions": "They were asked to say in their own words what they said yes to. How do their words compare with the decision?",
                 "criteria": {"knows": "They name the same matter in their own way. It can be short, clumsy, conditional or leave out details", **SLIPS}}})
    sure, odds = got["grasp"]["noul"], got["slip"]["probabilities"]
    slip = "" if sure >= SURE else max(SLIPS, key=lambda k: odds.get(k, 0))
    if not slip and other_amount(p, f"{words} {english}"):
        slip = "amount"
    return round(sure, 3), slip, english


def other_amount(p: dict, said: str) -> bool:
    """A figure of 100 or more that the decision does not have. Prism once let ₹80,000 pass for ₹18,000, so figures are also compared as figures."""
    big = lambda t: {n for n in pipeline.numbers(t) if float(n) >= 100}
    right = big(f"{p['title']} {p['detail']}")
    return bool(right and big(said) - right)


# ---------------------------------------------------------------- what an answer comes to
def weigh(r: dict) -> str:
    """One settled answer to a decision, as it counts today."""
    if r["intent"] != "accept":
        return NO if r["intent"] == "disagree" else ASK
    if r["grasp"] is None or r["slip"] == "vague":
        return PENCIL
    return YES if r["grasp"] >= SURE and not r["slip"] else MIXED


def answers(p: dict, t=lambda s: s) -> list[dict]:
    """Each person's latest answer to a decision, with what it comes to. One given before the organiser changed the words is marked `old`.
    When the same words only got the Agreed stamp, "Yes, it should" still says yes to them, and nobody is asked twice."""
    before = changes.of_item("point", p)["before"]
    changed = max((b["on"] for b in before if not (p["status"] == "agreed" and b["title"] == p["title"])), default=0)
    return [{"id": r["id"], "member_id": r["member_id"], "name": r["name"], "intent": r["intent"], "counts": weigh(r), "old": r["created"] < changed,
             "said": t(r["english"]), "words": r["text"], "shape": json.loads(r["shape"] or "[]"), "voice": bool(r["voice"]), "here": bool(r["here"]),
             "back": t(r["back_english"]), "back_words": r["back"], "slip": r["slip"]} for r in store.rows(
        "SELECT r.*,r.voice IS NOT NULL AS voice,b.name FROM replies r JOIN members b ON b.id=r.member_id "
        "WHERE r.id IN (SELECT max(id) FROM replies WHERE point_id=? AND settled=1 GROUP BY member_id) ORDER BY b.id", p["id"])]


def standing(p: dict) -> list[dict]:
    """The answers to the words as they are now."""
    return [a for a in answers(p) if not a["old"]]


def tally(given: list[dict], people: int) -> dict:
    """How many said what. Only `yes` inks the Agreed stamp, and only when nothing else is left."""
    now = Counter(a["counts"] for a in given if not a["old"])
    return {"yes": now[YES], "pencil": now[PENCIL] + now[MIXED], "no": now[NO], "ask": now[ASK], "left": people - sum(now.values())}


# ---------------------------------------------------------------- what the organiser has to act on
def contested(gid: int) -> list[dict]:
    """Decisions stamped as agreed in the room that somebody has since said no to."""
    out = []
    for p in store.rows("SELECT p.* FROM points p JOIN meetings m ON m.id=p.meeting_id WHERE m.group_id=? AND p.status='agreed' AND m.status='ready' ORDER BY m.held_on,p.id", gid):
        if no := [a["name"] for a in standing(p) if a["counts"] == NO]:
            out.append({"title": p["title"], "no": no})
    return out


def to_talk_to(gid: int, t) -> list[dict]:
    """Who asked something about a decision, and who said yes to something else. On the page of the meeting alone, nobody would see it until they went looking."""
    out = []
    for p in store.rows(f"SELECT p.* FROM points p JOIN meetings m ON m.id=p.meeting_id WHERE m.group_id=? AND {store.SHARED} "
                        "AND EXISTS (SELECT 1 FROM replies r WHERE r.point_id=p.id AND r.settled=1 AND (r.intent='question' OR r.back!='')) ORDER BY m.held_on DESC,p.id", gid):
        out += [{"name": a["name"], "why": a["counts"], "said": a["back"] if a["counts"] == MIXED else a["said"], "title": t(p["title"]), "meeting_id": p["meeting_id"], "point_id": p["id"]}
                for a in answers(p, t) if a["counts"] in (ASK, MIXED) and not a["old"]]
    return out[:6]
