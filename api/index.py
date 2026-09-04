# ==========================================================================
# VERCEL ENTRYPOINT
# Vercel's @vercel/python builder imports this module and looks for a
# module-level ASGI callable named `app`. Everything else (routing, CORS,
# error handling) lives in app/main.py so the same application object runs
# unchanged under `uvicorn app.main:app` locally and in Docker.
# ==========================================================================
import os
import sys

# The function is executed with api/ as the script's directory; the project
# root (which holds the `app` package) must be importable from it.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app  # noqa: E402

__all__ = ["app"]
