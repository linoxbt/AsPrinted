"""Runs started from the public page. Only the public sample files can be chosen, never an upload.

The Free plan fits one fork at a time, so runs wait in a SQLite queue and one worker takes them in order.
"""
import json
import secrets
import shutil
import sqlite3
import threading
import time
from pathlib import Path

from . import forks, jobs

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples" / "publisher"
# Kept off the page: 60685.pub looks like a real person's CV, and page two of SampleBrochure.pub
# shows a painting that is still in copyright.
NOT_SHOWN = {"60685.pub", "SampleBrochure.pub"}
DATA = Path.home() / "data"
MAX_WAITING = 4
# Forks don't carry the template's spend limit, so the public page caps how many it starts in a day.
PER_DAY = 120
KEEP_RUNS = 60
FILES = ("hidden-picture.png", "plain-page1.png", "rescued-page1.png", "rescued.pdf", "rescued.odg", "receipt.json")

wake = threading.Event()
write = threading.Lock()


class Busy(RuntimeError):
    pass


def samples():
    return sorted((p.name for p in SAMPLES.glob("*.pub") if p.name not in NOT_SHOWN), key=str.lower)


def db():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DATA / "runs.db", timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("""create table if not exists runs (id text primary key, file text, status text, created real,
                   started real, finished real, lines text default '[]', receipt text, error text)""")
    return con


def folder(run_id):
    return DATA / "runs" / run_id


def submit(file):
    if file not in samples():
        raise ValueError("Pick one of the sample files on the page.")
    with write, db() as con:
        waiting = con.execute("select count(*) from runs where status in ('queued', 'running')").fetchone()[0]
        if waiting > MAX_WAITING:
            raise Busy(f"{waiting} files are already waiting. Each takes about two minutes, so try again in a few minutes.")
        today = used_today(con)
        if today >= PER_DAY:
            raise Busy(f"The page has checked {today} files in the last 24 hours, which is its daily limit. Try again later.")
        run_id = secrets.token_hex(6)
        con.execute("insert into runs (id, file, status, created) values (?, ?, 'queued', ?)", (run_id, file, time.time()))
    wake.set()
    return run_id


def used_today(con=None):
    with (con or db()) as c:
        return c.execute("select count(*) from runs where created > ?", (time.time() - 86400,)).fetchone()[0]


def summary(receipt):
    keep = ("file", "sha256", "libreoffice", "stamp", "why", "tries", "seconds", "missing_fonts")
    out = {k: receipt[k] for k in keep if k in receipt}
    for side in ("before", "after"):
        if side in receipt:
            m = receipt[side]
            out[side] = {"page_one": m["page_one"], "pages": len(m["pages"]), "collision_pct": m["collision_pct"],
                         "covered_pct": m["covered_pct"],
                         "words_lost": m["words_lost"] and {k: m["words_lost"][k] for k in ("missing", "stored")}}
    return out


def get(run_id):
    with db() as con:
        row = con.execute("select * from runs where id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        ahead = con.execute("select count(*) from runs where status in ('queued', 'running') and created < ?",
                            (row["created"],)).fetchone()[0]
    run = dict(row)
    run["lines"] = json.loads(run["lines"])
    run["receipt"] = json.loads(run["receipt"]) if run["receipt"] else None
    run["ahead"] = ahead if run["status"] == "queued" else 0
    run["files"] = [f for f in FILES if (folder(run_id) / f).exists()] if run["status"] == "done" else []
    return run


def recent(limit=10):
    with db() as con:
        rows = con.execute("select id, file, finished, receipt from runs where status = 'done' order by finished desc limit ?",
                           (limit,)).fetchall()
    return [{"id": r["id"], "file": r["file"], "finished": r["finished"], **json.loads(r["receipt"])} for r in rows]


def counts():
    """How many of the runs still kept here got each stamp."""
    with db() as con:
        rows = con.execute("select receipt from runs where status = 'done'").fetchall()
    out = {}
    for r in rows:
        word = json.loads(r["receipt"])["stamp"]
        out[word] = out.get(word, 0) + 1
    return out


def latest(file="SampleNewsletter.pub"):
    """The newest finished run of one file, so the top of the page shows a real result, not a mock-up."""
    with db() as con:
        row = con.execute("select id from runs where status = 'done' and file = ? order by finished desc limit 1", (file,)).fetchone()
    return get(row["id"]) if row else None


def say(run_id):
    def line(text):
        with write, db() as con:
            lines = json.loads(con.execute("select lines from runs where id = ?", (run_id,)).fetchone()[0])
            con.execute("update runs set lines = ? where id = ?", (json.dumps(lines + [text]), run_id))
    return line


def work_one():
    with write, db() as con:
        row = con.execute("select id, file from runs where status = 'queued' order by created limit 1").fetchone()
        if row is None:
            return False
        con.execute("update runs set status = 'running', started = ? where id = ?", (time.time(), row["id"]))
    run_id = row["id"]
    try:
        receipt = jobs.rescue(SAMPLES / row["file"], folder(run_id), say=say(run_id))
        status, error, receipt = "done", None, json.dumps(summary(receipt))
    except Exception as e:  # the visitor sees what went wrong, and the file gets no stamp
        status, error, receipt = "failed", f"The run stopped: {e}", None
    with write, db() as con:
        con.execute("update runs set status = ?, error = ?, receipt = ?, finished = ? where id = ?",
                    (status, error, receipt, time.time(), run_id))
    return True


def tidy():
    """Keep the newest results on disk. These are our own outputs, never someone's original."""
    with db() as con:
        old = [r[0] for r in con.execute("select id from runs where status in ('done', 'failed') order by finished desc limit -1 offset ?",
                                         (KEEP_RUNS,))]
        for run_id in old:
            shutil.rmtree(folder(run_id), ignore_errors=True)
            con.execute("delete from runs where id = ?", (run_id,))


def worker():
    while True:
        try:
            if not work_one():
                tidy()
                wake.wait(30)
                wake.clear()
        except Exception as e:  # keep the queue alive; the failed run already carries its own error
            print("worker:", type(e).__name__, e, flush=True)
            time.sleep(5)


def start():
    """A run that was going when the keeper stopped can't be picked up again, so it is marked as stopped."""
    with write, db() as con:
        con.execute("update runs set status = 'failed', error = 'The keeper restarted during this run. Nothing was saved.', "
                    "finished = ? where status = 'running'", (time.time(),))
    forks.sweep()
    threading.Thread(target=worker, daemon=True).start()
