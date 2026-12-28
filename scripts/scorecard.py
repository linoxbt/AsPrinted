"""Build README.md from the evidence folder. The README is a scorecard and nothing else.

    python scripts/scorecard.py           write README.md
    python scripts/scorecard.py --check   fail if README.md differs from the evidence
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def claims():
    """Each claim with its newest run. The page and the README both read this, so they can't disagree."""
    book = json.loads((ROOT / "evidence/claims.json").read_text(encoding="utf-8"))
    out = []
    for c in book["claims"]:
        file = ROOT / "evidence" / c["id"] / "run.json"
        r = json.loads(file.read_text(encoding="utf-8")) if file.exists() else None
        counts = bool(r and r["passed"] and r["where"] == "sprite")  # a laptop run is a rehearsal, not proof
        mark = "Not run yet" if r is None else "Pass" if counts else "Rehearsed" if r["passed"] else "Fail"
        out.append({**c, "run": r, "counts": counts, "mark": mark})
    return book, out


def build():
    book, rows_in = claims()
    rows, failed = [], []
    for c in rows_in:
        r = c["run"]
        if r is None:
            rows.append(f"| {c['claim']} | {c['target']} | Not run yet | |")
            continue
        mark = f"**{c['mark']}**" if c["mark"] != "Rehearsed" else c["mark"]
        where = "on the Sprite" if r["where"] == "sprite" else "on a laptop"
        rows.append(f"| {c['claim']} | {c['target']} | {mark}: {r['result']} | [{r['utc'][:10]}, {where}](evidence/{c['id']}/output.txt) |")
        if not r["passed"]:
            failed.append(f"- {c['claim']}: {r['result']}")
    passed, total = sum(c["counts"] for c in rows_in), len(rows_in)
    live = f"\n**[Try it live]({book['live']})**\n" if book["live"] else ""
    lines = [f"# {book['name']}", "", book["line"], live, f"## Score: {passed} of {total} proven", "",
             "| Claim | Target | Result | Proof |", "|---|---|---|---|", *rows, "",
             "## What failed", "", *(failed or ["Nothing recorded as failed."]), "",
             "## Check it yourself", "", "```", "python scripts/proofs.py EV-07", "```", "",
             "Every line above is written by `scripts/scorecard.py` from the [evidence](evidence) folder.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    target, text = ROOT / "README.md", build()
    if "--check" in sys.argv:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        print("README matches the evidence" if same else "README does not match the evidence. Run scripts/scorecard.py")
        sys.exit(0 if same else 1)
    target.write_text(text, encoding="utf-8")
    print("wrote README.md")
