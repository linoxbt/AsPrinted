"""The pages. One set of code serves two addresses.

The public site lets anyone stamp a public sample file and read every proof. The desk is the same app with
uploads and Box added. It runs as its own Sprite service that stays behind Fly's sign-in, so a stranger's file
never reaches it, and its runs are never shown on the public site.
"""
import json
import re
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import blind, box, inbox, runs, search

HERE = Path(__file__).parent
EVIDENCE = runs.ROOT / "evidence"
sys.path.insert(0, str(runs.ROOT))
from scripts.scorecard import claims  # noqa: E402

LIMITS = json.loads((runs.ROOT / "engine" / "limits.json").read_text())
# The spec keeps the saved picture and saved words out of public view until the entry is submitted.
# While QUIET is on, the public pages and the public run data leave them out. Turn it off on Friday.
QUIET = True
HUSH = ("hidden picture", "stored word", "match", "thumbnail")
HIDDEN_FILES = ("hidden-picture.png", "receipt.json")
# These two claims count words the file stores for itself, so their whole record waits, not just some lines.
HELD_CLAIMS = ("EV-08", "EV-10")
HELD_STATIC = ("/static/answer-key.png",)
HELD_NOTE = "Held back until 1 January. It names the saved picture or the saved words."

pages = Jinja2Templates(directory=HERE / "templates")
pages.env.filters["when"] = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%-d %b, %H:%M UTC")


def hushed(text):
    return any(w in text.lower() for w in HUSH)


def shown(run, quiet):
    if not quiet or run is None:
        return run
    run = dict(run)
    run["lines"] = [line for line in run["lines"] if not hushed(line)]
    if run["receipt"]:
        run["receipt"] = {k: run["receipt"][k] for k in ("file", "stamp", "seconds", "libreoffice", "tries") if k in run["receipt"]}
    run["files"] = [f for f in run["files"] if f not in HIDDEN_FILES]
    return run


def held(lines, quiet):
    """While QUIET is on, lines about the saved picture or saved words are held back and counted, not hidden."""
    if not quiet:
        return lines, 0
    kept = [line for line in lines if not hushed(line)]
    return kept, len(lines) - len(kept)


def evidence(claim, quiet):
    folder = EVIDENCE / claim["id"]
    output = (folder / "output.txt").read_text(encoding="utf-8", errors="replace").splitlines() if (folder / "output.txt").exists() else []
    whole = quiet and claim["id"] in HELD_CLAIMS
    output, held_back = ([], len(output)) if whole else held(output, quiet)
    history = []
    if (folder / "history.jsonl").exists():
        for line in (folder / "history.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                r["result"] = "Held back until 1 January." if whole or (quiet and hushed(r.get("result", ""))) else r.get("result", "")
                history.append(r)
    run = dict(claim["run"]) if claim["run"] else None
    if run and (whole or (quiet and hushed(run.get("result", "")))):
        run["result"] = HELD_NOTE
    target = "Held back until 1 January." if whole else claim["target"]
    return {**claim, "target": target, "run": run, "output": output, "held_back": held_back, "history": history[::-1]}


def make(private=False):
    quiet = QUIET and not private

    @asynccontextmanager
    async def lifespan(app):
        if not private:
            runs.start()  # one worker for both addresses; the desk only adds runs to the queue
        yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

    @app.middleware("http")
    async def headers(request: Request, call_next):
        if quiet and request.url.path in HELD_STATIC:
            reply = PlainTextResponse("This picture is held back until 1 January.", status_code=404)
        else:
            reply = await call_next(request)
        reply.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self'; frame-ancestors 'none'"
        reply.headers["X-Content-Type-Options"] = "nosniff"
        reply.headers["Referrer-Policy"] = "no-referrer"
        return reply

    def other_address(request):
        host = request.url.hostname or ""
        if "--" not in host:
            return None
        return f"https://{'http' if private else 'desk'}--{host.split('--', 1)[1]}"

    def page(request, name, **extra):
        common = {"page": name, "quiet": quiet, "private": private, "other": other_address(request), "took": runs.typical(),
                  "per_day": runs.PER_DAY, "left": max(0, runs.PER_DAY - runs.used_today())}
        return pages.TemplateResponse(request, f"{name}.html", {**common, **extra})

    def app_page(request, name, **extra):
        """A page inside the app. The sidebar lists recent runs on every one of them."""
        return page(request, name, recent=extra.pop("recent", None) or runs.recent(public=not private), **extra)

    def visible(run_id):
        run = runs.get(run_id)
        if run is None or (not private and run["source"] != "sample"):
            return None
        return shown(run, quiet)

    @app.get("/")
    def home(request: Request):
        if private:
            return RedirectResponse("/app", status_code=303)
        return page(request, "home", samples=runs.samples(), latest=shown(runs.latest(), quiet))

    @app.get("/app")
    def check(request: Request):
        return app_page(request, "check", samples=runs.samples(), latest=shown(runs.latest(), quiet))

    @app.get("/app/files")
    def files(request: Request):
        return app_page(request, "files", most=runs.MAX_UPLOAD // 1048576)

    @app.get("/app/box")
    def box_page(request: Request):
        if not private:
            raise HTTPException(404, "Box is only on the desk.")
        waiting, problem, manage = [], None, None
        try:
            manage = box.manage_url()
            with box.client() as client:
                waiting = inbox.waiting(client)
        except (box.BoxError, OSError, ValueError) as e:
            problem = str(e)
        return app_page(request, "box", waiting=waiting, problem=problem, manage=manage)

    @app.get("/app/score")
    def score_page(request: Request):
        if not private:
            raise HTTPException(404, "Scoring is only on the desk.")
        new, problem = [], None
        try:
            new = blind.waiting()
        except (box.BoxError, OSError, ValueError) as e:
            problem = str(e)
        items = blind.items()
        return app_page(request, "score", items=items, new=new, problem=problem, locked=blind.locked(),
                        done=sum(1 for i in items if i["score"]))

    @app.post("/score/start")
    def score_start():
        if not private:
            raise HTTPException(404, "Scoring is only on the desk.")
        for e in blind.waiting():
            runs.queue(e["name"], "blind", box_id=e["id"])
        return RedirectResponse("/app/score", status_code=303)

    @app.post("/score/{box_id}/{word}")
    def score_one(box_id: str, word: str):
        if not private:
            raise HTTPException(404, "Scoring is only on the desk.")
        if not box_id.isdigit() or not (blind.folder(box_id) / "meta.json").exists():
            raise HTTPException(404, "There is no file to score with that number.")
        try:
            blind.score(box_id, word)
        except ValueError as e:
            raise HTTPException(409, str(e))
        return RedirectResponse(f"/app/score#f{box_id}", status_code=303)

    @app.get("/blind/{box_id}/{name}")
    def blind_page(box_id: str, name: str):
        if not private or not box_id.isdigit() or not re.fullmatch(r"page[1-8]\.png", name):
            raise HTTPException(404, "No such page.")
        path = blind.folder(box_id) / name
        if not path.exists():
            raise HTTPException(404, "No such page.")
        return FileResponse(path, media_type="image/png")

    @app.get("/app/how")
    def how(request: Request):
        if quiet:
            raise HTTPException(404, "This page is not up yet.")
        return app_page(request, "how", latest=runs.latest())

    @app.get("/app/runs")
    def history(request: Request):
        return app_page(request, "runs", recent=runs.recent(runs.KEEP_RUNS, public=not private),
                        counts=runs.counts(public=not private), keep=runs.KEEP_RUNS)

    @app.get("/app/search")
    def find(request: Request, q: str = ""):
        found, problem = [], None
        try:
            found = search.find(q) if q.strip() else []
        except (search.SearchError, httpx.HTTPError) as e:
            problem = f"Search is not answering: {e}" if isinstance(e, search.SearchError) else "Search is not answering."
        for f in found:
            run = runs.get(f["run_id"]) if f.get("run_id") else None
            f["link"] = bool(run and run["status"] == "done")
        return app_page(request, "search", q=q[:search.MAX_QUERY], found=found, problem=problem, most=search.MAX_QUERY)

    @app.get("/app/proof")
    def proof(request: Request):
        book, rows = claims()
        rows = [evidence(c, quiet) for c in rows]
        return app_page(request, "proof", claims=rows, proven=sum(c["counts"] for c in rows), limits=LIMITS,
                        failed=[c for c in rows if any(not h["passed"] for h in c["history"])])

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

    @app.post("/uploads")
    async def start_upload(request: Request, name: str = ""):
        if not private:
            raise HTTPException(404, "Uploads are only on the desk.")
        if int(request.headers.get("content-length") or 0) > runs.MAX_UPLOAD:
            return JSONResponse({"error": f"{name} is larger than 25 MB, so it can't be checked here."}, status_code=413)
        try:
            return {"id": runs.submit_upload(name, await request.body())}
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        except runs.Busy as e:
            return JSONResponse({"error": str(e)}, status_code=429)

    @app.post("/box/{file_id}")
    def start_box(file_id: str, name: str = ""):
        if not private:
            raise HTTPException(404, "Box is only on the desk.")
        if not file_id.isdigit() or not name.lower().endswith(".pub"):
            raise HTTPException(400, "That is not a Publisher file in the Box inbox. Go back to the Box page and pick one.")
        try:
            run_id = runs.submit_box(file_id, name)
        except runs.Busy as e:
            raise HTTPException(429, str(e))
        return RedirectResponse(f"/app?run={run_id}", status_code=303)

    @app.get("/runs/{run_id}")
    def run_status(run_id: str):
        run = visible(run_id)
        if run is None:
            raise HTTPException(404, "There is no run with that number.")
        return run

    @app.get("/runs/{run_id}/{name}")
    def run_file(run_id: str, name: str):
        run = visible(run_id)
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
        # The pages lived at the top level for one day, and the stamps page moved to the front page.
        if old not in ("check", "how", "stamps", "runs", "proof"):
            raise HTTPException(404, "There is no page here.")
        target = {"check": "/app", "stamps": "/#stamps"}.get(old, f"/app/{old}")
        return RedirectResponse(target + (f"?{request.url.query}" if request.url.query else ""), status_code=301)

    @app.get("/app/stamps")
    def stamps_moved():
        return RedirectResponse("/#stamps" if not private else "/app/proof#limits", status_code=301)

    return app


app = make()
desk = make(private=True)
