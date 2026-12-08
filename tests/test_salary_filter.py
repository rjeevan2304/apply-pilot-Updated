"""Jobs whose stated pay is below 7 lakh a year (or 50,000 a month) are hidden."""

import pytest

from applypilot.salary import low_pay_reason


def low(text=None, salary=None, region=None):
    return low_pay_reason({"full_description": text, "salary": salary, "region": region}) is not None


@pytest.mark.parametrize("text", [
    "CTC: 3-5 LPA",
    "Salary: 4.5 Lacs P.A.",
    "Package up to ₹6 LPA",
    "CTC ₹ 4,00,000 - 6,00,000 per annum",
    "Salary: INR 6,50,000 p.a.",
    "Stipend: Rs. 20k/month",
    "Stipend of ₹15,000 per month",
    "Salary: ₹ 25,000 - 40,000 per month",
    "Salary: 20,000-45,000 per month",
    "Monthly stipend: ₹30,000",
    "Salary 25k-35k pm",
    "Salary: ₹ 18,000",                    # rupee figure under a lakh: monthly
    "Compensation: 3 to 6 lakhs per annum",
    "Pay: ₹200 per hour",
])
def test_low_pay_is_hidden(text):
    assert low(text), text


@pytest.mark.parametrize("text", [
    "CTC: 8-12 LPA",
    "Salary: 6-9 LPA",                      # top of the range counts
    "Salary: ₹ 40,000 - 60,000 per month",
    "Salary: 20,000-50,000 per month",      # reaches 50,000
    "Stipend ₹50,000/month",
    "CTC ₹ 14,00,000 per annum",
    "Salary: ₹ 25k - 40,000 per month, plus annual CTC of 9 LPA",
    "Salary: Not disclosed",
    "3-5 years of experience in SQL",       # years, not pay
    "Salary as per industry standards. 2+ years experience",
    "Joining bonus of ₹50,000",             # not the salary
    "We have 500 employees and 20,000 customers",
    "Funding raised: ₹40 crore",
    "Shift 3 pm to 11 pm IST",
    "Salary: $4,000 per month",             # not rupees: not judged
    "Salary: AED 8,000 per month",
    "Great team, Python, SQL",
])
def test_good_or_unknown_pay_is_kept(text):
    assert not low(text), text


def test_salary_field_from_job_boards():
    assert low(salary="INR400,000-INR600,000/yearly")
    assert low(salary="INR20,000-INR30,000/monthly")
    assert not low(salary="INR800,000-INR1,200,000/yearly")
    assert not low(salary="INR60,000/monthly")
    assert not low(salary="USD3,000-USD4,000/monthly")
    assert low(salary="400000-600000/yearly")


def test_good_salary_field_wins_over_small_figure_in_text():
    assert not low("Stipend ₹20,000 per month during training", "INR900,000-INR1,200,000/yearly")


def test_reason_text():
    assert low_pay_reason({"full_description": "CTC: 3-5 LPA"}) == "pays up to ₹5 lakh a year"
    assert low_pay_reason({"full_description": "Stipend: Rs. 20k/month"}) == "pays up to ₹20,000 a month"


def test_scoring_skips_low_pay_without_llm():
    from applypilot.scoring.scorer import _skip_reason
    job = {"title": "Data Analyst", "url": "u", "full_description": "Stipend: Rs. 20k/month"}
    assert _skip_reason(job) == "low pay: pays up to ₹20,000 a month"
    assert _skip_reason({"title": "Data Analyst", "url": "u", "full_description": "CTC 12 LPA"}) is None


def test_shortlist_leaves_out_low_pay(tmp_path, monkeypatch):
    import sqlite3
    from applypilot import export
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE jobs (url TEXT, title TEXT, company TEXT, site TEXT, location TEXT, region TEXT, "
               "fit_score INTEGER, tailored_resume_path TEXT, tailored_at TEXT, full_description TEXT, "
               "application_url TEXT, discovered_at TEXT, salary TEXT, score_reasoning TEXT, "
               "cover_letter_path TEXT)")
    rows = [("a", "Acme", "CTC: 3-5 LPA", None), ("b", "Beta", "CTC: 10 LPA", None),
            ("c", "Gamma", "Python, SQL", None), ("d", "Delta", "Python", "INR20,000-INR30,000/monthly")]
    for u, c, desc, sal in rows:
        db.execute("INSERT INTO jobs (url,title,company,site,location,fit_score,tailored_resume_path,"
                   "full_description,salary) VALUES (?,?,?,?,?,8,'/x.txt',?,?)",
                   (u, "Analyst", c, "x", "Bengaluru, India", desc, sal))
    monkeypatch.setattr(export, "get_connection", lambda: db)
    monkeypatch.setattr(export, "_pdf_or_txt", lambda p: (None, None))
    res = export.export_shortlist(output_dir=tmp_path / "out", copy_files=False, write_status=False)
    assert sorted(r["company"] for r in res["records"]) == ["Beta", "Gamma"]
