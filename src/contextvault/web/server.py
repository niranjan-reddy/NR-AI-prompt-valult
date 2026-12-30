"""FastAPI application for the desktop and LAN web companion."""

from fastapi import FastAPI

from contextvault.db.repository import SnippetRepository
from contextvault.web.routes import create_router


def create_app(repository: SnippetRepository | None = None) -> FastAPI:
    """Create a web companion backed by the desktop's shared SQLite file."""
    app = FastAPI(title="ContextVault Web Companion", docs_url=None, redoc_url=None)
    app.include_router(create_router(repository if repository is not None else SnippetRepository()))
    return app