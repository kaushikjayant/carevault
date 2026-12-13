"""SQLite storage (stdlib only). One file DB: CAREVAULT_DB (default ./carevault.db)."""
import json
import os
import sqlite3
import threading
import time

_LOCK = threading.RLock()
_CONN = {}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT, provider TEXT NOT NULL DEFAULT 'local',
  pw TEXT, role TEXT NOT NULL DEFAULT 'patient', license TEXT, specialty TEXT, verified INTEGER NOT NULL DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id), name TEXT NOT NULL, dob TEXT, sex TEXT,
  age INTEGER, city TEXT, lat REAL, lon REAL, created REAL);
CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
  date TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL, data TEXT NOT NULL, source TEXT, created REAL);
CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, record_id INTEGER REFERENCES records(id) ON DELETE CASCADE, patient_id INTEGER NOT NULL,
  name TEXT, mime TEXT, path TEXT NOT NULL, created REAL);
CREATE TABLE IF NOT EXISTS shares(patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE, doctor_id INTEGER NOT NULL REFERENCES users(id),
  created REAL, PRIMARY KEY(patient_id, doctor_id));
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts REAL, user_id INTEGER, patient_id INTEGER, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS insights(patient_id INTEGER PRIMARY KEY, data TEXT, created REAL);
"""


def path():
    return os.environ.get("CAREVAULT_DB", os.path.join(os.getcwd(), "carevault.db"))


def conn():
    p = path()
    with _LOCK:
        c = _CONN.get(p)
        if c is None:
            c = sqlite3.connect(p, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            c.executescript(SCHEMA)
            _CONN[p] = c
        return c


def q(sql, args=()):
    with _LOCK:
        cur = conn().execute(sql, args)
        conn().commit()
        return cur


def one(sql, args=()):
    r = q(sql, args).fetchone()
    return dict(r) if r else None


def all_(sql, args=()):
    return [dict(r) for r in q(sql, args).fetchall()]


def insert(table, **kw):
    cols = ",".join(kw)
    cur = q(f"INSERT INTO {table}({cols}) VALUES({','.join('?' * len(kw))})", tuple(kw.values()))
    return cur.lastrowid


def audit(user_id, patient_id, action, detail=""):
    insert("audit", ts=time.time(), user_id=user_id, patient_id=patient_id, action=action, detail=detail)


def record_row(r):
    d = json.loads(r["data"])
    d.update(id=r["id"], date=r["date"], kind=r["kind"], title=r["title"], patient_id=r["patient_id"])
    return d


def reset_for_tests():
    p = path()
    with _LOCK:
        c = _CONN.pop(p, None)
        if c:
            c.close()
