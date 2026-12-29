"""SQLite storage. One connection per thread, autocommit, rows as dicts."""
import secrets
import sqlite3
import threading
import time

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups(
  id INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  lang TEXT NOT NULL DEFAULT 'hi-IN', example INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS members(
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
  token TEXT UNIQUE NOT NULL, name TEXT NOT NULL, lang TEXT NOT NULL, about TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS meetings(
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
  title TEXT NOT NULL, held_on TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'audio',
  status TEXT NOT NULL, failed_step TEXT, error TEXT, audio TEXT, seconds REAL NOT NULL DEFAULT 0,
  num_speakers INTEGER, stt_job TEXT, stale INTEGER NOT NULL DEFAULT 0, lines TEXT NOT NULL DEFAULT '[]', voices TEXT NOT NULL DEFAULT '{}',
  created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS points(
  id INTEGER PRIMARY KEY, meeting_id INTEGER NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
  title TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', status TEXT NOT NULL, sure REAL NOT NULL DEFAULT 1,
  check_note TEXT NOT NULL DEFAULT '', first INTEGER NOT NULL, last INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS promises(
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
  meeting_id INTEGER NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
  member_id INTEGER REFERENCES members(id) ON DELETE SET NULL,
  task TEXT NOT NULL, due TEXT NOT NULL DEFAULT '', due_date TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending', accepted REAL NOT NULL DEFAULT 1,
  first INTEGER NOT NULL, last INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS updates(
  id INTEGER PRIMARY KEY, promise_id INTEGER NOT NULL REFERENCES promises(id) ON DELETE CASCADE,
  meeting_id INTEGER REFERENCES meetings(id) ON DELETE CASCADE,
  state TEXT NOT NULL, first INTEGER, last INTEGER, note TEXT NOT NULL DEFAULT '', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS briefs(
  id INTEGER PRIMARY KEY, meeting_id INTEGER NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
  member_id INTEGER REFERENCES members(id) ON DELETE CASCADE, lang TEXT NOT NULL,
  text TEXT NOT NULL, english TEXT NOT NULL, audio TEXT);
CREATE TABLE IF NOT EXISTS summaries(
  meeting_id INTEGER NOT NULL REFERENCES meetings(id) ON DELETE CASCADE, lang TEXT NOT NULL,
  source TEXT NOT NULL, text TEXT NOT NULL, PRIMARY KEY(meeting_id, lang));
CREATE TABLE IF NOT EXISTS replies(
  id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  point_id INTEGER REFERENCES points(id) ON DELETE CASCADE,
  promise_id INTEGER REFERENCES promises(id) ON DELETE CASCADE,
  text TEXT NOT NULL, english TEXT NOT NULL, intent TEXT NOT NULL, sure REAL NOT NULL,
  settled INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, shape TEXT NOT NULL DEFAULT '', voice BLOB,
  here INTEGER NOT NULL DEFAULT 0, back TEXT NOT NULL DEFAULT '', back_english TEXT NOT NULL DEFAULT '', grasp REAL, slip TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS asked(
  point_id INTEGER NOT NULL REFERENCES points(id) ON DELETE CASCADE, lang TEXT NOT NULL,
  source TEXT NOT NULL, voice BLOB NOT NULL, PRIMARY KEY(point_id, lang));
CREATE TABLE IF NOT EXISTS changes(
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
  meeting_id INTEGER NOT NULL, kind TEXT NOT NULL, item_id INTEGER NOT NULL,
  was TEXT, now TEXT, sent INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS vectors(
  point_id INTEGER UNIQUE REFERENCES points(id) ON DELETE CASCADE, promise_id INTEGER UNIQUE REFERENCES promises(id) ON DELETE CASCADE,
  source TEXT NOT NULL, v BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE, lang TEXT NOT NULL,
  audio TEXT NOT NULL, text TEXT NOT NULL, job TEXT, status TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS spoken(
  message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE, lang TEXT NOT NULL,
  text TEXT NOT NULL, audio TEXT, own INTEGER NOT NULL, PRIMARY KEY(message_id, lang));
CREATE TABLE IF NOT EXISTS translations(lang TEXT, source TEXT, text TEXT NOT NULL, PRIMARY KEY(lang, source));
CREATE TABLE IF NOT EXISTS logins(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, key TEXT UNIQUE NOT NULL, pass TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  id TEXT PRIMARY KEY, login_id INTEGER NOT NULL REFERENCES logins(id) ON DELETE CASCADE, until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS kept(
  login_id INTEGER NOT NULL REFERENCES logins(id) ON DELETE CASCADE,
  group_id INTEGER REFERENCES groups(id) ON DELETE CASCADE, member_id INTEGER REFERENCES members(id) ON DELETE CASCADE,
  UNIQUE(login_id, group_id), UNIQUE(login_id, member_id));
CREATE TABLE IF NOT EXISTS plans(
  group_id INTEGER PRIMARY KEY REFERENCES groups(id) ON DELETE CASCADE,
  status TEXT NOT NULL, steps TEXT NOT NULL, items TEXT NOT NULL, source TEXT NOT NULL, made REAL NOT NULL);
CREATE TABLE IF NOT EXISTS usage(day TEXT, kind TEXT, n INTEGER NOT NULL, PRIMARY KEY(day, kind));
"""

_local = threading.local()


def db() -> sqlite3.Connection:
    c = getattr(_local, "c", None)
    if c is None:
        c = sqlite3.connect(config.DATA / "faisla.db", timeout=20, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA secure_delete=ON")  # a voice someone takes back is wiped, not just unlisted
        _local.c = c
    return c


def init() -> None:
    db().executescript(SCHEMA)
    have = {r["name"] for r in rows("PRAGMA table_info(replies)")}
    for name, kind in (("shape", "TEXT NOT NULL DEFAULT ''"), ("voice", "BLOB"), ("here", "INTEGER NOT NULL DEFAULT 0"), ("back", "TEXT NOT NULL DEFAULT ''"),
                       ("back_english", "TEXT NOT NULL DEFAULT ''"), ("grasp", "REAL"), ("slip", "TEXT NOT NULL DEFAULT ''")):  # a database from before answers were signed
        if name not in have:
            run(f"ALTER TABLE replies ADD COLUMN {name} {kind}")


def rows(sql: str, *args) -> list[dict]:
    return [dict(r) for r in db().execute(sql, args).fetchall()]


def one(sql: str, *args) -> dict | None:
    r = db().execute(sql, args).fetchone()
    return dict(r) if r else None


def run(sql: str, *args) -> int:
    cur = db().execute(sql, args)
    return cur.lastrowid


def insert(table: str, **v) -> int:
    return run(f"INSERT INTO {table}({','.join(v)}) VALUES({','.join('?' * len(v))})", *v.values())


def update(table: str, id_: int, **v) -> None:
    run(f"UPDATE {table} SET {','.join(k + '=?' for k in v)} WHERE id=?", *v.values(), id_)


# A meeting stays visible to members while its notes are being remade, or if remaking them fails.
SHARED = "(m.status='ready' OR (m.status IN ('publishing','error') AND EXISTS(SELECT 1 FROM briefs x WHERE x.meeting_id=m.id)))"


def token() -> str:
    return secrets.token_urlsafe(16)


def spend(kind: str, limit: int) -> bool:
    """Count one use against today's shared cap. False when the cap is reached."""
    day = time.strftime("%Y-%m-%d")
    cur = db().execute(
        "INSERT INTO usage VALUES(?,?,1) ON CONFLICT(day,kind) DO UPDATE SET n=n+1 WHERE n<?", (day, kind, limit))
    return cur.rowcount > 0
