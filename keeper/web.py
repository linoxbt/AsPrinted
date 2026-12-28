"""The public pages. Anyone can stamp one of the public sample files and watch it happen."""
import json
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import runs

HERE = Path(__file__).parent
sys.path.insert(0, str(runs.ROOT))
from scripts.scorecard import claims  # noqa: E402

LIMITS = json.loads((runs.ROOT / "engine" / "limits.json").read_text())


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
    common = {"page": name, "per_day": runs.PER_DAY, "left": max(0, runs.PER_DAY - runs.used_today())}
    return pages.TemplateResponse(request, f"{name}.html", {**common, **extra})


@app.get("/")
def home(request: Request):
    return page(request, "home", samples=runs.samples(), latest=runs.latest())


@app.get("/check")
def check(request: Request):
    return page(request, "check", samples=runs.samples(), recent=runs.recent(), latest=runs.latest())


@app.get("/how")
def how(request: Request):
    return page(request, "how", latest=runs.latest())


@app.get("/stamps")
def stamps(request: Request):
    return page(request, "stamps", limits=LIMITS, counts=runs.counts(), recent=runs.recent(runs.KEEP_RUNS))


@app.get("/runs")
def history(request: Request):
    return page(request, "runs", recent=runs.recent(runs.KEEP_RUNS), counts=runs.counts(), keep=runs.KEEP_RUNS)


@app.get("/proof")
def proof(request: Request):
    book, rows = claims()
    return page(request, "proof", claims=rows, proven=sum(c["counts"] for c in rows))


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
    run = runs.get(run_id)
    if run is None:
        raise HTTPException(404, "There is no run with that number.")
    return run


@app.get("/runs/{run_id}/{name}")
def run_file(run_id: str, name: str):
    run = runs.get(run_id)
    if run is None or name not in run["files"]:
        raise HTTPException(404, "That file is not part of this run.")
    stem = Path(run["file"]).stem
    download = {"rescued.pdf": f"{stem}.pdf", "rescued.odg": f"{stem}.odg", "receipt.json": f"{stem} receipt.json"}
    path = runs.folder(run_id) / name
    if name in download:
        return FileResponse(path, filename=download[name])
    return FileResponse(path, media_type="image/png")
