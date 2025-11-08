"""Server package exposing FastAPI SSE app."""

from .sse import app, create_app

__all__ = ["app", "create_app"]

