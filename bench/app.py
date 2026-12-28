"""The bench service. It runs on a fork with no internet and no connectors, one file per fork.

Only the keeper can reach it, through a service grant. Every reply is JSON or one file from a fixed list.
"""
import json
import re
import secrets
import subprocess
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from engine.render import page_count, page_png, soffice
from engine.repair import installed_fonts
from engine.run import look, repair

MAX_BYTES = 25 * 1024 * 1024
MAX_TRIES = 40
WORK = Path("/tmp/bench")
FILES = {
    "hidden-picture.png": ("hidden-picture.png", "image/png"),
    "plain.pdf": ("plain.pdf", "application/pdf"),
    "rescued.pdf": ("rescued.pdf", "application/pdf"),
    "rescued.odg": ("rescued.odg", "application/vnd.oasis.opendocument.graphics"),
    "receipt.json": ("receipt.json", "application/json"),
    "plain-page1.png": ("plain.pdf", "image/png"),
    "rescued-page1.png": ("rescued.pdf", "image/png"),
    "rescued-text.json": ("rescued.pdf", "application/json"),
}
TEXT_LIMIT = 90_000  # Pinecone takes up to 100 KB of searchable text per page

app = FastAPI()
jobs = {}
one_at_a_time = threading.Lock()


def run(job_id, step):
    state = jobs[job_id]
    try:
        step(state)
    except Exception as e:  # any failure becomes a receipt line, so the keeper can stamp Needs your eyes
        state["error"] = f"The bench could not finish this file: {type(e).__name__}: {e}"
        state["lines"].append(state["error"])
        state["status"] = "failed"


def do_look(state):
    state["job"] = look(state["path"], state["out"], state["lines"].append)
    state["status"] = "done" if state["job"]["done"] else "looked"


def do_plain(state):
    """LibreOffice's conversion and nothing else: no checks and no stamp, so a person can judge the page blind."""
    made = soffice(state["path"], "pdf", state["out"])
    made.rename(state["out"] / "plain.pdf")
    state["pages"] = page_count(state["out"] / "plain.pdf")
    state["lines"].append(f"Converted with LibreOffice: {state['pages']} pages.")
    state["status"] = "done"


def do_repair(state):
    repair(state["job"], state["plans"], state["tries"])
    state["rounds"] = state.get("rounds", 0) + 1
    state["status"] = "done"


def second_round(state):
    """One more round is allowed only after the built-in search ended in Needs your eyes, and only with plans."""
    receipt = state.get("job", {}).get("receipt", {})
    return state["status"] == "done" and state.get("rounds") == 1 and receipt.get("stamp") == "Needs your eyes"


@app.get("/healthz")
def healthz():
    return {"ok": True}


async def take(request, name, step, status):
    if not re.fullmatch(r"[\w .()-]{1,120}\.pub", name, re.I):
        raise HTTPException(400, "The file name must end in .pub and use plain letters and numbers.")
    body = await request.body()
    if not body or len(body) > MAX_BYTES:
        raise HTTPException(413, f"The file must be between 1 byte and {MAX_BYTES // 1024 // 1024} MB.")
    if not one_at_a_time.acquire(blocking=False):  # never released: a fork is thrown away after one file
        raise HTTPException(409, "This bench already has a file. Each file gets its own fork.")
    job_id = secrets.token_hex(8)
    folder = WORK / job_id
    folder.mkdir(parents=True)
    path = folder / name
    path.write_bytes(body)
    jobs[job_id] = {"status": status, "lines": [], "path": path, "out": folder / "out"}
    threading.Thread(target=run, args=(job_id, step), daemon=True).start()
    return {"id": job_id}


@app.post("/look")
async def start_look(request: Request, name: str):
    return await take(request, name, do_look, "looking")


@app.post("/plain")
async def start_plain(request: Request, name: str):
    return await take(request, name, do_plain, "converting")


@app.post("/repair/{job_id}")
async def start_repair(job_id: str, request: Request):
    state = jobs.get(job_id)
    if state is None:
        raise HTTPException(404, "No such job on this bench.")
    again = second_round(state)
    if state["status"] != "looked" and not again:
        raise HTTPException(409, f"This job is {state['status']}, so there is nothing to repair.")
    body = await request.json()
    plans, tries = body.get("plans", []), body.get("tries", 24)
    if not isinstance(plans, list) or not isinstance(tries, int) or not 2 <= tries <= MAX_TRIES:
        raise HTTPException(400, f"Send plans as a list and tries as a whole number from 2 to {MAX_TRIES}.")
    if again and not plans:
        raise HTTPException(400, "A second round needs at least one plan. The built-in search has already run.")
    if again:
        state["lines"].append(f"Trying again with {len(plans[:4])} suggested plans.")
    state.update(status="repairing", plans=plans[:4], tries=tries)  # valid_plan() checks each plan inside repair()
    threading.Thread(target=run, args=(job_id, do_repair), daemon=True).start()
    return {"id": job_id}


@app.get("/job/{job_id}")
def job_status(job_id: str):
    state = jobs.get(job_id)
    if state is None:
        raise HTTPException(404, "No such job on this bench.")
    reply = {"status": state["status"], "lines": state["lines"], "pages": state.get("pages")}
    if "job" in state:
        reply["receipt"] = state["job"]["receipt"]
    if state["status"] == "done" and "job" in state:
        reply["choices"] = {"fonts": sorted(installed_fonts()), "widths": [w for w in range(60, 131, 5)]}
    return reply


def rescued_text(pdf):
    """The words on each rescued page, for search. Read here, so the keeper never parses what came from a file."""
    pages = []
    for number in range(1, page_count(pdf) + 1):
        text = subprocess.run(["pdftotext", "-layout", "-f", str(number), "-l", str(number), str(pdf), "-"],
                              capture_output=True, text=True, timeout=60, check=True).stdout
        pages.append({"page": number, "text": " ".join(text.split())[:TEXT_LIMIT]})
    out = pdf.with_name("rescued-text.json")
    out.write_text(json.dumps(pages))
    return out


@app.get("/job/{job_id}/file/{name}")
def job_file(job_id: str, name: str):
    state = jobs.get(job_id)
    page = re.fullmatch(r"plain-page([1-8])\.png", name)
    if state is None or (name not in FILES and not page):
        raise HTTPException(404, "No such file.")
    source, kind = FILES.get(name) or ("plain.pdf", "image/png")
    path = state["out"] / source
    if not path.exists():
        raise HTTPException(404, "This job has not made that file.")
    if page:
        number = int(page.group(1))
        if number > page_count(path):
            raise HTTPException(404, "The plain conversion has fewer pages than that.")
        path = page_png(path, number, 100)
    elif name.endswith("-page1.png"):
        path = page_png(path, 1, 100)
    elif name == "rescued-text.json":
        path = rescued_text(path)
    download = name.endswith((".pdf", ".odg"))
    return FileResponse(path, media_type=kind, filename=name if download else None,
                        content_disposition_type="attachment" if download else "inline")
