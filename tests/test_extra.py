import copy
import warnings

from jobfeed.feed import normalize_city, min_years, is_fresher, dedupe, fresher_feed, load, search

with warnings.catch_warnings():  # starlette warns about httpx on import; not our code
    warnings.simplefilter("ignore")
    from fastapi.testclient import TestClient

from app import app, JOBS

client = TestClient(app)


def test_city_extra_spaces_and_aliases():
    assert normalize_city("  Bangalore ") == "Bengaluru"
    assert normalize_city("Navi Mumbai") == "Mumbai"
    assert normalize_city("GURGAON") == "Gurugram"
    assert normalize_city("Delhi") == "New Delhi"
    assert normalize_city("remote") == "Remote"


def test_min_years_real_data_formats():
    assert min_years("Fresher") == 0
    assert min_years("Freshers welcome") == 0
    assert min_years("Internship") == 0
    assert min_years("0 to 1 year") == 0
    assert min_years("0-1 years") == 0
    assert min_years("2+ yrs") == 2
    assert min_years("3-5 years") == 3
    assert min_years("  1-3 Years ") == 1


def test_min_years_without_a_number():
    assert min_years("") is None
    assert min_years("Not specified") is None


def test_is_fresher_boundary():
    assert is_fresher({"experience": "1-3 years"})
    assert not is_fresher({"experience": "2+ years"})
    assert not is_fresher({"experience": ""})


def test_dedupe_matches_city_aliases_and_spaces():
    a = {"company": "Acme Labs", "title": "Data Analyst", "city": "Bangalore"}
    b = {"company": " acme labs", "title": "data analyst ", "city": "Bengaluru"}
    c = {"company": "Acme Labs", "title": "Data Analyst", "city": "Pune"}
    assert dedupe([a, b, c]) == [a, c]


def test_feed_keeps_fresher_when_senior_duplicate_comes_first():
    senior = {"company": "Acme", "title": "Analyst", "city": "Pune", "experience": "3-5 years"}
    fresher = {"company": "Acme", "title": "Analyst", "city": "PUNE", "experience": "Fresher"}
    feed = fresher_feed([senior, fresher])
    assert len(feed) == 1 and feed[0]["experience"] == "Fresher"
    assert feed[0]["city"] == "Pune"


def test_real_data_feed_is_clean():
    feed = fresher_feed(load())
    assert feed
    assert all(is_fresher(j) for j in feed)
    keys = [(j["company"].lower(), j["title"].lower(), j["city"]) for j in feed]
    assert len(keys) == len(set(keys))
    assert {j["city"] for j in feed} <= {"Bengaluru", "New Delhi", "Gurugram", "Mumbai", "Pune", "Hyderabad", "Remote"}


# ---------- search() ----------

def job(title, city="Pune", experience="Fresher", posted_on="2026-11-10", company="Acme"):
    return {"company": company, "title": title, "city": city, "experience": experience, "posted_on": posted_on}


def test_search_city_goes_through_aliases_and_case():
    jobs = [job("A", city="bangalore"), job("B", city="Bengaluru", company="Other"), job("C", city="Pune")]
    for city in ["Bangalore", "BENGALURU", "  bangalore "]:
        assert [j["title"] for j in search(jobs, city=city)] == ["A", "B"]


def test_search_role_contains_ignores_case():
    jobs = [job("Data Analyst"), job("Business ANALYST"), job("Frontend Developer")]
    assert {j["title"] for j in search(jobs, role_contains="analyst")} == {"Data Analyst", "Business ANALYST"}


def test_search_none_or_empty_means_no_filter():
    jobs = [job("A"), job("B", city="Mumbai")]
    assert len(search(jobs)) == len(search(jobs, city="", role_contains="")) == 2
    assert len(search(jobs, city="  ", role_contains=None)) == 2


def test_search_fresher_only_flag():
    jobs = [job("Junior", experience="0-1 years"), job("Senior", experience="5+ years")]
    assert [j["title"] for j in search(jobs)] == ["Junior"]
    assert {j["title"] for j in search(jobs, fresher_only=False)} == {"Junior", "Senior"}


def test_search_fresher_only_false_still_dedupes_and_cleans_city():
    jobs = [job("Analyst", city="PUNE", experience="5+ years"), job("analyst ", city="pune", experience="3-5 years")]
    out = search(jobs, fresher_only=False)
    assert len(out) == 1 and out[0]["city"] == "Pune"


def test_search_sorts_newest_first_and_odd_dates_last():
    jobs = [job("Old", posted_on="2026-11-01"), job("Bad", posted_on="soon"), job("None", posted_on=None),
            job("New", posted_on="2026-11-30"), job("Mid", posted_on="2026-11-15")]
    titles = [j["title"] for j in search(jobs)]
    assert titles[:3] == ["New", "Mid", "Old"]
    assert set(titles[3:]) == {"Bad", "None"}


def test_search_does_not_change_input():
    jobs = [job("Analyst", city="bangalore"), job("Dev", city="PUNE", experience="5+ years")]
    before = copy.deepcopy(jobs)
    out = search(jobs, city="Bengaluru", fresher_only=False)
    assert jobs == before
    assert isinstance(out, list) and all(isinstance(j, dict) for j in out)


def test_search_no_match_returns_empty_list():
    assert search([job("Analyst")], city="Atlantis") == []
    assert search([], city="Pune", role_contains="x") == []


# ---------- HTTP API ----------

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "jobs": len(JOBS)}


def test_jobs_city_and_query():
    r = client.get("/jobs", params={"city": "Pune", "q": "analyst"})
    assert r.status_code == 200
    data = r.json()
    assert data == search(JOBS, city="Pune", role_contains="analyst")
    assert data and all(j["city"] == "Pune" and "analyst" in j["title"].lower() for j in data)


def test_jobs_default_is_fresher_feed_newest_first():
    data = client.get("/jobs").json()
    assert len(data) == len(fresher_feed(JOBS))
    assert all(is_fresher(j) for j in data)
    dates = [j["posted_on"] for j in data]
    assert dates == sorted(dates, reverse=True)


def test_jobs_fresher_only_false_returns_more():
    assert len(client.get("/jobs", params={"fresher_only": "false"}).json()) > len(client.get("/jobs").json())


def test_jobs_city_alias_and_no_match():
    assert {j["city"] for j in client.get("/jobs", params={"city": "bangalore"}).json()} == {"Bengaluru"}
    r = client.get("/jobs", params={"city": "Atlantis"})
    assert r.status_code == 200 and r.json() == []


def test_jobs_rejects_bad_fresher_only():
    assert client.get("/jobs", params={"fresher_only": "maybe"}).status_code == 422


def test_root_lists_endpoints():
    r = client.get("/")
    assert r.status_code == 200
    assert "/jobs" in r.json()["endpoints"]
