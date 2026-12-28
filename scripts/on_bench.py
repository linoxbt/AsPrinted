"""Run one of the engine's proofs on a fresh bench fork, from the keeper.

The keeper may not open a .pub file, so the proof runs on a bench with no internet and no connectors. It goes
through the keeper's run queue, so it never needs a second fork while a visitor's run is going.

    python scripts/record.py EV-06 --where sprite -- python scripts/on_bench.py EV-06
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from keeper import runs  # noqa: E402


def main(claim):
    if not re.fullmatch(r"EV-(0[6-9]|1[01])", claim):
        print(f"RESULT {claim} is not one of the engine's proofs (EV-06 to EV-11), so it was not run.")
        return 2
    run_id = runs.queue(claim, "proof")
    while True:
        run = runs.get(run_id)
        if run["status"] in ("done", "failed"):
            break
        time.sleep(5)
    for line in run["lines"]:
        print("#", line)
    if run["status"] == "failed":
        print(f"RESULT The bench run stopped before {claim} finished: {run['error']}")
        return 1
    print(run["receipt"]["output"].rstrip())
    return run["receipt"]["exit"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
