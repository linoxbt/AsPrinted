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


def blind_note():
    """What the blind test does not show, read from its own evidence so the README can't overstate it."""
    file = ROOT / "evidence" / "EV-14" / "scores.json"
    if not file.exists():
        return ""
    good = [r for r in json.loads(file.read_text(encoding="utf-8")) if r["person"] == "good"]
    flagged = sum(1 for r in good if r["stamp"] == "Needs your eyes")
    if not flagged:
        return ""
    share = f"All {len(good)}" if flagged == len(good) else f"{flagged} of {len(good)}"
    return f" {share} pages the person scored good were flagged Needs your eyes too."


def about():
    """The description above the scorecard, with the stamp limits read from the engine so they can't drift."""
    text = (ROOT / "docs" / "about.md").read_text(encoding="utf-8")
    limits = json.loads((ROOT / "engine" / "limits.json").read_text(encoding="utf-8"))
    for key, value in limits.items():
        text = text.replace("{" + key + "}", str(value))
    return text.rstrip("\n").splitlines()


def build():
    book, rows_in = claims()
    rows = []
    for c in rows_in:
        r = c["run"]
        if r is None:
            rows.append(f"| {c['claim']} | {c['target']} | Not run yet | |")
            continue
        mark = f"**{c['mark']}**" if c["mark"] != "Rehearsed" else c["mark"]
        where = "on the Sprite" if r["where"] == "sprite" else "on a laptop"
        note = blind_note() if c["id"] == "EV-14" else ""
        rows.append(f"| {c['claim']} | {c['target']} | {mark}: {r['result']}{note} | [{r['utc'][:10]}, {where}](evidence/{c['id']}/output.txt) |")
    passed, total = sum(c["counts"] for c in rows_in), len(rows_in)
    live = (f"\n**Live:** [{book['live']}]({book['live']})  \n**Demo video:** [docs/demo.mp4](docs/demo.mp4)\n"
            if book["live"] else "")
    lines = [f"# {book['name']}", "", book["line"], live, *about(), "", f"## Score: {passed} of {total} proven", "",
             "| Claim | Target | Result | Proof |", "|---|---|---|---|", *rows, "",
             "## Check it yourself", "", "EV-07 needs LibreOffice (`soffice`) on the path.", "",
             "```", "pip install -r requirements.txt", "sh samples/get_samples.sh", "python scripts/proofs.py EV-07", "```", "",
             "This file is written by `scripts/scorecard.py`: the description from `docs/about.md` and the limits from",
             "`engine/limits.json`, and every result from the [evidence](evidence) folder.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    target, text = ROOT / "README.md", build()
    if "--check" in sys.argv:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        print("README matches the evidence" if same else "README does not match the evidence. Run scripts/scorecard.py")
        sys.exit(0 if same else 1)
    target.write_text(text, encoding="utf-8")
    print("wrote README.md")
