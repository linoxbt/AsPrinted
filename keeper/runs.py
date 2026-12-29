"""The run queue. The public page can only start the public sample files. Uploads and Box files come from the
desk, which stays behind Fly's sign-in, and their runs are never shown on the public page.

The Free plan fits one fork at a time, so every run waits in one SQLite queue and one worker takes them in order.
"""
import json
import secrets
import shutil
import sqlite3
import threading
import time
from pathlib import Path

import httpx

from . import box, forks, inbox, jobs, search

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples" / "publisher"
# Kept off the page: 60685.pub looks like a real person's CV, and page two of SampleBrochure.pub
# shows a painting that is still in copyright.
NOT_SHOWN = {"60685.pub", "SampleBrochure.pub"}
DATA = Path.home() / "data"
MAX_WAITING = 4
MAX_UPLOAD = 25 * 1024 * 1024  # the bench takes up to 25 MB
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
    # Kept apart from runs, which tidy() trims: a Box file is rescued once for each version of it.
    con.execute("""create table if not exists rescued (box_id text, sha1 text, run_id text, stamp text, finished real,
                   primary key (box_id, sha1))""")
    have = {r[1] for r in con.execute("pragma table_info(runs)")}
    if "source" not in have:
        con.execute("alter table runs add column source text default 'sample'")
        con.execute("alter table runs add column box_id text")
    return con


def folder(run_id):
    return DATA / "runs" / run_id


def queue(file, source="sample", box_id=None, data=None):
    with write, db() as con:
        waiting = con.execute("select count(*) from runs where status in ('queued', 'running') and source != 'blind'").fetchone()[0]
        if waiting > MAX_WAITING and source not in ("blind", "proof"):
            raise Busy(f"{waiting} files are already waiting. Each takes {typical() or 'a minute or two'}, so try again in a few minutes.")
        today = used_today(con)
        if today >= PER_DAY:
            raise Busy(f"{today} files were checked in the last 24 hours, which is the daily limit. Try again later.")
        run_id = secrets.token_hex(6)
        if data is not None:
            upload(run_id).parent.mkdir(parents=True, exist_ok=True)
            upload(run_id).write_bytes(data)
        con.execute("insert into runs (id, file, status, created, source, box_id) values (?, ?, 'queued', ?, ?, ?)",
                    (run_id, file, time.time(), source, box_id))
    wake.set()
    return run_id


def submit(file):
    if file not in samples():
        raise ValueError("Pick one of the sample files on the page.")
    return queue(file)


def submit_upload(name, data):
    """The bytes are kept sealed until the bench takes them. The keeper never opens them."""
    name = Path(name.replace("\\", "/")).name.strip()
    if not name.lower().endswith(".pub"):
        raise ValueError(f"{name or 'That file'} is not a Publisher file. Pick a file whose name ends in .pub.")
    if not data:
        raise ValueError(f"{name} is empty, so there is nothing to check. Pick the file again.")
    if len(data) > MAX_UPLOAD:
        raise ValueError(f"{name} is {len(data) // 1048576} MB. Files up to 25 MB can be checked here.")
    return queue(name, "upload", data=data)


def submit_box(file_id, name):
    return queue(name, "box", box_id=file_id)


def upload(run_id):
    return DATA / "uploads" / f"{run_id}.pub"


def queued_box_ids(source):
    with db() as con:
        return {r[0] for r in con.execute("select box_id from runs where source = ? and status in ('queued', 'running')", (source,))}


def rescued_keys():
    """Box files already rescued, as (Box id, sha1) pairs."""
    with db() as con:
        return {(r[0], r[1]) for r in con.execute("select box_id, sha1 from rescued")}


def used_today(con=None):
    with (con or db()) as c:
        return c.execute("select count(*) from runs where created > ? and source != 'blind'", (time.time() - 86400,)).fetchone()[0]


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


def only(public):
    # Plain conversions for blind scoring and proof runs carry no stamp, so no list of runs shows them.
    return "and source = 'sample'" if public else "and source not in ('blind', 'proof')"


def recent(limit=10, public=True):
    with db() as con:
        rows = con.execute(f"select id, file, finished, receipt, source from runs where status = 'done' {only(public)} "
                           "order by finished desc limit ?", (limit,)).fetchall()
    return [{"id": r["id"], "file": r["file"], "finished": r["finished"], "source": r["source"], **json.loads(r["receipt"])}
            for r in rows]


def typical():
    """How long a run really takes, fork to clean-up: the middle of the newest 20 finished runs, in words."""
    with db() as con:
        took = sorted(r[0] for r in con.execute(
            "select finished - started from runs where status = 'done' and source in ('sample', 'upload', 'box') "
            "and started is not null order by finished desc limit 20"))
    if not took:
        return None
    middle = took[len(took) // 2]
    return f"about {max(5, round(middle / 5) * 5)} seconds" if middle < 90 else f"about {round(middle / 60)} minutes"


def counts(public=True):
    """How many of the runs still kept here got each stamp."""
    with db() as con:
        rows = con.execute(f"select receipt from runs where status = 'done' {only(public)}").fetchall()
    out = {}
    for r in rows:
        word = json.loads(r["receipt"])["stamp"]
        out[word] = out.get(word, 0) + 1
    return out


def latest(file="SampleNewsletter.pub"):
    """The newest finished run of one file, so the top of the page shows a real result, not a mock-up."""
    with db() as con:
        row = con.execute("select id from runs where status = 'done' and source = 'sample' and file = ? "
                          "order by finished desc limit 1", (file,)).fetchone()
    return get(row["id"]) if row else None


def say(run_id):
    def line(text):
        with write, db() as con:
            lines = json.loads(con.execute("select lines from runs where id = ?", (run_id,)).fetchone()[0])
            con.execute("update runs set lines = ? where id = ?", (json.dumps(lines + [text]), run_id))
    return line


def work_one():
    with write, db() as con:
        # A person waiting at a page goes ahead of the plain conversions made for blind scoring.
        row = con.execute("select id, file, source, box_id from runs where status = 'queued' "
                          "order by source = 'blind', created limit 1").fetchone()
        if row is None:
            return False
        con.execute("update runs set status = 'running', started = ? where id = ?", (time.time(), row["id"]))
    run_id = row["id"]
    try:
        if row["source"] == "blind":
            from . import blind  # blind imports this module, so it is loaded here, not at the top
            with box.client() as client:
                made = blind.make(client, row["box_id"], row["file"], say(run_id))
            receipt = {"file": row["file"], "pages": made["pages"], "stamp": None}
        elif row["source"] == "proof":
            receipt = {**jobs.proof(row["file"], say(run_id)), "stamp": None}
        elif row["source"] == "box":
            with box.client() as client:
                saved = inbox.rescue(client, {"id": row["box_id"], "name": row["file"]}, folder(run_id), say=say(run_id))
            receipt = {**summary(saved["receipt"]), "box_folder": saved["folder"]["name"],
                       "original_unchanged": saved["original_unchanged"]}
            with write, db() as con:
                con.execute("insert or replace into rescued values (?, ?, ?, ?, ?)",
                            (row["box_id"], saved["original_before"]["sha1"], run_id, receipt["stamp"], time.time()))
        else:
            pub = upload(run_id) if row["source"] == "upload" else SAMPLES / row["file"]
            raw = jobs.rescue(pub, folder(run_id), say=say(run_id))
            if row["source"] == "sample":
                index(run_id, row["file"], raw, say(run_id))
            receipt = summary(raw)
        status, error, receipt = "done", None, json.dumps(receipt)
    except Exception as e:  # the person sees what went wrong, and the file gets no stamp
        status, error, receipt = "failed", f"The run stopped: {e}", None
    finally:
        upload(run_id).unlink(missing_ok=True)
    with write, db() as con:
        con.execute("update runs set status = ?, error = ?, receipt = ?, finished = ? where id = ?",
                    (status, error, receipt, time.time(), run_id))
    return True


def index(run_id, file, receipt, say):
    """Public sample pages go into search. A person's own file never does."""
    text = folder(run_id) / "rescued-text.json"
    if not text.exists():
        return
    try:
        added = search.add(run_id, file, receipt["sha256"], json.loads(text.read_text()))
        say(f"Added {added} page{'s' if added != 1 else ''} to search.")
    except (search.SearchError, httpx.HTTPError, OSError, ValueError, KeyError) as e:
        say(f"Not added to search: {e} The stamp is not affected.")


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
                wake.wait(3)  # the desk queues runs from its own process, so the worker looks again every few seconds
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
