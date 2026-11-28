"""Naukri descriptions come from its JSON API; blocked-page failures are retried."""

from datetime import datetime, timedelta, timezone

import pytest

from applypilot.enrichment import detail


def test_naukri_job_id():
    url = ("https://www.naukri.com/job-listings-product-analyst-zeomega-infotech-"
           "bengaluru-2-to-7-years-210426034574")
    assert detail.naukri_job_id(url) == "210426034574"
    assert detail.naukri_job_id(url + "?src=jobsearchDesk") == "210426034574"
    assert detail.naukri_job_id("https://www.naukri.com/") is None


class _Resp:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload


@pytest.mark.parametrize("status,error", [
    (406, "rate_limited"), (429, "rate_limited"), (404, "HTTP 404"), (503, "timeout"),
])
def test_naukri_errors(monkeypatch, status, error):
    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Resp(status))
    r = detail.fetch_naukri_detail("https://www.naukri.com/job-listings-x-123456789")
    assert r["status"] == "error" and r["error"] == error


def test_naukri_ok(monkeypatch):
    import requests
    body = "<p>Analyse product data.</p><ul><li>SQL</li><li>Python</li></ul>" * 3
    monkeypatch.setattr(requests, "get", lambda *a, **k: _Resp(200, {"jobDetails": {
        "description": body, "applyRedirectUrl": "https://company.example/apply"}}))
    r = detail.fetch_naukri_detail("https://www.naukri.com/job-listings-x-123456789")
    assert r["status"] == "ok"
    assert "Analyse product data." in r["full_description"] and "- SQL" in r["full_description"]
    assert r["application_url"] == "https://company.example/apply"


def test_requeue_retryable(tmp_path, monkeypatch):
    import sqlite3
    conn = sqlite3.connect(tmp_path / "t.db")
    conn.execute("CREATE TABLE jobs (url TEXT PRIMARY KEY, site TEXT, full_description TEXT, "
                 "detail_scraped_at TEXT, detail_error TEXT)")
    old = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
    new = datetime.now(timezone.utc).isoformat()
    rows = [
        ("n1", "naukri", None, old, "no data extracted"),     # retried: browser was blocked
        ("n2", "naukri", None, new, "no data extracted"),     # too recent
        ("i1", "indeed", None, old, "rate_limited"),          # retried
        ("i2", "indeed", None, old, "no data extracted"),     # not transient
        ("t1", "Talent.com", None, old, "HTTP 404"),          # permanent
        ("l1", "linkedin", None, old, "rate_limited"),        # LinkedIn has its own stages
        ("o1", "indeed", "desc", old, "timeout"),             # already has a description
    ]
    conn.executemany("INSERT INTO jobs VALUES (?,?,?,?,?)", rows)
    assert detail.requeue_retryable(conn) == 2
    pending = {u for (u,) in conn.execute("SELECT url FROM jobs WHERE detail_scraped_at IS NULL")}
    assert pending == {"n1", "i1"}
    assert conn.execute("SELECT detail_error FROM jobs WHERE url='n1'").fetchone()[0] is None
