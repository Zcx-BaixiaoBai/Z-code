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
from app.routers import auth_router, qa_router, kb_router, workspace_router, settings_router, work_router, model_gateway_router, terminal_router, work_sessions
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

