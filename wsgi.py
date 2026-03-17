"""WSGI entrypoint for production (e.g. gunicorn)."""
from pathlib import Path

from elenchus.server import create_app

app = create_app(Path("/app/ui"))
