"""Run a proof and keep everything it printed.

    python scripts/record.py EV-07 --where sprite -- python scripts/proofs.py EV-07

The proof must exit 0 to pass and print one line starting with "RESULT ".
Results are written by this script only. Never edit run.json by hand.
"""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id")
    ap.add_argument("--where", required=True, choices=["sprite", "laptop"])
    ap.add_argument("--attach", action="append", default=[], help="file to fingerprint, already inside the claim's folder")
    mine, command = sys.argv[1:], []
    if "--" in mine:  # everything after -- is the proof command
        cut = mine.index("--")
        mine, command = mine[:cut], mine[cut + 1:]
    a = ap.parse_args(mine)
    known = {c["id"] for c in json.loads((ROOT / "evidence/claims.json").read_text())["claims"]}
    if a.id not in known or not command:
        ap.error("unknown claim, or no command after --")
    folder = ROOT / "evidence" / a.id
    folder.mkdir(parents=True, exist_ok=True)
    began = time.time()
    done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
    (folder / "output.txt").write_text(done.stdout + ("\n--- errors ---\n" + done.stderr if done.stderr else ""), encoding="utf-8")
    result = next((x[7:].strip() for x in reversed(done.stdout.splitlines()) if x.startswith("RESULT ")), "")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "engine", "keeper", "bench", "scripts"], capture_output=True, text=True, cwd=ROOT).stdout.strip())
    run = {"id": a.id, "passed": done.returncode == 0 and bool(result), "result": result or "The proof printed no result",
           "command": " ".join(command), "exit_code": done.returncode, "where": a.where, "machine": platform.node(),
           "utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(began)), "seconds": round(time.time() - began, 1),
           "commit": commit, "uncommitted_changes": dirty,
           "files": {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in a.attach}}
    history = folder / "history.jsonl"
    with history.open("a", encoding="utf-8") as h:
        h.write(json.dumps(run) + "\n")
    (folder / "run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    print(("PASS " if run["passed"] else "FAIL ") + a.id, run["result"])
    return 0 if run["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
