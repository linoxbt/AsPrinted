"""Proofs that run on the keeper Sprite and fork real benches.

    python scripts/keeper_proofs.py EV-03|EV-04|EV-05
"""
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from keeper import forks, jobs  # noqa: E402

SAMPLE = ROOT / "samples" / "publisher" / "SampleNewsletter.pub"
OUTSIDE = ["https://example.com", "https://pypi.org/simple/", "https://api.anthropic.com", "https://1.1.1.1", "http://neverssl.com"]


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


if __name__ == "__main__":
    proof = {"EV-03": ev03, "EV-04": ev04, "EV-05": ev05}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    sys.exit(__doc__ if proof is None else (0 if proof() else 1))
