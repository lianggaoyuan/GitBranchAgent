"""FastAPI entry point for the BranchFlow local backend."""

from __future__ import annotations

from pathlib import Path

import sqlite3
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api import branches, chat, messages, settings, workspaces
from branch_context_manager.database import initialize_database


def create_app(database_path: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="BranchFlow API",
        version="1.0.0",
        description="Local HTTP API for BranchFlow workspaces, branches, messages, and chat.",
    )
    app.state.connection = initialize_database(database_path)

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(HTTPException)
    def http_exception_handler(
        request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})

    @app.exception_handler(sqlite3.Error)
    def sqlite_exception_handler(
        request: Request,
        exc: sqlite3.Error,
    ) -> JSONResponse:
        return JSONResponse(status_code=500, content={"error": f"数据库错误：{exc}"})

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "BranchFlow", "version": "1.0.0"}

    app.include_router(workspaces.router)
    app.include_router(branches.router)
    app.include_router(messages.router)
    app.include_router(chat.router)
    app.include_router(settings.router)

    return app


app = create_app()
