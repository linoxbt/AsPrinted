"""Proofs that need only the engine and the public sample files.

    bash samples/get_samples.sh
    python scripts/proofs.py EV-06|EV-07|EV-08|EV-09|EV-10|EV-11
"""
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.checks import picture_match  # noqa: E402
from engine.picture import hidden_picture  # noqa: E402
from engine.render import page_png, soffice  # noqa: E402
from engine.repair import valid_plan  # noqa: E402
from engine.run import rescue  # noqa: E402

FILES = ROOT / "samples" / "publisher"


def run(name, tries=24):
    return rescue(FILES / name, Path(tempfile.mkdtemp()) / "out", tries=tries)


def ev06():
    names = sorted(p.name for p in FILES.glob("*.pub"))
    tally = Counter()
    for n in names:
        r = run(n)
        tally[r["stamp"]] += 1
        print(f"{n:30s} {r['stamp']:16s} {'; '.join(r['why'])}")
    print("RESULT", f"{sum(tally.values())} of {len(names)} stamped:", ", ".join(f"{v} {k}" for k, v in sorted(tally.items(), reverse=True)))
    return len(names) == 21 and sum(tally.values()) == 21


def ev07():
    r = run("SampleNewsletter.pub")
    b, a = r["before"], r["after"]
    print(json.dumps({"before": b["page_one"], "after": a["page_one"], "fonts": r["fonts"], "stories": r["stories"]}, indent=1))
    print("RESULT", f"{r['stamp']}. Match {b['page_one']['score']} to {a['page_one']['score']}, colliding words {b['collision_pct']}% to {a['collision_pct']}%")
    return r["stamp"] == "Repaired"


def ev08():
    r = run("SampleNewsletter.pub")
    b, a = r["before"]["words_lost"], r["after"]["words_lost"]
    print("RESULT", f"Lost words {b['missing']} to {a['missing']} of {a['stored']:,}")
    return a["missing"] == 0


def ev09():
    folder = Path(tempfile.mkdtemp())
    key = hidden_picture(FILES / "SampleNewsletter.pub")
    scores = {}
    for other in ("Sample.pub", "SampleBrochure.pub", "51318.pub", "Simple.pub"):
        page = Image.open(page_png(soffice(FILES / other, "pdf", folder))).convert("RGB")
        scores[other] = picture_match(key, page)["score"]
    print(json.dumps(scores, indent=1))
    print("RESULT", f"Highest wrong-page match {max(scores.values())}")
    return max(scores.values()) < .5


def ev10():
    out = {n: run(n, tries=2) for n in ("Sample98.pub", "Sample2000.pub")}
    for n, r in out.items():
        print(n, r["stamp"], r["why"])
    print("RESULT", "; ".join(f"{n}: {r['before']['words_lost']['missing']} words missing, {r['stamp']}" for n, r in out.items()))
    return all(r["stamp"] == "Needs your eyes" for r in out.values())


def ev11():
    missing, allowed = ["Sylfaen"], {"Liberation Serif"}
    bad = [{"stamp": "Verified"}, {"fonts": {}}, {"fonts": {"Sylfaen": ["Comic Sans MS", 100]}}, {"fonts": {"Sylfaen": ["Liberation Serif", 500]}},
           {"fonts": {"Arial": ["Liberation Serif", 100]}}, {"fonts": {"Sylfaen": ["Liberation Serif'/><x", 100]}}, "Verified", None]
    refused = sum(valid_plan(p, missing, allowed) is None for p in bad)
    good = valid_plan({"fonts": {"Sylfaen": ["Liberation Serif", 95]}, "stamp": "Verified"}, missing, allowed)
    print("a good plan keeps only its fonts:", good)
    print("RESULT", f"{refused} of {len(bad)} bad plans refused")
    return refused == len(bad) and good == {"Sylfaen": ["Liberation Serif", 95]}


if __name__ == "__main__":
    proof = {"EV-06": ev06, "EV-07": ev07, "EV-08": ev08, "EV-09": ev09, "EV-10": ev10, "EV-11": ev11}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    sys.exit(__doc__ if proof is None else (0 if proof() else 1))
