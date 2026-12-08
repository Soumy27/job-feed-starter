"""HTTP API for the fresher job feed. Run: uvicorn app:app --reload"""
from pathlib import Path

from fastapi import FastAPI

from jobfeed.feed import load, search

DATA = Path(__file__).parent / "data" / "jobs.json"
JOBS = load(DATA)  # loaded once at startup, path relative to this file

app = FastAPI(title="Job feed")


@app.get("/")
def index():
    """Landing route so the bare URL isn't a 404; lists what the API offers."""
    return {
        "name": "Fresher job feed API",
        "endpoints": {
            "/jobs": "Fresher jobs, newest first. Query: city, q (title contains), fresher_only (default true)",
            "/jobs?city=Pune&q=analyst": "Example search",
            "/health": "Status and number of loaded jobs",
            "/docs": "Interactive API docs",
        },
    }


@app.get("/health")
def health():
    return {"status": "ok", "jobs": len(JOBS)}


@app.get("/jobs")
def jobs(city: str | None = None, q: str | None = None, fresher_only: bool = True):
    """GET /jobs?city=Pune&q=analyst -> matching jobs as JSON, newest first."""
    return search(JOBS, city=city, role_contains=q, fresher_only=fresher_only)
