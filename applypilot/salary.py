"""Find the pay a job states and decide whether it is too low.

Pay is read from the job's salary field (JobSpy writes e.g. "INR400,000-INR600,000/yearly")
and from its description ("CTC: 3-5 LPA", "Stipend Rs. 20k/month", "₹ 25,000 - 40,000 per month",
"INR 6,00,000 p.a.", "4.5 Lacs P.A."...). Only Indian rupee figures are judged; pay in other
currencies (USD, AED, ...) and jobs that state no pay are always kept.

A range counts by its top: "20,000-50,000 per month" pays up to 50,000. A job is low pay only
when every pay figure it states is below the limits, so a stray small number (a bonus, a fee)
cannot hide a job that also states a good salary.
"""

from __future__ import annotations

import re

# Hide jobs paying less than this (Indian rupees).
MIN_ANNUAL_INR = 700_000      # 7 lakh a year
MIN_MONTHLY_INR = 50_000      # 50,000 a month

# Hours/days/weeks -> months, for pay quoted per hour, day or week.
_TO_MONTHLY = {"hourly": 2080 / 12, "daily": 260 / 12, "weekly": 52 / 12, "monthly": 1}

_NUM = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_UNIT = r"k|lpa|lakhs?|lacs?|lakh\s*per\s*annum|l(?![a-z])"
_CUR = r"₹|rs\.?|inr"
_FIGURE = re.compile(
    rf"(?<![\w.,])(?P<cur1>{_CUR})?\s*(?P<n1>{_NUM})\s*(?P<u1>{_UNIT})?"
    rf"(?:\s*(?:-|–|—|to)\s*(?P<cur2>{_CUR})?\s*(?P<n2>{_NUM})\s*(?P<u2>{_UNIT})?)?"
    rf"(?![\w])",
    re.I,
)
_MONTHLY = re.compile(r"per\s*month|/\s*(?:month|mo|mon)\b|\bmonthly\b|(?<![a-z])p\.?\s*m\.?(?![a-z])|\ba\s+month\b|\bpm\b", re.I)
_YEARLY = re.compile(
    r"per\s*annum|(?<![a-z])p\.?\s*a\.?(?![a-z])|/\s*(?:year|yr|annum)\b|per\s*year|\bannual(?:ly)?\b|\byearly\b|\bctc\b|\blpa\b",
    re.I,
)
_HOURLY = re.compile(r"per\s*hour|/\s*h(?:ou)?r\b|\bhourly\b", re.I)
_DAILY = re.compile(r"per\s*day|/\s*day\b|\bdaily\b", re.I)
_PAY_WORDS = re.compile(
    r"salary|ctc|stipend|compensation|package|remuneration|\bpay\b|\bpays\b|\bpaid\b|\bwage", re.I)
# Lines about money that is not the pay itself.
_NOT_PAY = re.compile(
    r"bonus|incentive|reimburs|allowance|referral|\bfees?\b|deposit|insurance|\bcover\b|"
    r"turnover|revenue|funding|raised|valuation|crore|\bcr\b|customers|users|employees|"
    r"\bloan|budget|\bbond\b|penalty", re.I)
_OTHER_CURRENCY = re.compile(r"\$|€|£|\b(?:usd|aed|eur|gbp|sgd|cad|aud|dirhams?)\b", re.I)


def _amount(num: str, unit: str | None) -> float:
    value = float(num.replace(",", ""))
    unit = (unit or "").lower()
    if unit == "k":
        return value * 1_000
    if unit:                         # lpa / lakh / lac / L
        return value * 100_000
    return value


def _figures_in_line(line: str, *, structured_interval: str | None = None) -> list[tuple[float, str]]:
    """(top amount, interval) for each rupee pay figure in one line of text."""
    out: list[tuple[float, str]] = []
    if _NOT_PAY.search(line) or _OTHER_CURRENCY.search(line):
        return out
    has_pay_word = bool(_PAY_WORDS.search(line))
    for m in _FIGURE.finditer(line):
        cur = m.group("cur1") or m.group("cur2")
        n1, u1, n2, u2 = m.group("n1"), m.group("u1"), m.group("n2"), m.group("u2")
        if n2:
            # "3-5 LPA" / "25k-40k": the top takes its own unit, or the lower figure's
            # when it has none and is a small number ("25k - 40,000" keeps 40,000).
            unit = u2 or (u1 if float(n2.replace(",", "")) < 1000 else None)
        else:
            unit = u1
        top = _amount(n2 or n1, unit)
        lakh_unit = bool(unit) and unit.lower() != "k"

        after = line[m.end():m.end() + 40]
        before = line[max(0, m.start() - 25):m.start()]
        near = before + " " + after
        if _MONTHLY.search(after) or (not _YEARLY.search(after) and _MONTHLY.search(before)):
            interval = "monthly"
        elif lakh_unit or _YEARLY.search(near):
            interval = "yearly"
        elif _HOURLY.search(after):
            interval = "hourly"
        elif _DAILY.search(after):
            interval = "daily"
        else:
            interval = structured_interval

        # Only count it as pay when it clearly is: a rupee sign / lakh unit, or a pay word
        # in the line plus a stated period. Rules out "5-8 years", "Team of 20", etc.
        if not (cur or lakh_unit or (has_pay_word and interval) or structured_interval):
            continue
        if re.match(r"\s*(?:\+\s*)?(?:years?|yrs?|months?|days?|hours?|%|percent)\b", after, re.I) \
                and not cur and not lakh_unit:
            continue
        if interval is None:
            # A rupee figure with no period: Indian postings quote monthly pay and
            # stipends under a lakh, yearly CTC above it.
            interval = "monthly" if top < 100_000 else "yearly"
        if top <= 0:
            continue
        out.append((top, interval))
    return out


def pay_figures(job: dict) -> list[tuple[float, str]]:
    """Every rupee pay figure the job states, as (top amount, interval)."""
    figures: list[tuple[float, str]] = []

    salary = (job.get("salary") or "").strip()
    if salary:
        m = re.search(r"/\s*(yearly|monthly|weekly|daily|hourly)\s*$", salary, re.I)
        interval = m.group(1).lower() if m else None
        letters = {c.upper() for c in re.findall(r"[A-Za-z]{3}(?=\s*\d)", salary)}
        if not letters or letters <= {"INR"}:
            text = re.sub(r"INR", "₹", salary[:m.start()] if m else salary, flags=re.I)
            figures += _figures_in_line(text, structured_interval=interval)

    for line in (job.get("full_description") or job.get("description") or "").splitlines():
        if re.search(r"\d", line):
            figures += _figures_in_line(line)
    return figures


def _ratio(amount: float, interval: str) -> float:
    """How the figure compares with the limit (below 1 means low pay)."""
    if interval == "yearly":
        return amount / MIN_ANNUAL_INR
    return amount * _TO_MONTHLY.get(interval, 1) / MIN_MONTHLY_INR


def low_pay_reason(job: dict) -> str | None:
    """A short reason if every pay figure the job states is below the limits, else None."""
    figures = pay_figures(job)
    if not figures:
        return None
    best = max(figures, key=lambda f: _ratio(*f))
    if _ratio(*best) >= 1:
        return None
    amount, interval = best
    if interval == "yearly":
        shown = f"₹{amount / 100_000:g} lakh a year"
    else:
        shown = f"₹{amount:,.0f} {'a month' if interval == 'monthly' else interval}"
    return f"pays up to {shown}"
