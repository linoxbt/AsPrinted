"""Proofs that use the public page the way a stranger does: no cookies, no Fly sign-in.

    python scripts/public_proofs.py EV-01|EV-15
"""
import json
import subprocess
import sys
import time

import httpx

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


if __name__ == "__main__":
    proof = {"EV-01": ev01, "EV-15": ev15}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    sys.exit(__doc__ if proof is None else (0 if proof() else 1))
