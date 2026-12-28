"""Take one file from AsPrinted/Inbox in Box, rescue it on a fresh bench, and save the results to
AsPrinted/Rescued. The original is downloaded as bytes and never written back."""
import json
import tempfile
from pathlib import Path

from . import box, jobs

SAVE = {"rescued.pdf": "{stem}.pdf", "rescued.odg": "{stem}.odg", "receipt.json": "{stem} receipt.json"}


def waiting(client):
    inbox = box.folder(client, box.INBOX)
    return [e for e in box.items(client, inbox) if e["type"] == "file" and e["name"].lower().endswith(".pub")]


def rescue(client, entry, out, say=print, plans=(), tries=24):
    before = box.info(client, entry["id"])
    data, sha1 = box.download(client, entry["id"])
    if sha1 != before["sha1"]:
        raise box.BoxError(f"{entry['name']} changed while it was being downloaded. It was left alone.")
    say(f"Downloaded {entry['name']} from Box, {len(data):,} bytes.")
    with tempfile.TemporaryDirectory() as work:
        pub = Path(work) / entry["name"]
        pub.write_bytes(data)
        receipt = jobs.rescue(pub, out, say=say, plans=plans, tries=tries)
        stem = Path(entry["name"]).stem
        rescued = box.folder(client, box.RESCUED)
        target = box.new_folder(client, rescued, stem)
        saved = []
        for source, name in SAVE.items():
            path = Path(out) / source
            if not path.exists():
                raise box.BoxError(f"The bench did not make {source}, so nothing more was saved for {entry['name']}.")
            saved.append(box.upload(client, target["id"], name.format(stem=stem), path.read_bytes()))
        say(f"Saved {len(saved)} files to AsPrinted/Rescued/{target['name']}.")
    after = box.info(client, entry["id"])
    unchanged = (after["sha1"], after["file_version"]["id"]) == (before["sha1"], before["file_version"]["id"])
    return {"receipt": receipt, "folder": target, "saved": saved, "original_before": before,
            "original_after": after, "original_unchanged": unchanged}


if __name__ == "__main__":
    with box.client() as c:
        for entry in waiting(c):
            result = rescue(c, entry, Path(tempfile.mkdtemp()))
            print(json.dumps({"file": entry["name"], "stamp": result["receipt"]["stamp"],
                              "original_unchanged": result["original_unchanged"]}))
