"""Proofs that use the public page the way a stranger does: no cookies, no Fly sign-in.

    python scripts/public_proofs.py EV-01|EV-13|EV-15
"""
import html
import json
import re
import subprocess
import sys
import time

import httpx

RUNS = __import__("pathlib").Path.home() / "data" / "runs"
SAMPLE = "SampleNewsletter.pub"


def address():
    world = json.loads(subprocess.run(["sprite-env", "discover"], capture_output=True, text=True, timeout=30).stdout)
    return world["sprite"]["services"]["http"]["public_url"]


def stranger():
    return httpx.Client(base_url=address(), timeout=60, follow_redirects=False,
                        headers={"User-Agent": "AsPrinted proof, signed out"})


def ev01():
    with stranger() as web:
        reply = web.get("/")
        tool = web.get("/app")
    exposure = json.loads(subprocess.run(["sprite-env", "discover"], capture_output=True, text=True, timeout=30).stdout)["sprite"]["services"]["http"]["exposure"]
    # The landing page has to load and link to the app, and the app has to load with its button.
    ok = (reply.status_code == 200 and 'href="/app"' in reply.text
          and tool.status_code == 200 and "Stamp this file" in tool.text)
    print(f"GET {reply.url} with no cookies: HTTP {reply.status_code}, {len(reply.content):,} bytes")
    print(f"GET {tool.url} with no cookies: HTTP {tool.status_code}, {len(tool.content):,} bytes")
    print("Location header:", reply.headers.get("location", "none"))
    print("Service exposure:", exposure)
    print("RESULT", f"Page loaded with no sign-in: HTTP {reply.status_code} from {reply.url.host}" if ok
          else f"Page did not load for a signed-out visitor: HTTP {reply.status_code}")
    return ok


def ev15():
    started = time.time()
    with stranger() as web:
        web.get("/").raise_for_status()
        reply = web.post("/runs", json={"file": SAMPLE})
        print("Start:", reply.status_code, reply.text)
        reply.raise_for_status()
        run_id = reply.json()["id"]
        while True:
            run = web.get(f"/runs/{run_id}").json()
            if run["status"] in ("done", "failed") or time.time() - started > 900:
                break
            time.sleep(3)
        for text in run["lines"]:
            if not text.startswith("Try "):
                print("  ", text)
        if run["status"] != "done":
            print("RESULT", f"The run did not finish: {run['status']}. {run.get('error') or ''}")
            return False
        pdf = web.get(f"/runs/{run_id}/rescued.pdf")
        picture = web.get(f"/runs/{run_id}/rescued-page1.png")
    seconds = round(time.time() - started)
    print(f"PDF: HTTP {pdf.status_code}, {len(pdf.content):,} bytes. Page picture: HTTP {picture.status_code}, {len(picture.content):,} bytes")
    print(f"Run page: {address()}/?run={run_id}")
    ok = pdf.status_code == 200 and pdf.content[:5] == b"%PDF-" and picture.status_code == 200
    print("RESULT", f"A signed-out visitor stamped {SAMPLE} {run['receipt']['stamp']} in {seconds} s and downloaded the PDF" if ok
          else "The run finished but its files could not be downloaded")
    return ok


def start(web, file):
    """Start a sample run as a stranger and wait for it, so its pages are in search."""
    started = time.time()
    reply = web.post("/runs", json={"file": file})
    reply.raise_for_status()
    run_id = reply.json()["id"]
    while (run := web.get(f"/runs/{run_id}").json())["status"] not in ("done", "failed") and time.time() - started < 900:
        time.sleep(3)
    return run_id, run


def own_words(pages):
    """For each page, five longer words that appear on that page and no other, so a hit means this page."""
    seen = [set(re.findall(r"[a-z]{5,}", p["text"].lower())) for p in pages]
    picks = {}
    for i, p in enumerate(pages):
        others = set().union(*(w for j, w in enumerate(seen) if j != i))
        only = [w for w in dict.fromkeys(re.findall(r"[a-z]{5,}", p["text"].lower())) if w not in others]
        if len(only) >= 3:
            picks[p["page"]] = " ".join(only[len(only) // 2:][:5])
    return picks


def ev13():
    with stranger() as web:
        run_id, run = start(web, SAMPLE)
        added = [line for line in run["lines"] if "search" in line]
        print("Run", run_id, run["status"], "|", " ".join(added) or "no search line")
        if run["status"] != "done" or not any(line.startswith("Added") for line in added):
            print("RESULT", "The run's pages were not added to search, so nothing was searched")
            return False
        pages = json.loads((RUNS / run_id / "rescued-text.json").read_text())
        queries, found = own_words(pages), {}
        deadline = time.time() + 150  # Pinecone makes new pages searchable within about a minute
        while time.time() < deadline and len(found) < len(queries):
            for page, words in queries.items():
                if page in found:
                    continue
                reply = web.get("/app/search", params={"q": words})
                hits = [(html.unescape(f), int(n)) for f, n in re.findall(r'search-where">([^<]+?), page (\d+)', reply.text)]
                if (SAMPLE, page) in hits[:3]:
                    found[page] = (words, hits.index((SAMPLE, page)) + 1)
            if len(found) < len(queries):
                time.sleep(10)
    for page, words in sorted(queries.items()):
        where = f"place {found[page][1]}" if page in found else "not in the top 3"
        print(f"page {page}: searched \"{words}\" -> {where}")
    skipped = len(pages) - len(queries)
    if skipped:
        print(f"{skipped} of {len(pages)} pages were not searched: every longer word on them is also on another page.")
    ok = bool(queries) and len(found) == len(queries)
    print("RESULT", f"{len(found)} of {len(queries)} pages of {SAMPLE} found in the top 3 by their own words, searched signed out"
          + (f" ({skipped} pages have no words of their own)" if skipped else ""))
    return ok


if __name__ == "__main__":
    proof = {"EV-01": ev01, "EV-13": ev13, "EV-15": ev15}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    sys.exit(__doc__ if proof is None else (0 if proof() else 1))
