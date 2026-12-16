import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .album import book
from . import canvas, revisit, backup
from .binding import Pairing
from .story import Story, maintain
from .daily import organize_days
from .extraction import Library
from .runtime import Conflict, Runtime


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int
    note: str = Field(min_length=1, max_length=1000000, default="")
    caption: str = ""
    event: str = ""
    transcript: str = ""


class Album(BaseModel):
    photosOnly: bool = False
    title: str = ""
    ids: list[str]
    versions: dict[str, int] = {}


def create(store, pairing=None, *, device_config=None):
    pairing = pairing or Pairing(store)

    @asynccontextmanager
    async def lifespan(app):
        from .plugin import connect
        store.library = Library(store)
        connection = await connect(store)
        for slot in pairing.members():
            pairing.launch(slot)
        store.story = Story(store)
        storyteller = asyncio.create_task(maintain(store.story))
        worker = asyncio.create_task(organize_days(store))
        reminders = asyncio.create_task(revisit.maintain(store)) if device_config else None
        try:
            yield
        finally:
            if reminders:
                reminders.cancel()
                await asyncio.gather(reminders, return_exceptions=True)
            storyteller.cancel()
            worker.cancel()
            await asyncio.gather(worker, storyteller, return_exceptions=True)
            await pairing.close()
            await connection.aclose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    pairing.mount(app)
    if device_config is not None:
        from .setup import mount
        mount(app, device_config)
        revisit.mount(app, store)
        backup.mount(app, store)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @app.middleware("http")
    async def local(req: Request, call_next):
        if req.method != "GET" and req.headers.get("x-ours") != "1":
            return Response(status_code=403)
        res = await call_next(req)
        res.headers["Cache-Control"] = "no-store"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; frame-ancestors 'none'"
        )
        return res

    @app.exception_handler(ValueError)
    async def invalid(req, err):
        return JSONResponse({"detail": str(err)}, 400)

    @app.exception_handler(Conflict)
    async def conflict(req, err):
        return JSONResponse({"detail": "记录已经更改"}, 409)

    @app.exception_handler(KeyError)
    async def missing(req, err):
        return JSONResponse({"detail": "记录不存在"}, 404)

    @app.get("/story")
    async def story():
        return store.story.read()

    @app.get("/timeline")
    async def timeline():
        library = store.library
        days = library.timeline(display=True)
        for day in days:
            for item in day["memories"]:
                item["versions"] = [library.versions[key] for key in item["sources"]]
        return days

    @app.get("/folders")
    async def folders():
        return store.library.folders()

    @app.get("/api")
    def listing(q: str = ""):
        return store.entries(q)

    @app.patch("/api/{key}")
    def edit(key: str, payload: Edit):
        return store.edit(key, **payload.model_dump(exclude_unset=True))

    @app.delete("/api/{key}")
    def remove(key: str, version: int):
        return store.remove(key, version)

    @app.get("/asset/{key}")
    def asset(key: str):
        data, _, kind = store.media(key)
        return Response(
            data, media_type="image/jpeg" if kind == "image" else "audio/mpeg"
        )

    @app.get("/asset/{key}/original")
    def download(key: str):
        data, name, _ = store.media(key, True)
        return Response(
            data,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": "attachment; filename*=UTF-8''" + quote(name)
            },
        )

    @app.get("/canvas")
    def draft():
        return canvas.load(store)

    @app.post("/canvas/generate")
    async def generate():
        try:
            return await canvas.compose(store)
        except (ValueError, Conflict):
            raise
        except Exception:
            return JSONResponse({"detail": "相册整理暂时不可用，原有草稿已保留。"}, 503)

    @app.patch("/canvas")
    def save_draft(payload: dict):
        previous = payload.pop("previous", None)
        if previous is None:
            return canvas.save(store, payload)
        raw = canvas._snapshot(store)
        if not raw or previous != canvas.load(store):
            raise Conflict()
        return canvas.save(store, payload, expected=raw)

    @app.post("/canvas/pdf")
    def export_draft(payload: dict):
        return Response(canvas.export(store, payload), media_type="application/pdf")

    @app.post("/album")
    def album(payload: Album):
        return Response(
            book(store, **payload.model_dump()), media_type="application/pdf"
        )

    dist = Path(__file__).resolve().parents[1] / "web" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        create(Runtime(os.getenv("COUPLE_HOME", "data"))),
        host="127.0.0.1",
        port=int(os.getenv("COUPLE_PORT", "8766")),
    )
