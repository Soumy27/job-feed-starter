"""Tiny job feed for freshers. Read data/jobs.json, clean it, and filter it."""
import json, re
from datetime import date

CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram", "delhi": "New Delhi", "navi mumbai": "Mumbai"}

def load(path="data/jobs.json"):
    with open(path) as f:
        return json.load(f)

def _clean(text):
    """Trim and collapse inner spaces; None becomes ''."""
    return " ".join((text or "").split())

def normalize_city(city):
    c = _clean(city)
    return CITY_ALIASES.get(c.lower(), c.title())

def min_years(experience):
    """Smallest number of years a post accepts. 'Fresher'/'Internship' = 0."""
    e = _clean(experience).lower()
    if re.search(r"\b(freshers?|interns?|internship)\b", e):  # whole words, so "International" doesn't match
        return 0
    nums = re.findall(r"\d+", e)
    return min(int(n) for n in nums) if nums else None

def is_fresher(job):
    """A post is for freshers if it accepts 0 or 1 years."""
    y = min_years(job.get("experience"))
    return y is not None and y <= 1

def dedupe(jobs):
    """Remove the same post listed twice (same company + title + city)."""
    seen, out = set(), []
    for j in jobs:
        k = (_clean(j.get("company")).lower(), _clean(j.get("title")).lower(), normalize_city(j.get("city")))
        if k not in seen:
            seen.add(k)
            out.append(j)
    return out

def fresher_feed(jobs):
    # Filter first, so a senior post can't knock out a fresher post with the same key.
    freshers = [j for j in jobs if is_fresher(j)]
    return [dict(j, city=normalize_city(j["city"])) for j in dedupe(freshers)]

def _posted(job):
    """posted_on as a date for sorting; missing or odd dates sort last."""
    try:
        return date.fromisoformat(_clean(job.get("posted_on")))
    except ValueError:
        return date.min

def search(jobs, city=None, role_contains=None, fresher_only=True):
    """Filter by city and title text, newest first. None or '' means no filter."""
    if fresher_only:
        out = fresher_feed(jobs)
    else:
        out = [dict(j, city=normalize_city(j.get("city"))) for j in dedupe(jobs)]
    if _clean(city):
        out = [j for j in out if j["city"] == normalize_city(city)]
    if _clean(role_contains):
        q = _clean(role_contains).lower()
        out = [j for j in out if q in _clean(j.get("title")).lower()]
    return sorted(out, key=_posted, reverse=True)
