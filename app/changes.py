"""What the organiser changed after a meeting was sent. Members see it on their own page, so a record cannot be altered quietly.

Nothing is kept about the draft: the organiser is meant to correct that. Once the letters are out there is one row per item and
letter: what members were told, and what it says now. Putting something back before the next letter leaves no row.
A removed item has no id any more, because SQLite may give the same id to the next one, so its rows are kept under 0."""
import json
import time

from . import store

FIELDS = {"point": ("title", "status"), "promise": ("task", "due", "due_date", "member_id")}
TABLE = {"point": "points", "promise": "promises"}


def _said(kind: str, item: dict) -> str:
    return json.dumps({k: item[k] for k in FIELDS[kind]}, ensure_ascii=False)


def sent(meeting_id: int) -> bool:
    return bool(store.one(f"SELECT 1 FROM meetings m WHERE m.id=? AND {store.SHARED}", meeting_id))


def _row(group_id: int, meeting_id: int, kind: str, item_id: int, was: str | None, now: str | None) -> None:
    store.insert("changes", group_id=group_id, meeting_id=meeting_id, kind=kind, item_id=item_id, was=was, now=now, created=time.time())


def added(group_id: int, kind: str, item_id: int) -> None:
    item = store.one(f"SELECT * FROM {TABLE[kind]} WHERE id=?", item_id)
    if sent(item["meeting_id"]):
        _row(group_id, item["meeting_id"], kind, item_id, None, _said(kind, item))


def edited(group_id: int, kind: str, old: dict) -> None:
    """Call it after the edit, with the item as it was before."""
    was, now = _said(kind, old), _said(kind, store.one(f"SELECT * FROM {TABLE[kind]} WHERE id=?", old["id"]))
    if was == now or not sent(old["meeting_id"]):
        return
    draft = store.one("SELECT * FROM changes WHERE kind=? AND item_id=? AND sent=0", kind, old["id"])
    if not draft:
        _row(group_id, old["meeting_id"], kind, old["id"], was, now)
    elif draft["was"] == now:
        store.run("DELETE FROM changes WHERE id=?", draft["id"])
    else:
        store.update("changes", draft["id"], now=now, created=time.time())


def removed(group_id: int, kind: str, old: dict) -> None:
    """A decision is remembered as it was first sent. A job is remembered once for each person who had it, so nobody loses one without a word."""
    rows = store.rows("SELECT * FROM changes WHERE kind=? AND item_id=? ORDER BY id", kind, old["id"])
    store.run("DELETE FROM changes WHERE kind=? AND item_id=?", kind, old["id"])
    if not sent(old["meeting_id"]):
        return
    told = [r["was"] for r in rows if r["was"]] + ([] if any(not r["sent"] for r in rows) else [_said(kind, old)])
    once = {} if kind == "promise" else {None: told[0]} if told else {}
    if kind == "promise":
        for t in told:
            once.setdefault(json.loads(t)["member_id"], t)
    for t in once.values():
        _row(group_id, old["meeting_id"], kind, 0, t, None)


def letters_written(meeting_id: int) -> None:
    store.run("UPDATE changes SET sent=1 WHERE meeting_id=?", meeting_id)


def meeting_deleted(m: dict, was_sent: bool) -> None:
    """Deleting a meeting really deletes it. All that stays is that there was one on that day, for the people who had its letter."""
    store.run("DELETE FROM changes WHERE meeting_id=?", m["id"])
    if was_sent and m["source"] == "audio":
        _row(m["group_id"], m["id"], "meeting", 0, json.dumps({"held_on": m["held_on"]}), None)


# ---------------------------------------------------------------- reading it back
def of_item(kind: str, item: dict) -> dict:
    """`before`: what this said in earlier letters. `added`: when it was put in, if that was after the first letters."""
    now, seen, before, new = _said(kind, item), set(), [], None
    for r in store.rows("SELECT * FROM changes WHERE kind=? AND item_id=? ORDER BY id", kind, item["id"]):
        if not r["was"]:
            new = r["created"]
        elif r["was"] != now and r["was"] not in seen:
            seen.add(r["was"])
            before.append(json.loads(r["was"]) | {"on": r["created"]})
    return {"before": before, "added": new}


def gone(meeting_id: int, kind: str) -> list[dict]:
    return [json.loads(r["was"]) | {"on": r["created"]} for r in store.rows(
        "SELECT * FROM changes WHERE meeting_id=? AND kind=? AND item_id=0 ORDER BY id", meeting_id, kind)]


def job_for(p: dict, member_id: int) -> dict:
    """The same, as the person doing the job should see it: earlier wordings of their own job, or the day it was passed to them."""
    h = of_item("promise", p)
    mine = [b for b in h["before"] if b["member_id"] == member_id]
    passed = [b["on"] for b in h["before"] if b["member_id"] != member_id]
    return {"before": mine, "given": h["added"] or (passed[-1] if passed and not mine else None)}


def jobs_lost(member_id: int, group_id: int) -> list[dict]:
    """Jobs this person was told were theirs, and are not any more."""
    out = {}
    for r in store.rows("SELECT c.*,p.member_id AS owner FROM changes c LEFT JOIN promises p ON p.id=c.item_id "
                        "WHERE c.group_id=? AND c.kind='promise' AND c.was IS NOT NULL ORDER BY c.id", group_id):
        was = json.loads(r["was"])
        if was["member_id"] == member_id and r["owner"] != member_id:
            out[r["item_id"] or -r["id"]] = {"task": was["task"], "on": r["created"], "moved": bool(r["item_id"])}
    return list(out.values())[-10:]


def meetings_lost(group_id: int) -> list[dict]:
    return [json.loads(r["was"]) | {"on": r["created"]} for r in store.rows(
        "SELECT * FROM changes WHERE group_id=? AND kind='meeting' ORDER BY id DESC LIMIT 5", group_id)]


def texts(meeting_id: int) -> list[str]:
    """Earlier wordings, so they are shown in the reader's language too."""
    out = []
    for r in store.rows("SELECT was FROM changes WHERE meeting_id=? AND was IS NOT NULL AND kind!='meeting'", meeting_id):
        x = json.loads(r["was"])
        out += [x.get("title"), x.get("task"), None if x.get("due_date") else x.get("due")]
    return [t for t in out if t]
