"""EV-14: a person scores new files before the engine sees them.

Each file in AsPrinted/New files gets only LibreOffice's plain conversion, made on a fresh bench. The desk shows
those pages with no stamp and no numbers, and the person marks each one good or bad. Once the engine has stamped
the first of them, the scores are locked and can't be changed.
"""
import hashlib
import json
import tempfile
import time
from pathlib import Path

from . import box, jobs, runs

FOLDER = ("AsPrinted", "New files")
# What the Pubsmith files were built to show, from their own file names. The other files came with no note.
MEANT = {
    "text__font-TimesNewRoman": "a text box set in Times New Roman",
    "text__font-CourierNew": "a text box set in Courier New",
    "text__font-ArialBlack": "a text box set in Arial Black",
    "text__bullets": "a text box with a bulleted list",
    "text__align-justify": "a text box with its lines justified",
    "text__size-72": "text at 72 points",
    "text__rotated-270": "a text box turned on its side",
    "text__text-longer": "a text box with a longer passage",
    "text2__two-boxes": "two text boxes",
    "text2__text-in-oval": "text inside an oval",
    "table__merged": "a table with merged cells",
    "table__3x2": "a table of 3 by 2 cells",
    "wordart__arch": "WordArt bent into an arch",
    "wordart__circle": "WordArt bent into a circle",
    "picture__border": "a picture with a border",
    "pages__two": "two pages",
    "pages__landscape": "a page turned to landscape",
    "group__rotated": "a group of shapes, turned",
}


def root():
    return runs.DATA / "blind"


def folder(box_id):
    return root() / box_id


def meant(name):
    stem = Path(name).stem
    key = stem.split("-", 1)[1] if stem.startswith("pubsmith-") else None
    return MEANT.get(key)


def scores():
    path = root() / "scores.json"
    return json.loads(path.read_text()) if path.exists() else {}


def locked():
    return (root() / "locked").exists()


def lock():
    """Called before the engine stamps the first new file."""
    root().mkdir(parents=True, exist_ok=True)
    (root() / "locked").write_text(time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))


def score(box_id, word):
    if locked():
        raise ValueError("The scores are locked, because the engine has started stamping these files.")
    if word not in ("good", "bad"):
        raise ValueError("Mark the page good or bad.")
    meta = json.loads((folder(box_id) / "meta.json").read_text())
    every = scores()
    every[box_id] = {"file": meta["file"], "sha256": meta["sha256"], "score": word,
                     "utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    (root() / "scores.json").write_text(json.dumps(every, indent=1))


def items():
    every = scores()
    out = []
    for meta_file in sorted(root().glob("*/meta.json")):
        meta = json.loads(meta_file.read_text())
        out.append({**meta, "meant": meant(meta["file"]), "score": every.get(meta["box_id"], {}).get("score")})
    return sorted(out, key=lambda m: m["file"].lower())


def waiting():
    """Files in Box that have no plain pages yet and aren't already queued."""
    with box.client() as client:
        target = box.folder(client, FOLDER)
        files = [e for e in box.items(client, target) if e["type"] == "file" and e["name"].lower().endswith(".pub")]
    done = {m["box_id"] for m in items()}
    queued = runs.queued_box_ids("blind")
    return [e for e in files if e["id"] not in done and e["id"] not in queued]


def make(client, box_id, name, say):
    """Runs in the queue's worker, so it never needs a second fork at the same time as a public run."""
    data, sha1 = box.download(client, box_id)
    with tempfile.TemporaryDirectory() as work:
        pub = Path(work) / name
        pub.write_bytes(data)
        try:
            made = jobs.plain(pub, folder(box_id), say=say)
        except jobs.JobError as e:
            # LibreOffice made nothing for some files. That is a result too: the person sees there is no page.
            folder(box_id).mkdir(parents=True, exist_ok=True)
            made = {"pages": 0, "shown": [], "problem": str(e).rsplit(": ", 1)[-1]}
    meta = {"box_id": box_id, "file": name, "sha256": hashlib.sha256(data).hexdigest(), "sha1": sha1, **made}
    (folder(box_id) / "meta.json").write_text(json.dumps(meta, indent=1))
    return meta
