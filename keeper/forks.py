"""Fork, run and destroy benches from inside the keeper. No token: the platform checks the keeper's grants.

The fork call goes to the Sprite's local bridge, the same one sprite-env uses. See docs/DECISIONS.md.
"""
import json
import secrets
import subprocess
import time

import httpx

TEMPLATE = "bench-template"
CHECKPOINT = "v7"
PREFIX = "bench-job-"
BRIDGE = httpx.HTTPTransport(uds="/.sprite/api.sock")


class ForkError(RuntimeError):
    pass


def new_name():
    return f"{PREFIX}{time.strftime('%m%d-%H%M%S', time.gmtime())}-{secrets.token_hex(2)}"


def fork(name, tries=5):
    """The reply is a stream that answers 200 even when the fork failed, so the last line decides."""
    if not name.startswith(PREFIX):
        raise ForkError(f"Refusing to create {name}: bench names must start with {PREFIX}")
    for attempt in range(tries):
        with httpx.Client(transport=BRIDGE, base_url="http://sprite.internal", timeout=120) as bridge:
            reply = bridge.post(f"/v1/sprites/{TEMPLATE}/control/fork", json={"id": CHECKPOINT, "new_sprite_name": name})
        last = json.loads(reply.text.strip().splitlines()[-1]) if reply.text.strip() else {}
        if reply.status_code == 200 and last.get("type") == "fork":
            return last["sprite_name"]
        busy = reply.status_code == 429 or "fork_source_busy" in reply.text
        if not busy or attempt == tries - 1:
            raise ForkError(f"The bench could not be forked (HTTP {reply.status_code}): {reply.text[-300:]}")
        time.sleep(2 * (attempt + 1))


def guest(*args, timeout=60):
    done = subprocess.run(["sprite-env", *args], capture_output=True, text=True, timeout=timeout)
    if done.returncode != 0:
        raise ForkError(f"sprite-env {args[0]} {args[1] if len(args) > 1 else ''} failed: {done.stderr.strip()[-300:]}")
    return done.stdout


def run_on(name, argv, timeout_s=120):
    """Run a command on a bench and return (exit status, output)."""
    if not name.startswith(PREFIX):
        raise ForkError(f"Refusing to run commands on {name}: only {PREFIX} forks")
    out = guest("sprite", "exec", name, "--no-stream", "--timeout-ms", str(timeout_s * 1000), "--", *argv, timeout=timeout_s + 30)
    reply = json.loads(out.strip().splitlines()[-1])
    return reply.get("exit_status"), reply.get("stdout", "") + reply.get("stderr", "")


def destroy(name):
    """The destroy grant also covers the template, because labels are the only selector. Refuse it here."""
    if not name.startswith(PREFIX):
        raise ForkError(f"Refusing to destroy {name}: only {PREFIX} forks may be destroyed")
    guest("sprite", "destroy", name)
    for _ in range(45):  # destroy answers "deleting"; until it is gone it still counts toward the plan's 3 Sprites
        if name not in benches():
            return
        time.sleep(2)
    raise ForkError(f"{name} was still there 90 seconds after it was destroyed")


def benches():
    """Every bench Sprite the keeper's fork grant can see, the template included."""
    world = json.loads(guest("discover"))
    names = set()
    for grant in world.get("service_grants", []):
        if grant.get("service_name") == "sprite.fork":
            names.update(d["name"] for d in grant.get("destinations", []))
    return sorted(names)


def forks():
    return [n for n in benches() if n.startswith(PREFIX)]


def sweep():
    """Run when the keeper starts. Jobs run one at a time inside the keeper, so any fork left now is an orphan."""
    for name in forks():
        destroy(name)


def bench_url(name):
    return f"http://bench--{name}.sprite.internal"
