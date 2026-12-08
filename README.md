# job-feed-starter (practice repo for a hiring task)

A small Python job feed. `jobfeed/feed.py` cleans `data/jobs.json` (325 fictional posts) into a fresher-only feed.
Backend track: `search()` in `jobfeed/feed.py`, served over HTTP by FastAPI in `app.py`. See `NOTES.md` and `ISSUE.md`.

**Live API:** https://job-feed-starter-ashy.vercel.app
- `GET /jobs?city=Pune&q=analyst`: fresher jobs as JSON, newest first. Params: `city`, `q` (title contains), `fresher_only` (default `true`)
- `GET /health` · `GET /docs` (interactive docs)

## Run locally
```bash
pip install -r requirements.txt
pytest -q                  # 25 tests
uvicorn app:app --reload   # http://127.0.0.1:8000/jobs?city=Pune&q=analyst
```
