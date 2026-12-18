"""Salary for a job: the range posted in the listing when there is one, otherwise a rough, clearly labelled estimate."""
import re

from .options import DEFAULT_ROLE, LEVELS, role_for_title

INTERN, ENTRY, MID, SENIOR, LEAD = LEVELS

_CODES = {"$": "USD", "us$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP", "₹": "INR", "inr": "INR", "rs": "INR", "rs.": "INR",
          "c$": "CAD", "cad": "CAD", "a$": "AUD", "aud": "AUD"}

_NUM = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_CUR = r"(?:C\$|A\$|US\$|[$€£₹]|USD|EUR|GBP|INR|CAD|AUD|Rs\.?)"
_SUF = r"(?:k\b|\s?(?:lpa|lakhs?|lacs?)\b)"
_SEP = r"\s*(?:-|–|—|to|and)\s*"

_RANGE = re.compile(
    rf"(?<![\w$])(?P<c1>{_CUR})\s?(?P<a>{_NUM})\s?(?P<s1>{_SUF})?{_SEP}(?P<c2>{_CUR})?\s?(?P<b>{_NUM})\s?(?P<s2>{_SUF})?(?P<tail>\s?(?:MM|M|B|bn|million|billion)\b)?",
    re.I,
)
# "18-25 LPA" has no currency symbol; LPA/lakhs imply rupees.
_LPA = re.compile(rf"(?<![\w.])(?:₹|INR|Rs\.?)?\s?(?P<a>\d+(?:\.\d+)?){_SEP}(?:₹|INR|Rs\.?)?\s?(?P<b>\d+(?:\.\d+)?)\s*(?:LPA|lakhs?|lacs?)\b", re.I)

_PAY_WORDS = re.compile(r"salary|compensation|\bpay\b|\bbase\b|\bote\b|per year|annual|annum|\bctc\b|stipend|hourly|per hour|/\s?hour|/\s?hr|per month|/\s?month|range|wage|remuneration", re.I)
_HOUR = re.compile(r"(?:per|/|an|a)\s?(?:hour|hr)\b|hourly", re.I)
_MONTH = re.compile(r"(?:per|/|a)\s?(?:month|mo)\b|monthly", re.I)

# Plausible bounds, so volumes, revenues and headcounts that look like ranges are discarded.
_BOUNDS = {
    ("INR", "year"): (100_000, 100_000_000), ("INR", "month"): (5_000, 1_000_000), ("INR", "hour"): (100, 10_000),
    ("other", "year"): (15_000, 2_000_000), ("other", "month"): (500, 200_000), ("other", "hour"): (5, 500),
}


def _to_number(raw: str, suffix: str | None) -> float:
    n = float(raw.replace(",", ""))
    s = (suffix or "").strip().lower()
    if s == "k":
        n *= 1000
    elif s:
        n *= 100_000
    return n


def _period(text: str, end: int) -> str:
    after = text[end:end + 40]
    if _HOUR.search(after):
        return "hour"
    if _MONTH.search(after):
        return "month"
    return "year"


def _candidate(text: str, m: re.Match, require_context: bool) -> dict | None:
    if m.groupdict().get("tail"):
        return None
    window = text[max(0, m.start() - 200):m.end() + 120]
    if require_context and not _PAY_WORDS.search(window):
        return None
    if "c1" in m.groupdict():
        currency = _CODES.get(m.group("c1").lower())
        if not currency:
            return None
        s1, s2 = m.group("s1"), m.group("s2")
        a, b = _to_number(m.group("a"), s1), _to_number(m.group("b"), s2)
        if s2 and not s1 and a < 1000 and (s2 or "").strip().lower() == "k":
            a *= 1000  # "$130-160k"
    else:
        currency, a, b = "INR", _to_number(m.group("a"), "lpa"), _to_number(m.group("b"), "lpa")
    period = _period(text, m.end())
    lo, hi = _BOUNDS[("INR" if currency == "INR" else "other", period)]
    if not (lo <= a <= b <= hi) or b > a * 5:
        return None
    return {"min": round(a), "max": round(b), "currency": currency, "period": period, "source": "posted", "note": None, "_pos": m.start()}


_GENERIC_LOC = {"remote", "hybrid", "office", "in-office", "onsite", "on-site", "united", "states", "area", "based", "work"}


def parse_posted(text: str, location: str = "", require_context: bool = True) -> dict | None:
    """Pick the posted range that best matches the job's location when a posting lists several tiers."""
    cands = []
    for pattern in (_RANGE, _LPA):
        for m in pattern.finditer(text or ""):
            c = _candidate(text, m, require_context)
            if c:
                cands.append(c)
    if not cands:
        return None
    cands.sort(key=lambda c: c["_pos"])
    tokens = {t for t in re.split(r"[^a-z]+", (location or "").lower()) if len(t) > 3 and t not in _GENERIC_LOC}

    def score(c):
        context = text[max(0, c["_pos"] - 250):c["_pos"]].lower()
        return sum(1 for t in tokens if t in context)

    best = max(cands, key=lambda c: (score(c), -c["_pos"]))  # best location match; earliest wins ties
    best_score = score(best)
    best = {k: v for k, v in best.items() if k != "_pos"}
    if len({(c["min"], c["max"], c["currency"]) for c in cands}) > 1:
        best["note"] = "The posting lists several location-based ranges." + (" Showing the first one; check the posting for yours." if best_score == 0 else "")
    return best


# ---- estimates -------------------------------------------------------------------------------------------------
# Rough annual figures for well-funded product companies (the ones on the job boards this app reads), in INR and USD.
# These are ballparks, not market data; the UI labels them as estimates.
_BASE = {
    "IN": {ENTRY: (10, 25), MID: (22, 45), SENIOR: (40, 80), LEAD: (70, 140)},  # lakh INR per year
    "US": {ENTRY: (100, 150), MID: (140, 210), SENIOR: (180, 280), LEAD: (250, 450)},  # thousand USD per year
}
_INTERN = {"IN": (25_000, 70_000), "US": (6_000, 10_000)}  # per month

_REGION_FACTOR = {"US": 1.0, "UNKNOWN": 0.8, "GB": 0.6, "EU": 0.6, "CA": 0.75, "AU": 0.7, "GLOBAL": 0.6, "OTHER": 0.5}
_REGION_NAME = {"IN": "India", "US": "United States", "UNKNOWN": "an unstated location (assuming a US-style pay band)", "GB": "UK", "EU": "Europe", "CA": "Canada", "AU": "Australia", "GLOBAL": "remote/global roles", "OTHER": "this region"}

_ROLE_FACTOR = {
    DEFAULT_ROLE: 1.0, "Frontend Developer": 0.95, "Backend Developer": 1.0, "Full Stack Developer": 1.0, "Software Engineer / SDE": 1.0,
    "Mobile Developer (Android/iOS)": 1.0, "DevOps / Cloud Engineer": 1.05, "QA / Test Engineer (SDET)": 0.8, "Data Engineer": 1.05,
    "Machine Learning / AI Engineer": 1.2, "Data Analyst": 0.75, "Product Analyst": 0.85, "Business Analyst": 0.75,
    "Product Manager (incl. APM)": 1.15, "UI/UX / Product Designer": 0.85, "Solutions / Support Engineer": 0.85,
    "Site Reliability Engineer (SRE)": 1.05, "Member of Technical Staff (MTS)": 1.1, "Security Engineer": 1.05,
    "Embedded / Firmware Engineer": 0.95, "Technical Program / Project Manager": 1.1,
}

_REGION_WORDS = [
    ("IN", r"india|bangalore|bengaluru|hyderabad|pune|chennai|mumbai|delhi|gurgaon|gurugram|noida|kolkata|ahmedabad"),
    ("US", r"\b(?:us|usa|u\.s\.?)\b|united states|new york|san francisco|seattle|california|austin|boston|chicago|atlanta|denver|los angeles|bay area|texas|\b(?:ny|ca|wa|tx|ma)\b"),
    ("GB", r"united kingdom|\buk\b|london|england|scotland"),
    ("CA", r"canada|toronto|vancouver|ontario|montreal"),
    ("AU", r"australia|sydney|melbourne"),
    ("EU", r"germany|berlin|munich|france|paris|spain|madrid|barcelona|portugal|lisbon|netherlands|amsterdam|ireland|dublin|poland|warsaw|sweden|stockholm|europe|emea|italy|austria|denmark|norway|finland|switzerland|belgium|czech|romania"),
    ("GLOBAL", r"remote|anywhere|worldwide|latam|americas|apac"),
]


def region_of(location: str) -> str:
    loc = (location or "").lower()
    for region, pattern in _REGION_WORDS:
        if re.search(pattern, loc):
            return region
    if not re.search(r"[a-z]{3,}", re.sub(r"\b(hybrid|in-office|office|onsite|on-site)\b", "", loc)):
        return "UNKNOWN"  # e.g. just "Hybrid": no place to base a regional discount on
    return "OTHER"


def _round(value: float, step: int) -> int:
    return int(round(value / step) * step)


_LEVEL_LABEL = {INTERN: "intern", ENTRY: "entry-level", MID: "mid-level", SENIOR: "senior", LEAD: "lead/staff"}


def estimate(title: str, location: str, levels: set[str]) -> dict:
    level = next((lv for lv in LEVELS if lv in levels), ENTRY)  # unlabeled postings: assume the lowest plausible level
    role = role_for_title(title)
    region = region_of(location)
    base_region = "IN" if region == "IN" else "US"
    factor = _ROLE_FACTOR.get(role, 1.0) * (1.0 if region in ("IN", "US") else _REGION_FACTOR[region])
    if level == INTERN:
        lo, hi = (_INTERN[base_region][0] * factor, _INTERN[base_region][1] * factor)
        step, period = (5_000 if region == "IN" else 500), "month"
    elif region == "IN":
        lo, hi = (v * 100_000 * factor for v in _BASE["IN"][level])
        step, period = 50_000, "year"
    else:
        lo, hi = (v * 1000 * factor for v in _BASE["US"][level])
        step, period = 5_000, "year"
    where = _REGION_NAME[region]
    note = f"Rough estimate: {role.split(' (')[0]}, {_LEVEL_LABEL[level]}, {where}. Not taken from the posting."
    if region not in ("IN", "US"):
        note += " Shown as a USD-equivalent."
    if len(levels) > 1 and level != ENTRY:
        note += " Level isn't stated in the posting."
    note += " Actual pay varies a lot by company; check Levels.fyi, AmbitionBox or Glassdoor."
    return {"min": _round(lo, step), "max": _round(hi, step), "currency": "INR" if region == "IN" else "USD", "period": period, "source": "estimate", "note": note}


def for_job(job: dict, levels: set[str]) -> dict:
    """Posted salary if the listing contains one, else an estimate. `levels` comes from sources.job_level()."""
    posted = parse_posted(job.get("description", ""), job.get("location", ""))
    return posted or estimate(job["title"], job.get("location", ""), levels)
