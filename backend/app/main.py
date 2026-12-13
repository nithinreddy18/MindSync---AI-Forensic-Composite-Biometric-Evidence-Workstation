# Compatibility shim so both `uvicorn main:app` and `uvicorn app.main:app --app-dir backend`
# load the full MindSync T1-22 FastAPI application with `/api/cases`, `/api/health`, etc.
from main import app

__all__ = ["app"]

