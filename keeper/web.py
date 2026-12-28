"""The public pages. Anyone can stamp one of the public sample files and watch it happen."""
import json
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import runs

HERE = Path(__file__).parent
sys.path.insert(0, str(runs.ROOT))
from scripts.scorecard import claims  # noqa: E402

LIMITS = json.loads((runs.ROOT / "engine" / "limits.json").read_text())
# The spec keeps the saved picture and saved words out of public view until the entry is submitted.
# While QUIET is on, the pages and the run data leave them out. Turn it off on Friday.
QUIET = True
HUSH = ("hidden picture", "stored words", "match")
HIDDEN_FILES = ("hidden-picture.png", "receipt.json")


def shown(run):
    if not QUIET or run is None:
        return run
    run = dict(run)
    run["lines"] = [line for line in run["lines"] if not any(w in line.lower() for w in HUSH)]
    if run["receipt"]:
        run["receipt"] = {k: run["receipt"][k] for k in ("file", "stamp", "seconds", "libreoffice", "tries") if k in run["receipt"]}
    run["files"] = [f for f in run["files"] if f not in HIDDEN_FILES]
    return run


@asynccontextmanager
async def lifespan(app):
    runs.start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
pages = Jinja2Templates(directory=HERE / "templates")
pages.env.filters["when"] = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%-d %b, %H:%M UTC")


@app.middleware("http")
async def headers(request: Request, call_next):
    reply = await call_next(request)
    reply.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self'; frame-ancestors 'none'"
    reply.headers["X-Content-Type-Options"] = "nosniff"
    reply.headers["Referrer-Policy"] = "no-referrer"
    return reply


def page(request, name, **extra):
    common = {"page": name, "quiet": QUIET, "per_day": runs.PER_DAY, "left": max(0, runs.PER_DAY - runs.used_today())}
    return pages.TemplateResponse(request, f"{name}.html", {**common, **extra})


def app_page(request, name, **extra):
    """A page inside the app. The sidebar lists recent runs on every one of them."""
    return page(request, name, recent=extra.pop("recent", None) or runs.recent(), **extra)


@app.get("/")
def home(request: Request):
    return page(request, "home", samples=runs.samples(), latest=shown(runs.latest()))


@app.get("/app")
def check(request: Request):
    return app_page(request, "check", samples=runs.samples(), latest=shown(runs.latest()))


@app.get("/app/how")
def how(request: Request):
    if QUIET:
        raise HTTPException(404, "This page is not up yet.")
    return app_page(request, "how", latest=runs.latest())


@app.get("/app/stamps")
def stamps(request: Request):
    return app_page(request, "stamps", limits=LIMITS, counts=runs.counts(), recent=runs.recent(runs.KEEP_RUNS))


@app.get("/app/runs")
def history(request: Request):
    return app_page(request, "runs", recent=runs.recent(runs.KEEP_RUNS), counts=runs.counts(), keep=runs.KEEP_RUNS)


@app.get("/app/proof")
def proof(request: Request):
    book, rows = claims()
    return app_page(request, "proof", claims=rows, proven=sum(c["counts"] for c in rows))


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.post("/runs")
async def start_run(request: Request):
    body = await request.json()
    try:
        return {"id": runs.submit(str(body.get("file", "")))}
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except runs.Busy as e:
        return JSONResponse({"error": str(e)}, status_code=429)


@app.get("/runs/{run_id}")
def run_status(run_id: str):
    run = shown(runs.get(run_id))
    if run is None:
        raise HTTPException(404, "There is no run with that number.")
    return run


@app.get("/runs/{run_id}/{name}")
def run_file(run_id: str, name: str):
    run = shown(runs.get(run_id))
    if run is None or name not in run["files"]:
        raise HTTPException(404, "That file is not part of this run.")
    stem = Path(run["file"]).stem
    download = {"rescued.pdf": f"{stem}.pdf", "rescued.odg": f"{stem}.odg", "receipt.json": f"{stem} receipt.json"}
    path = runs.folder(run_id) / name
    if name in download:
        return FileResponse(path, filename=download[name])
    return FileResponse(path, media_type="image/png")


@app.get("/{old}")
def moved(old: str, request: Request):
    # The pages lived at the top level for one day; links to them still work.
    if old not in ("check", "how", "stamps", "runs", "proof"):
        raise HTTPException(404, "There is no page here.")
    target = "/app" if old == "check" else f"/app/{old}"
    return RedirectResponse(target + (f"?{request.url.query}" if request.url.query else ""), status_code=301)
