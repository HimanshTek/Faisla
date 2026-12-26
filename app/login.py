"""An optional login. It holds nothing but links: the registers and letters a person already had a private link to.

A login never opens anything by itself, and nobody needs one. It is for finding your pages again on another phone. The password
is kept only as a salted scrypt hash, and the browser gets a random key in a cookie that scripts cannot read.
"""
import hashlib
import hmac
import secrets
import threading
import time
import unicodedata

from . import store

COOKIE, DAYS, SHORTEST = "faisla_login", 30, 8
TRIES, WINDOW = 8, 15 * 60  # wrong passwords for one name, or from one address, before a pause
_wrong: dict[str, list[float]] = {}
_lock, _hashing = threading.Lock(), threading.Semaphore(4)  # each hash takes 16 MB, so only a few at a time


def key_of(name: str) -> str:
    """Meena, meena and MEENA are one login, in any script."""
    return unicodedata.normalize("NFKC", " ".join(name.split())).casefold()


def _hash(password: str, salt: bytes) -> bytes:
    with _hashing:
        return hashlib.scrypt(unicodedata.normalize("NFKC", password).encode(), salt=salt, n=2**14, r=8, p=1)


def _sealed(password: str) -> str:
    salt = secrets.token_bytes(16)
    return salt.hex() + ":" + _hash(password, salt).hex()


_NOBODY = secrets.token_hex(16) + ":" + "00" * 64


def tired(*who: str) -> bool:
    """True when too many wrong passwords came for this name or from this address."""
    now = time.time()
    with _lock:
        for w in list(_wrong):
            _wrong[w] = [t for t in _wrong[w] if t > now - WINDOW]
            if not _wrong[w]:
                del _wrong[w]
        return any(len(_wrong.get(w, ())) >= TRIES for w in who)


def _missed(*who: str) -> None:
    with _lock:
        for w in who:
            _wrong.setdefault(w, []).append(time.time())


def make(name: str, password: str) -> int | None:
    """None when somebody already has this name."""
    if store.one("SELECT 1 FROM logins WHERE key=?", key_of(name)):
        return None
    try:
        return store.insert("logins", name=" ".join(name.split()), key=key_of(name), **{"pass": _sealed(password)}, created=time.time())
    except store.sqlite3.IntegrityError:  # two people chose it at the same moment
        return None


def check(name: str, password: str, *who: str) -> int | None:
    r = store.one("SELECT id,pass FROM logins WHERE key=?", key_of(name))
    salt, want = (r["pass"] if r else _NOBODY).split(":")  # an unknown name takes just as long as a wrong password
    if hmac.compare_digest(_hash(password, bytes.fromhex(salt)), bytes.fromhex(want)) and r:
        return r["id"]
    _missed(*who)
    return None


def _id(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def begin(login: int) -> str:
    key = secrets.token_urlsafe(32)
    store.run("DELETE FROM sessions WHERE until<?", time.time())
    store.insert("sessions", id=_id(key), login_id=login, until=time.time() + DAYS * 86400)
    return key


def who(key: str | None) -> dict | None:
    return store.one("SELECT l.id,l.name FROM sessions s JOIN logins l ON l.id=s.login_id WHERE s.id=? AND s.until>?", _id(key), time.time()) if key else None


def end(key: str | None) -> None:
    if key:
        store.run("DELETE FROM sessions WHERE id=?", _id(key))


def keep(login: int, **what) -> None:
    """keep(login, group_id=3) or keep(login, member_id=7)."""
    (k, v), = what.items()
    store.run(f"INSERT OR IGNORE INTO kept(login_id,{k}) VALUES(?,?)", login, v)


def drop(login: int, **what) -> None:
    (k, v), = what.items()
    store.run(f"DELETE FROM kept WHERE login_id=? AND {k}=?", login, v)


def pages(login: int) -> dict:
    """What this person kept, with what is waiting for them in each."""
    groups = store.rows("SELECT g.token,g.name,(SELECT COUNT(*) FROM promises p WHERE p.group_id=g.id AND p.status='pending') AS pending,"
                        "(SELECT COUNT(*) FROM meetings m WHERE m.group_id=g.id AND m.status IN ('naming','review','error')) AS waiting "
                        "FROM kept k JOIN groups g ON g.id=k.group_id WHERE k.login_id=? ORDER BY k.rowid DESC", login)
    letters = store.rows("SELECT b.token,b.name,b.lang,g.name AS group_name,(SELECT COUNT(*) FROM promises p JOIN meetings m ON m.id=p.meeting_id "
                         f"WHERE p.member_id=b.id AND p.status='pending' AND {store.SHARED}) AS jobs "
                         "FROM kept k JOIN members b ON b.id=k.member_id JOIN groups g ON g.id=b.group_id WHERE k.login_id=? ORDER BY k.rowid DESC", login)
    return {"groups": groups, "letters": letters}
