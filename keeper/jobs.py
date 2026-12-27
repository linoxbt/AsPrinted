"""One file's trip through a fresh bench: fork, look, repair, collect, destroy."""
import subprocess
import time
from pathlib import Path

import httpx

from . import forks

DEADLINE_S = 300
COLLECT = ("receipt.json", "rescued.pdf", "rescued.odg", "hidden-picture.png", "plain-page1.png", "rescued-page1.png")


class JobError(RuntimeError):
    pass


def keep_awake(on):
    """A Sprite sleeps 30 seconds after its last request, and a job's background work doesn't count."""
    subprocess.run(["sprite-env", "keep-awake", *(["--for", "15m"] if on else ["--release"])],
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
                bench.post(f"/repair/{job}", json={"plans": list(plans), "tries": tries}).raise_for_status()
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
