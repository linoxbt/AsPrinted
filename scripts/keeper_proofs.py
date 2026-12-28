"""Proofs that run on the keeper Sprite and fork real benches.

    python scripts/keeper_proofs.py EV-02|EV-03|EV-04|EV-05|EV-12|EV-14
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from keeper import blind, box, forks, inbox, jobs, runs  # noqa: E402

SAMPLE = ROOT / "samples" / "publisher" / "SampleNewsletter.pub"
OUTSIDE = ["https://example.com", "https://pypi.org/simple/", "https://api.anthropic.com", "https://1.1.1.1", "http://neverssl.com"]


# Shapes of real keys. A match prints the file and the kind of key, never the text.
KEY_SHAPES = {
    "Anthropic key": rb"sk-ant-[A-Za-z0-9_-]{20,}",
    "Pinecone key": rb"pcsk_[A-Za-z0-9_]{20,}",
    "Fly token": rb"FlyV1 [A-Za-z0-9+/=_,-]{20,}|fm[12]_[A-Za-z0-9+/=_-]{20,}",
    "GitHub token": rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}",
    # A real key ID stands alone. Inside a longer run of base64, such as a font Pillow keeps as text, it is data.
    "AWS key": rb"(?<![A-Za-z0-9+/])AKIA[0-9A-Z]{16}(?![A-Za-z0-9+/=])",
    "private key block": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "Bearer header": rb"Bearer [A-Za-z0-9._~+/=-]{20,}",
    "OAuth token": rb'"(?:access|refresh)_token"\s*:\s*"[^"]{10,}"',
}
SEARCH = ["/home/sprite", "/etc", "/tmp", "/usr/local", "/opt"]
# Language runtimes and tools that come with Fly's Sprite image. Their docs and tests hold example keys.
IMAGE = ("/usr/local/share/mise/installs/", "/opt/s2-default/")


def with_fork(check):
    name = forks.new_name()
    forks.fork(name)
    try:
        return check(name)
    finally:
        forks.destroy(name)


def ev03():
    before = forks.forks()
    seen, running = set(), threading.Event()

    def watch():
        while not running.is_set():
            seen.update(forks.forks())
            time.sleep(3)

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    receipt = jobs.rescue(SAMPLE, Path(tempfile.mkdtemp()), say=lambda line: print("  ", line))
    running.set()
    watcher.join()
    after = forks.forks()
    print(json.dumps({"forks_before": before, "forks_seen_during": sorted(seen), "forks_after": after, "stamp": receipt["stamp"]}, indent=1))
    print("RESULT", f"{len(before)} forks before, {len(seen)} during ({', '.join(sorted(seen)) or 'none'}), {len(after)} after. Stamp: {receipt['stamp']}")
    return not before and len(seen) == 1 and not after


def ev04():
    def probe(name):
        script = "; ".join(f'curl -s -m 8 -o /dev/null {u} && echo "{u} reached" || echo "{u} failed ($?)"' for u in OUTSIDE)
        _, output = forks.run_on(name, ["/bin/sh", "-c", script])
        return output.strip().splitlines()

    lines = with_fork(probe)
    print("\n".join(lines))
    failed = [x for x in lines if " failed (" in x]
    print("RESULT", f"{len(failed)} of {len(OUTSIDE)} outside requests failed from a fresh fork")
    return len(lines) == len(OUTSIDE) and len(failed) == len(OUTSIDE)


def ev05():
    def look(name):
        status, output = forks.run_on(name, ["sprite-env", "connectors", "list"])
        return status, output

    status, output = with_fork(look)
    data = json.loads(output)
    allowed, restricted = data.get("connections", []), data.get("restricted", [])
    keeper = len(json.loads(forks.guest("connectors", "list"))["connections"])
    print(json.dumps({"connections": allowed, "restricted": [c.get("provider", c) for c in restricted]}, indent=1))
    print("RESULT", f"{len(allowed)} connectors allowed on a fresh fork, while the keeper has {keeper}")
    return status == 0 and not allowed


def ev02():
    with box.client() as client:
        reply = client.get("/2.0/folders/0", params={"fields": "name"})
    print("Box through the connector:", reply.status_code)
    scanned, found = 0, []
    places = [Path(f"/proc/{pid}/environ") for pid in os.listdir("/proc") if pid.isdigit()]
    for top in SEARCH:
        for root, dirs, files in os.walk(top):
            places += [Path(root) / f for f in files]
    for path in places:
        try:
            if path.is_symlink() or not path.is_file() or (not str(path).startswith("/proc") and path.stat().st_size > 5_000_000):
                continue  # pipes and sockets would block a read
            data = path.read_bytes()
        except OSError:
            continue
        scanned += 1
        kinds = [kind for kind, shape in KEY_SHAPES.items() if re.search(shape, data)]
        if kinds:
            found.append((str(path), kinds))
    ours = [(path, kinds) for path, kinds in found if not path.startswith(IMAGE)]
    image = [(path, kinds) for path, kinds in found if path.startswith(IMAGE)]
    print("Searched", ", ".join(SEARCH), "and the environment of every process this Sprite's user can read.")
    print("Outside the image's own software:", "none" if not ours else "")
    for path, kinds in ours:
        print("  ", path, ", ".join(kinds))
    print("Inside software that came with the Sprite image (examples in docs and tests):")
    for path, kinds in image:
        print("  ", path, ", ".join(kinds))
    print("RESULT", f"Box answered {reply.status_code} through the connector. {len(ours)} secrets found in {scanned:,} files, "
                    f"apart from {len(image)} example keys in software that came with the Sprite image")
    return reply.status_code == 200 and not ours


def ev12():
    sample = SAMPLE.read_bytes()
    with box.client() as client:
        folder = box.folder(client, box.INBOX)
        entry = next((e for e in inbox.waiting(client) if e["sha1"] == hashlib.sha1(sample).hexdigest()), None)
        if entry is None:
            entry = box.upload(client, folder, SAMPLE.name, sample)
            print(f"Put {SAMPLE.name} in AsPrinted/Inbox for this test.")
        with tempfile.TemporaryDirectory() as out:
            result = inbox.rescue(client, entry, out, say=lambda line: print("  ", line))
    before, after = result["original_before"], result["original_after"]
    saved = [f"{e['name']} ({e['size']:,} bytes)" for e in result["saved"]]
    print(json.dumps({"original": {"before": {k: before[k] for k in ("sha1", "size", "modified_at")} | {"version": before["file_version"]["id"]},
                                   "after": {k: after[k] for k in ("sha1", "size", "modified_at")} | {"version": after["file_version"]["id"]}},
                      "saved_to": "AsPrinted/Rescued/" + result["folder"]["name"], "saved": saved,
                      "stamp": result["receipt"]["stamp"]}, indent=1))
    same = "same" if result["original_unchanged"] else "CHANGED"
    print("RESULT", f"Original fingerprint {same} before and after ({before['sha1'][:12]}). Saved {len(saved)} files to AsPrinted/Rescued/{result['folder']['name']}. Stamp: {result['receipt']['stamp']}")
    return result["original_unchanged"] and len(saved) == 3


def ev14():
    """Stamp the files a person has already scored, then compare. Only a bad page stamped Verified fails it."""
    limits = (ROOT / "engine" / "limits.json").read_bytes()
    if not json.loads(limits)["note"].startswith("Frozen"):
        print("RESULT The limits are not frozen, so no new file was stamped.")
        return False
    scored = sorted(blind.scores().items(), key=lambda kv: kv[1]["file"].lower())
    if len(scored) < 10:
        print(f"RESULT Only {len(scored)} files are scored. The test needs at least 10, so nothing was stamped.")
        return False
    blind.lock()
    print(f"limits.json sha256 {hashlib.sha256(limits).hexdigest()}, scores locked before the first stamp.")
    rows = []
    for box_id, s in scored:
        run_id = runs.submit_box(box_id, s["file"])
        while (run := runs.get(run_id))["status"] not in ("done", "failed"):
            jobs.keep_awake(True)  # a run releases the hold when it ends; this test still has files to go
            time.sleep(5)
        stamp = run["receipt"]["stamp"] if run["status"] == "done" else "no stamp: " + (run["error"] or "the run failed")
        rows.append({"file": s["file"], "sha256": s["sha256"], "person": s["score"], "stamp": stamp,
                     "why": (run["receipt"] or {}).get("why", [])})
        print(f"{s['file']:42s} person: {s['score']:5s} stamp: {stamp}")
    jobs.keep_awake(False)
    out = ROOT / "evidence" / "EV-14"
    out.mkdir(parents=True, exist_ok=True)
    (out / "scores.json").write_text(json.dumps(rows, indent=1))
    worst = [r for r in rows if r["person"] == "bad" and r["stamp"] == "Verified"]
    good = [r for r in rows if r["person"] == "good"]
    bad = [r for r in rows if r["person"] == "bad"]
    stamped = lambda group, word: sum(1 for r in group if r["stamp"] == word)
    print("RESULT", f"{len(worst)} bad pages stamped Verified, out of {len(bad)} bad and {len(good)} good. "
          f"Good: {stamped(good, 'Verified')} Verified, {stamped(good, 'Repaired')} Repaired, {stamped(good, 'Needs your eyes')} Needs your eyes. "
          f"Bad: {stamped(bad, 'Repaired')} Repaired, {stamped(bad, 'Needs your eyes')} Needs your eyes. "
          f"{sum(1 for r in rows if r['stamp'].startswith('no stamp'))} got no stamp.")
    return not worst


if __name__ == "__main__":
    proof = {"EV-02": ev02, "EV-03": ev03, "EV-04": ev04, "EV-05": ev05, "EV-12": ev12, "EV-14": ev14}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    sys.exit(__doc__ if proof is None else (0 if proof() else 1))
