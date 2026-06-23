# -*- coding: utf-8 -*-
"""Z-code Enterprise application entrypoint.

Forked from QwenPaw Enterprise (https://github.com/agentscope-ai/QwenPaw).
Copyright (c) 2024-2025 agentscope-ai. Licensed under Apache License 2.0.
"""
import logging
import os
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.database.connection import init_db, seed_default_admin
from app.routers import auth_router, qa_router, kb_router, remote_kb_router, analytics_router, workspace_router, settings_router, work_router, model_gateway_router, terminal_router, work_sessions
from app.routers import _work_history_helper

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_default_admin()
    yield


app = FastAPI(
    title="Z-code Enterprise",
    description="Enterprise wrapper that keeps complex configuration admin-facing and operator UX Codex-aligned.",
    version="1.0.0",
    lifespan=lifespan,
)

# Explicit CORS allow-list. The wildcard combination
# `allow_origins=["*"], allow_credentials=True` is rejected by browsers per
# the CORS spec, so we read a comma-separated env var and default to the
# dev hosts (Vite on 3000 and the alternative 5173).
_origins_env = os.getenv("ZCODE_CORS_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:5173,http://localhost:5173")
_cors_origins = [o.strip() for o in _origins_env.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,  # v8-fix: httpOnly cookies require this; safe with explicit allow_origins list
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    expose_headers=["X-Request-ID"],
    max_age=600,
)

app.include_router(auth_router.router)
app.include_router(qa_router.router)
app.include_router(kb_router.router)
app.include_router(workspace_router.router)
app.include_router(settings_router.router)
app.include_router(model_gateway_router.router)
app.include_router(_work_history_helper.work_history_router)
app.include_router(terminal_router.router)
app.include_router(work_sessions.router)


@app.middleware("http")
async def catch_exceptions_middleware(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        logger.error("Unhandled exception: %s", exc)
        logger.error(traceback.format_exc())
        # v5-N2-bis fix: mirror the CORS allow-list on unhandled-exception
        # responses. Without these headers, a 500 raised before CORSMiddleware
        # runs is rejected by the browser ("No Access-Control-Allow-Origin")
        # and the operator only sees a generic network error.
        origin = request.headers.get("origin")
        resp = JSONResponse(status_code=500, content={"detail": str(exc)})
        if origin in _cors_origins:
            resp.headers["Access-Control-Allow-Origin"] = origin
            resp.headers["Vary"] = "Origin"
            resp.headers["Access-Control-Allow-Credentials"] = "false"
        return resp


# v22-desktop: when the React build is present, the "/" route is
# served by StaticFiles below (returns index.html for SPA fallback).
# Keep the JSON info route only for the API-only / dev mode.
import sys as _sys2
_dist_dir_check = (
    os.path.join(getattr(_sys2, "_MEIPASS", ""), "frontend_dist")
    if getattr(_sys2, "_MEIPASS", None)
    else os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))
)
if not os.path.isdir(_dist_dir_check):
    @app.get("/")
    async def root():
        return {"message": "Z-code Enterprise API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)


app.include_router(work_router.router)
app.include_router(remote_kb_router.router)
app.include_router(analytics_router.router)

# v22-desktop: serve the built React frontend from frontend/dist/.
# In dev:  backend/app/main.py -> <project>/frontend/dist
# In a PyInstaller bundle: _MEIPASS/frontend_dist (data dir we declared
# in zcode-desktop.spec). Either way, we mount StaticFiles at "/".
import sys as _sys
_bundle_root = getattr(_sys, "_MEIPASS", None)
if _bundle_root:
    _dist_dir = os.path.join(_bundle_root, "frontend_dist")
else:
    _dist_dir = os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
    )
if os.path.isdir(_dist_dir):
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse
    import fastapi as _fastapi

    # 1) Mount /assets/* etc. for the actual static files.
    #    StaticFiles with html=True only does SPA fallback for directory
    #    paths, not arbitrary URLs like /login, so we layer our own
    #    catch-all on top.
    app.mount("/assets", StaticFiles(directory=os.path.join(_dist_dir, "assets")), name="desktop-assets")

    # 2) Catch-all SPA fallback. Anything that isn't /api/* or /health
    #    or a real static file path gets the React index.html. This is
    #    what makes /login, /work, /qa, etc. all load the React app
    #    and let BrowserRouter handle the URL.
    @app.exception_handler(404)
    async def _spa_fallback(request, exc):
        path = request.url.path
        # Never override API 404s (the API has its own 404 contract).
        if path.startswith("/api/") or path == "/health":
            return _fastapi.responses.JSONResponse(
                status_code=404, content={"detail": "Not Found"}
            )
        # Serve index.html for everything else.
        index_file = os.path.join(_dist_dir, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file, media_type="text/html")
        return _fastapi.responses.JSONResponse(
            status_code=404, content={"detail": "index.html not built"}
        )

    # 3) Root path also serves the React app.
    @app.get("/")
    async def _spa_root():
        index_file = os.path.join(_dist_dir, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file, media_type="text/html")
        return {"message": "Z-code Enterprise API"}

    logger.info("desktop: serving frontend dist at / from %s", _dist_dir)
else:
    logger.info("desktop: no frontend/dist/ found; API-only at %s", _dist_dir)

