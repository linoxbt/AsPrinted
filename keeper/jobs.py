"""One file's trip through a fresh bench: fork, look, repair, collect, destroy."""
import json
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from . import forks, suggest

DEADLINE_S = 600  # room for a second round with the model's plans
PLANS = Path.home() / "data" / "plans"  # the model's plans for each file fingerprint, so a sample is asked once
FONTS = Path.home() / "data" / "fonts.json"  # for each missing font, the stand-in that last passed every check
COLLECT = ("receipt.json", "rescued.pdf", "rescued.odg", "hidden-picture.png", "plain-page1.png", "rescued-page1.png",
           "rescued-text.json")


class JobError(RuntimeError):
    pass


def keep_awake(on, hold="15m"):
    """A Sprite sleeps 30 seconds after its last request, and a job's background work doesn't count."""
    subprocess.run(["sprite-env", "keep-awake", *(["--for", hold] if on else ["--release"])],
                   capture_output=True, timeout=30)


def wait(client, url, until, started):
    while True:
        if time.time() - started > DEADLINE_S:
            raise JobError(f"The bench took longer than {DEADLINE_S // 60} minutes. Nothing was saved.")
        reply = client.get(url)
        reply.raise_for_status()
        state = reply.json()
        if state["status"] in until:
            return state
        time.sleep(2)


def proof(claim, say=print, timeout_s=2700):
    """Run one engine proof on a fresh bench, because only a bench may open a .pub file."""
    name, made, started = forks.new_name(), False, time.time()
    keep_awake(True, "60m")
    try:
        made = bool(forks.fork(name))
        say(f"Forked a clean bench for {claim}.")
        # One long exec is refused, so the proof runs in the background on the bench, which holds itself awake,
        # and the keeper looks in every few seconds.
        forks.run_on(name, ["/bin/sh", "-c", "sprite-env keep-awake --for 60m; cd /home/sprite/asprinted && "
                            f"(nohup sh -c '.venv/bin/python scripts/proofs.py {claim} > /tmp/proof.out 2>&1; echo $? > /tmp/proof.exit' "
                            "< /dev/null > /dev/null 2>&1 &)"])
        while True:
            if time.time() - started > timeout_s:
                raise JobError(f"{claim} took longer than {timeout_s // 60} minutes on the bench.")
            status, code = forks.run_on(name, ["/bin/sh", "-c", "cat /tmp/proof.exit 2>/dev/null"])
            if code.strip():
                break
            time.sleep(5)
        _, output = forks.run_on(name, ["cat", "/tmp/proof.out"])
        return {"exit": int(code.strip()), "output": output, "bench": name}
    finally:
        try:
            if made:
                forks.destroy(name)
                say("Bench destroyed.")
        finally:
            keep_awake(False)


def plain(pub, out, say=print):
    """Only LibreOffice's conversion, on a fresh bench, with no checks and no stamp. A person judges these pages
    before the engine sees the file, so nothing here may hint at what the stamp would be."""
    pub, out, started = Path(pub), Path(out), time.time()
    name, made = forks.new_name(), False
    keep_awake(True)
    try:
        made = bool(forks.fork(name))
        with httpx.Client(base_url=forks.bench_url(name), timeout=90) as bench:
            reply = bench.post("/plain", params={"name": pub.name}, content=pub.read_bytes(),
                               headers={"Content-Type": "application/octet-stream"})
            reply.raise_for_status()
            job = reply.json()["id"]
            state = wait(bench, f"/job/{job}", {"done", "failed"}, started)
            if state["status"] == "failed":
                raise JobError(state["lines"][-1])
            out.mkdir(parents=True, exist_ok=True)
            pages = []
            for number in range(1, min(state["pages"], 8) + 1):
                got = bench.get(f"/job/{job}/file/plain-page{number}.png")
                got.raise_for_status()
                (out / f"page{number}.png").write_bytes(got.content)
                pages.append(f"page{number}.png")
            say(f"Plain conversion of {pub.name}: {state['pages']} page{'s' if state['pages'] != 1 else ''}.")
            return {"pages": state["pages"], "shown": pages}
    finally:
        try:
            if made:
                forks.destroy(name)
        finally:
            keep_awake(False)


def remembered(missing, say):
    """One plan made of the stand-ins that worked on earlier files. The bench checks it like any other plan."""
    memory = json.loads(FONTS.read_text()) if FONTS.exists() else {}
    picks = {face: memory[face]["pick"] for face in missing if face in memory}
    if not picks:
        return []
    files = sorted({memory[face]["file"] for face in picks})
    say(f"Will also try the stand-ins that passed on {', '.join(files)} for {len(picks)} of the {len(missing)} missing fonts.")
    return [{"fonts": picks}]


def remember(receipt):
    """Only a Repaired file teaches anything: its fonts passed every check in stamp.py."""
    if receipt.get("stamp") != "Repaired" or not receipt.get("fonts"):
        return
    memory = json.loads(FONTS.read_text()) if FONTS.exists() else {}
    for face, pick in receipt["fonts"].items():
        memory[face] = {"pick": pick, "file": receipt.get("file"), "utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    FONTS.parent.mkdir(parents=True, exist_ok=True)
    FONTS.write_text(json.dumps(memory, indent=1))


def model_plans(bench, job, state, say):
    """The built-in search ended in Needs your eyes. Ask the model for fonts and widths and start one more round.
    Returns True when a second round started. Any failure leaves the stamp as the built-in search left it."""
    receipt = state["receipt"]
    saved = PLANS / f"{receipt['sha256']}.json"
    try:
        if saved.exists():
            plans = json.loads(saved.read_text())["plans"]
            say(f"The built-in search did not pass. Using the {len(plans)} plans the model gave for this file before.")
        else:
            say("The built-in search did not pass. Asking the model for fonts and widths.")
            with tempfile.TemporaryDirectory() as folder:
                pictures = Path(folder)
                for name in ("hidden-picture.png", "plain-page1.png"):
                    got = bench.get(f"/job/{job}/file/{name}")
                    got.raise_for_status()
                    (pictures / name).write_bytes(got.content)
                plans, used = suggest.ask(pictures / "hidden-picture.png", pictures / "plain-page1.png", receipt,
                                          state["choices"])
            PLANS.mkdir(parents=True, exist_ok=True)
            saved.write_text(json.dumps({"model": suggest.MODEL, "plans": plans, "usage": used}))
            say(f"The model suggested {len(plans)} plans.")
        if not plans:
            return False
        bench.post(f"/repair/{job}", json={"plans": plans, "tries": 24}).raise_for_status()
        return True
    except (suggest.SuggestError, httpx.HTTPError, KeyError, ValueError) as e:
        say(f"No model suggestions: {e} The stamp stays as the built-in search left it.")
        return False


def rescue(pub, out, say=print, plans=(), tries=24):
    """The keeper only passes the file's bytes along. It never opens them."""
    pub, out, started = Path(pub), Path(out), time.time()
    name, made = forks.new_name(), False
    keep_awake(True)
    try:
        made = bool(forks.fork(name))
        say("Forked a clean bench.")
        with httpx.Client(base_url=forks.bench_url(name), timeout=90) as bench:
            reply = bench.post("/look", params={"name": pub.name}, content=pub.read_bytes(),
                               headers={"Content-Type": "application/octet-stream"})
            reply.raise_for_status()
            job = reply.json()["id"]
            seen = 0

            def follow(until):
                nonlocal seen
                state = wait(bench, f"/job/{job}", until, started)
                for line in state["lines"][seen:]:
                    say(line)
                seen = len(state["lines"])
                return state

            state = follow({"looked", "done", "failed"})
            if state["status"] == "looked":
                known = remembered(state["receipt"].get("missing_fonts") or [], say)
                bench.post(f"/repair/{job}", json={"plans": known + list(plans), "tries": tries}).raise_for_status()
                state = follow({"done", "failed"})
                if state["status"] == "done":
                    remember(state["receipt"])
                if state["status"] == "done" and state["receipt"].get("stamp") == "Needs your eyes" \
                        and state["receipt"].get("missing_fonts") and model_plans(bench, job, state, say):
                    state = follow({"done", "failed"})
            if state["status"] == "failed":
                raise JobError(state["lines"][-1])
            out.mkdir(parents=True, exist_ok=True)
            for file in COLLECT:
                got = bench.get(f"/job/{job}/file/{file}")
                if got.status_code == 200:
                    (out / file).write_bytes(got.content)
            return state["receipt"]
    finally:
        try:
            if made:
                forks.destroy(name)
                say("Bench destroyed.")
        finally:
            keep_awake(False)
