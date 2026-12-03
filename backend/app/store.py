"""Job history in SQLite."""
import json
import sqlite3
import time
from contextlib import closing

from . import config

DB = config.DATA / "studio.db"


def _query(sql, args=()):
    with closing(sqlite3.connect(DB, timeout=20)) as db, db:
        return db.execute(sql, args).fetchall()


def init():
    _query("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, created REAL, data TEXT)")
    _query("CREATE TABLE IF NOT EXISTS usage (created REAL, who TEXT)")
    for job in all_jobs():  # jobs cut off by closing the server
        if job["status"] in ("queued", "running"):
            update(job["id"], status="failed", stage="Stopped",
                   error="The server was closed while this video was being made. Please try again.")


def create(job_id, **fields):
    data = {"id": job_id, "created": time.time(), **fields}
    _query("INSERT INTO jobs VALUES (?,?,?)", (job_id, data["created"], json.dumps(data)))
    return data


def get(job_id):
    rows = _query("SELECT data FROM jobs WHERE id=?", (job_id,))
    return json.loads(rows[0][0]) if rows else None


def update(job_id, **fields):
    data = get(job_id)
    if data:
        data.update(fields)
        _query("UPDATE jobs SET data=? WHERE id=?", (json.dumps(data), job_id))


def all_jobs():
    return [json.loads(r[0]) for r in _query("SELECT data FROM jobs ORDER BY created DESC")]


def delete(job_id):
    _query("DELETE FROM jobs WHERE id=?", (job_id,))


def record_use(who):
    _query("DELETE FROM usage WHERE created<?", (time.time() - 86400,))
    _query("INSERT INTO usage VALUES (?,?)", (time.time(), who))


def uses_today(who=None):
    """Kept separately from jobs, so deleting a video does not reset the daily limit."""
    sql, args = "SELECT COUNT(*) FROM usage WHERE created>?", [time.time() - 86400]
    if who:
        sql += " AND who=?"
        args.append(who)
    return _query(sql, args)[0][0]
