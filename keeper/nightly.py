"""Each night, rescue the files in AsPrinted/Inbox that have not been rescued before.

A file is remembered by its Box id and sha1. It runs once, and again only when a new version of it is put in the
Inbox. Files go through the same queue as the page, one at a time, so a visitor's run is never pushed out.

    python -m keeper.nightly
"""
import sys
import time

from . import box, inbox, jobs, runs

# The automation stops this script after an hour. No new file is started after 50 minutes, so the last one can finish.
STOP_STARTING_S = 50 * 60


def main():
    started = time.time()
    try:
        with box.client() as client:
            entries = inbox.waiting(client)
    except (box.BoxError, OSError) as e:
        print(f"Could not read AsPrinted/Inbox, so no file was rescued tonight: {e}")
        return 1
    done, waiting = runs.rescued_keys(), runs.queued_box_ids("box")
    new = [e for e in entries if (e["id"], e["sha1"]) not in done and e["id"] not in waiting]
    print(f"{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}: {len(entries)} files in AsPrinted/Inbox, "
          f"{len(entries) - len(new)} rescued before or already waiting, {len(new)} to rescue.")
    failed = 0
    for entry in new:
        if time.time() - started > STOP_STARTING_S:
            print(f"Stopped starting new files after {STOP_STARTING_S // 60} minutes. The rest wait for tomorrow night.")
            break
        jobs.keep_awake(True, hold="30m")  # nothing else holds the Sprite awake at night
        try:
            run_id = runs.submit_box(entry["id"], entry["name"])
        except runs.Busy as e:
            print(f"{entry['name']} was not started: {e} It waits for tomorrow night.")
            break
        while (run := runs.get(run_id))["status"] not in ("done", "failed"):
            time.sleep(5)
        if run["status"] == "done":
            print(f"{entry['name']}: {run['receipt']['stamp']}, saved to AsPrinted/Rescued/{run['receipt']['box_folder']}.")
        else:
            failed += 1
            print(f"{entry['name']}: {run['error']} It is tried again tomorrow night.")
    jobs.keep_awake(False)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
