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


def short(text, limit=140):
    """Bench errors carry whole server replies. The README keeps the start; the history file keeps all of it."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + " (shortened)"


def earlier_failures(rows_in):
    """Every failed run in each claim's history except its newest, with what happened after it."""
    out = []
    for c in rows_in:
        file = ROOT / "evidence" / c["id"] / "history.jsonl"
        if not file.exists():
            continue
        history = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
        for i, h in enumerate(history[:-1]):
            if h["passed"]:
                continue
            fixed = next((later for later in history[i + 1:] if later["passed"] and later["where"] == "sprite"), None)
            after = f"Passed on the Sprite on {fixed['utc'][:10]}." if fixed else "Not passed on the Sprite since."
            where = "on the Sprite" if h["where"] == "sprite" else "on a laptop"
            said = short(h["result"]).rstrip(".")
            out.append(f"- {c['id']}, {h['utc'][:10]} {where}, commit {h['commit']}: {said}. {after} "
                       f"([history](evidence/{c['id']}/history.jsonl))")
    return out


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
    rows, failed = [], []
    for c in rows_in:
        r = c["run"]
        if r is None:
            rows.append(f"| {c['claim']} | {c['target']} | Not run yet | |")
            continue
        mark = f"**{c['mark']}**" if c["mark"] != "Rehearsed" else c["mark"]
        where = "on the Sprite" if r["where"] == "sprite" else "on a laptop"
        note = blind_note() if c["id"] == "EV-14" else ""
        rows.append(f"| {c['claim']} | {c['target']} | {mark}: {r['result']}{note} | [{r['utc'][:10]}, {where}](evidence/{c['id']}/output.txt) |")
        if not r["passed"]:
            failed.append(f"- {c['claim']}: {r['result']}")
    passed, total = sum(c["counts"] for c in rows_in), len(rows_in)
    live = f"\n**[Try it live]({book['live']})**\n" if book["live"] else ""
    lines = [f"# {book['name']}", "", book["line"], live, *about(), "", f"## Score: {passed} of {total} proven", "",
             "| Claim | Target | Result | Proof |", "|---|---|---|---|", *rows, "",
             "## What failed", "", *(failed or ["No claim is failing now."]), "",
             "Earlier failures, kept from each claim's history:", "",
             *(earlier_failures(rows_in) or ["None."]), "",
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
