"""One file in, one receipt out.

    python -m engine.run file.pub out_dir [--plans plans.json] [--tries 40]
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path

from PIL import Image

from .checks import collisions, picture_match
from .picture import hidden_picture
from .render import RenderError, page_count, page_png, soffice
from .repair import BODY, apply_fonts, covered_words, first_guess, installed_fonts, missing_fonts, split_stories, valid_plan
from .stamp import EYES, REPAIRED, VERIFIED, stamp
from .stored_text import missing_words, stored_text


def measure(pdf, key, fodg, stored):
    pages = [{**dict(zip(("collisions", "words", "boxes"), collisions(pdf, n))), "covered": covered_words(fodg, pdf, n)}
             for n in range(1, page_count(pdf) + 1)]
    first = picture_match(key, Image.open(page_png(pdf)).convert("RGB")) if key else None
    hit, total = sum(p["collisions"] for p in pages), sum(p["words"] for p in pages)
    pct = round(100 * hit / total, 1) if total else 0.0
    hidden = round(100 * sum(p["covered"] for p in pages) / total, 1) if total else 0.0
    lost = dict(zip(("missing", "stored", "examples"), missing_words(stored, pdf))) if stored else None
    return {"page_one": first, "pages": pages, "collision_pct": pct, "covered_pct": hidden, "words_lost": lost,
            "rank": (first["score"] if first else 0) - .6 * pages[0]["collisions"] / max(1, pages[0]["words"])
            - .3 * (pct + hidden) / 100 - (lost["missing"] / max(1, lost["stored"]) if lost else 0)}


def attempt(xml, fonts, folder, name, keys, around=True):
    folder.mkdir(parents=True, exist_ok=True)
    src, dst = folder / f"{name}-in.fodg", folder / f"{name}.fodg"
    src.write_text(apply_fonts(xml, fonts), encoding="utf-8")
    stories = split_stories(src, dst, around)
    if not stories:
        shutil.copy(src, dst)
    pdf = soffice(dst, "pdf", folder)
    return {**measure(pdf, keys[0], dst, keys[1]), "fonts": fonts, "stories": stories, "pdf": pdf, "fodg": dst}


MAX_PAGES = 40


def quiet(line):
    pass


def look(pub, out, say=quiet):
    """Convert the file as it is and run the checks. The job is done when no repair is needed."""
    started, pub, out = time.time(), Path(pub), Path(out)
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    receipt = {"file": pub.name, "sha256": hashlib.sha256(pub.read_bytes()).hexdigest(),
               "libreoffice": subprocess.run(["soffice", "--version"], capture_output=True, text=True).stdout.split(" ")[1],
               "tries": 0, "rejected_plans": 0}
    job = {"receipt": receipt, "out": out, "started": started, "say": say, "work": work, "done": False}

    def done(verdict, why):
        job.update(done=True, receipt=finish(receipt, out, started, verdict, why))
        say(f"Stamp: {verdict}.")
        return job

    key, stored = hidden_picture(pub), stored_text(pub)
    say("Found the hidden picture." if key else "This file has no hidden picture.")
    if key:
        key.save(out / "hidden-picture.png")
    try:
        fodg = soffice(pub, "fodg", work)
        plain_pdf = soffice(pub, "pdf", work)
    except RenderError as e:
        return done(EYES, [str(e)])
    pages = page_count(plain_pdf)
    if pages > MAX_PAGES:
        return done(EYES, [f"The file has {pages} pages. The bench checks files of up to {MAX_PAGES} pages."])
    shutil.copy(plain_pdf, out / "plain.pdf")
    before = measure(plain_pdf, key, fodg, stored)
    receipt["before"] = public(before)
    if before["words_lost"]:
        say(f"{before['words_lost']['missing']} of {before['words_lost']['stored']} stored words are missing.")
    if before["page_one"]:
        say(f"Plain conversion: match {before['page_one']['score']}, {before['collision_pct']}% of words on top of words.")
    verdict, why = stamp(before, repaired=False)
    if verdict == VERIFIED or key is None:
        shutil.copy(plain_pdf, out / "rescued.pdf")
        shutil.copy(soffice(fodg, "odg", work), out / "rescued.odg")
        return done(verdict, why)
    xml = fodg.read_text(encoding="utf-8")
    receipt["missing_fonts"] = missing_fonts(xml)
    job.update(xml=xml, fodg=fodg, plain_pdf=plain_pdf, before=before, why=why, keys=(key, stored))
    return job


def repair(job, plans=(), tries=40):
    """Try repairs on a job that look() left open, keep the best, and stamp it."""
    receipt, out, work, keys, xml, say = (job[k] for k in ("receipt", "out", "work", "keys", "xml", "say"))
    missing, allowed = receipt["missing_fonts"], installed_fonts()
    count, passing = 0, None

    def trial(fonts, around=True):
        nonlocal count, passing
        t = attempt(xml, fonts, work, f"t{count}", keys, around)
        count += 1
        say(f"Try {count} of {tries}, match {t['page_one']['score']}.")
        # A try that passes every check is a finished repair. More tries only spend time on a higher number.
        if passing is None and stamp(t, repaired=True)[0] == REPAIRED:
            passing = t
            say(f"Try {count} passes every check, so the search stops here.")
        return t

    def done():
        return passing is not None or count >= tries

    clean_plans = []
    for plan in plans:
        clean = valid_plan(plan, missing, allowed)
        if clean is None:
            receipt["rejected_plans"] += 1
        else:
            clean_plans.append(clean)
    best, around = trial({f: first_guess(f) for f in missing}), True
    if not done():
        flat = trial(best["fonts"], around=False)
        around = best["rank"] >= flat["rank"]  # step over pictures only when that scores at least as well
        best = best if around else flat
    for clean in clean_plans:
        if done():
            break
        best = max(best, trial({**best["fonts"], **clean}, around), key=lambda t: t["rank"])
    improved = True
    while improved and not done():  # nudge one font at a time, keep only what scores higher
        improved = False
        for face in missing:
            family, width = best["fonts"][face]
            options = [(family, w) for w in (width - 5, width + 5, width + 10)] + [(b, 95) for b in BODY.values() if b != family]
            for option in options:
                if done() or option[1] not in range(60, 131):
                    continue
                candidate = trial({**best["fonts"], face: list(option)}, around)
                if candidate["rank"] > best["rank"] + 1e-3:
                    best, improved = candidate, True
    best = passing or best
    receipt["tries"] += count  # a second round, with the model's plans, adds to the first
    if best["rank"] <= job["before"]["rank"]:
        shutil.copy(job["plain_pdf"], out / "rescued.pdf")
        shutil.copy(soffice(job["fodg"], "odg", work), out / "rescued.odg")
        verdict, why = EYES, job["why"] + ["No repair scored higher than the plain conversion."]
    else:
        shutil.copy(best["pdf"], out / "rescued.pdf")
        shutil.copy(soffice(best["fodg"], "odg", work), out / "rescued.odg")
        receipt.update(after=public(best), fonts=best["fonts"], stories=best["stories"])
        verdict, why = stamp(best, repaired=True)
    job.update(done=True, receipt=finish(receipt, out, job["started"], verdict, why))
    say(f"Stamp: {verdict}.")
    return job["receipt"]


def rescue(pub, out, plans=(), tries=40):
    job = look(pub, out)
    receipt = job["receipt"] if job["done"] else repair(job, plans, tries)
    # The bench keeps its work folder for a second round; its fork is destroyed afterwards anyway.
    shutil.rmtree(Path(out) / "work", ignore_errors=True)
    return receipt


def public(m):
    return {k: m[k] for k in ("page_one", "pages", "collision_pct", "covered_pct", "words_lost")}


def finish(receipt, out, started, verdict, why):
    receipt.update(stamp=verdict, why=why, seconds=round(time.time() - started, 1),
                   checked="Page one is compared with the hidden picture. Every page is checked for lost, colliding and covered words.")
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2))
    return receipt


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pub"), ap.add_argument("out")
    ap.add_argument("--plans"), ap.add_argument("--tries", type=int, default=40)
    a = ap.parse_args()
    r = rescue(a.pub, a.out, json.loads(Path(a.plans).read_text()) if a.plans else (), a.tries)
    b, c = r.get("before", {}), r.get("after", {})
    print(json.dumps({k: r[k] for k in ("file", "stamp", "why", "tries", "seconds")}, indent=1))
    for label, m in (("before", b), ("after", c)):
        if m:
            print(label, m["page_one"], "colliding %", m["collision_pct"], "covered %", m["covered_pct"],
                  "words lost", m["words_lost"] and (m["words_lost"]["missing"], m["words_lost"]["stored"]))
