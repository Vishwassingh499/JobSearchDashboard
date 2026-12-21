"""Fetchers for every job source, normalised to: source, external_id, company, title, location, url, description, posted_at.

Only public APIs and feeds that allow this use are read. Any pay stated in a listing is written into the description as
"Posted salary: ..." so salary.parse_posted() can read it the same way for every source.
"""
import html
import re
import ssl
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

import httpx

TIMEOUT = httpx.Timeout(45.0)


def ssl_context():
    # Use the OS trust store so corporate TLS-inspection proxies work.
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return True


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT, verify=ssl_context(), headers={"User-Agent": "JobSearchDashboard/1.0"}, follow_redirects=True)


def strip_html(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text).replace("\xa0", " ")  # some boards double-encode entities like &nbsp;
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()


DISPLAY = {
    "razorpaysoftwareprivatelimited": "Razorpay", "highradius": "HighRadius", "sumologic": "Sumo Logic", "newrelic": "New Relic", "gitlab": "GitLab",
    "mongodb": "MongoDB", "openai": "OpenAI", "cred": "CRED", "appsflyer": "AppsFlyer", "grafanalabs": "Grafana Labs", "sarvam": "Sarvam AI",
    "crypto": "Crypto.com", "pagerduty": "PagerDuty", "paytm": "Paytm", "datadog": "Datadog", "zscaler": "Zscaler", "mindtickle": "Mindtickle",
}


def company_name(slug: str) -> str:
    return DISPLAY.get(slug) or slug.replace("-", " ").replace("_", " ").title()


def salary_line(low, high, currency: str = "USD", period: str = "year") -> str:
    try:
        low, high = int(float(low)), int(float(high))
    except (TypeError, ValueError):
        return ""
    if low <= 0 or high < low or period not in ("year", "month", "hour"):
        return ""
    return f"Posted salary: {currency} {low:,} - {high:,} per {period}.\n"


def _period(text) -> str:
    t = str(text or "").lower()
    return "year" if ("year" in t or "annual" in t) else "month" if "month" in t else "hour" if "hour" in t else ""


def _iso(epoch) -> str:
    try:
        return datetime.fromtimestamp(float(epoch), timezone.utc).isoformat()
    except (TypeError, ValueError, OSError):
        return ""


# ---- company job boards (applicant tracking systems) -----------------------------------------------------------
async def fetch_greenhouse(client: httpx.AsyncClient, board: str) -> list[dict]:
    r = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", params={"content": "true"})
    if r.status_code != 200:
        return []
    out = []
    for j in r.json().get("jobs", []):
        pay = ""
        for rng in j.get("pay_input_ranges") or []:
            pay = salary_line((rng.get("min_cents") or 0) / 100, (rng.get("max_cents") or 0) / 100, rng.get("currency_type") or "USD")
            if pay:
                break
        out.append({
            "source": "Greenhouse", "external_id": str(j["id"]), "company": j.get("company_name") or company_name(board), "title": j["title"],
            "location": (j.get("location") or {}).get("name", ""), "url": j["absolute_url"],
            "description": pay + strip_html(j.get("content", "")), "posted_at": j.get("updated_at", ""),
            "ats": "greenhouse", "apply_url": f"https://job-boards.greenhouse.io/embed/job_app?for={board}&token={j['id']}",
        })
    return out


async def fetch_lever(client: httpx.AsyncClient, company: str) -> list[dict]:
    r = await client.get(f"https://api.lever.co/v0/postings/{company}", params={"mode": "json"})
    if r.status_code != 200:
        return []
    out = []
    for j in r.json():
        loc = (j.get("categories") or {}).get("location") or ""
        if j.get("workplaceType") == "remote":
            loc = f"{loc} Remote".strip()
        rng = j.get("salaryRange") or {}
        pay = salary_line(rng.get("min"), rng.get("max"), rng.get("currency") or "USD", _period(rng.get("interval")))
        out.append({
            "source": "Lever", "external_id": j["id"], "company": company_name(company), "title": j["text"], "location": loc, "url": j["hostedUrl"],
            "description": pay + (j.get("descriptionPlain") or ""), "posted_at": _iso(j["createdAt"] / 1000) if j.get("createdAt") else "",
            "ats": "lever", "apply_url": j.get("applyUrl") or j["hostedUrl"].rstrip("/") + "/apply",
        })
    return out


async def fetch_ashby(client: httpx.AsyncClient, board: str) -> list[dict]:
    r = await client.get(f"https://api.ashbyhq.com/posting-api/job-board/{board}", params={"includeCompensation": "true"})
    if r.status_code != 200:
        return []
    out = []
    for j in r.json().get("jobs", []):
        if j.get("isListed") is False:
            continue
        extra = [(s.get("location") if isinstance(s, dict) else str(s)) for s in j.get("secondaryLocations") or []]
        location = "; ".join(dict.fromkeys(x for x in [j.get("location") or "", *extra] if x))
        if str(j.get("workplaceType", "")).lower() == "remote" and "remote" not in location.lower():
            location = f"{location} (Remote)".strip()
        pay = ""
        for comp in (j.get("compensation") or {}).get("summaryComponents") or []:
            if comp.get("compensationType") == "Salary":
                pay = salary_line(comp.get("minValue"), comp.get("maxValue"), comp.get("currencyCode") or "USD", _period(comp.get("interval")))
                if pay:
                    break
        out.append({
            "source": "Ashby", "external_id": j["id"], "company": company_name(board), "title": j["title"], "location": location,
            "url": j.get("jobUrl") or j.get("applyUrl") or "", "description": pay + (j.get("descriptionPlain") or strip_html(j.get("descriptionHtml", ""))),
            "posted_at": j.get("publishedAt", ""),
            "ats": "ashby", "apply_url": j.get("applyUrl") or (j.get("jobUrl") or "").rstrip("/") + "/application",
        })
    return out


ATS_FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}
ATS_LABEL = {"greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby"}


# ---- remote job boards -------------------------------------------------------------------------------------------
async def fetch_remotive(client: httpx.AsyncClient) -> list[dict]:
    r = await client.get("https://remotive.com/api/remote-jobs", params={"category": "software-dev", "limit": 300})
    if r.status_code != 200:
        return []
    return [{
        "source": "Remotive", "external_id": str(j["id"]), "company": j["company_name"], "title": j["title"],
        "location": f"Remote - {j.get('candidate_required_location', '')}", "url": j["url"],
        "description": (f"Posted salary: {j['salary']}.\n" if j.get("salary") else "") + strip_html(j.get("description", "")),
        "posted_at": j.get("publication_date", ""),
    } for j in r.json().get("jobs", [])]


async def fetch_remoteok(client: httpx.AsyncClient) -> list[dict]:
    r = await client.get("https://remoteok.com/api")
    if r.status_code != 200:
        return []
    out = []
    for j in r.json():
        if not isinstance(j, dict) or not j.get("position") or not j.get("id"):
            continue  # the first element is the legal notice
        out.append({
            "source": "RemoteOK", "external_id": str(j["id"]), "company": j.get("company") or "", "title": j["position"],
            "location": "Remote" + (f" - {j['location']}" if j.get("location") else ""), "url": j.get("url") or j.get("apply_url") or "",
            "description": salary_line(j.get("salary_min"), j.get("salary_max")) + strip_html(j.get("description", "")), "posted_at": j.get("date", ""),
        })
    return out


async def fetch_himalayas(client: httpx.AsyncClient, pages: int = 8) -> list[dict]:
    out, cursor = [], None
    for _ in range(pages):
        params = {"limit": 20, **({"cursor": cursor} if cursor else {})}
        r = await client.get("https://himalayas.app/jobs/api", params=params)
        if r.status_code != 200:
            break
        data = r.json()
        for j in data.get("jobs", []):
            places = ", ".join(j.get("locationRestrictions") or []) or "Worldwide"
            out.append({
                "source": "Himalayas", "external_id": str(j.get("guid") or j.get("applicationLink")), "company": j.get("companyName", ""), "title": j.get("title", ""),
                "location": f"Remote - {places}", "url": j.get("applicationLink", ""),
                "description": salary_line(j.get("minSalary"), j.get("maxSalary"), j.get("currency") or "USD", _period(j.get("salaryPeriod"))) + strip_html(j.get("description") or j.get("excerpt") or ""),
                "posted_at": _iso(j.get("pubDate")),
            })
        cursor = data.get("nextCursor")
        if not cursor:
            break
    return out


async def fetch_jobicy(client: httpx.AsyncClient) -> list[dict]:
    seen, out = set(), []
    for tag in ("engineer", "developer"):
        r = await client.get("https://jobicy.com/api/jobs", params={"count": 50, "tag": tag})
        if r.status_code != 200:
            continue
        for j in r.json().get("jobs", []):
            if j["id"] in seen:
                continue
            seen.add(j["id"])
            out.append({
                "source": "Jobicy", "external_id": str(j["id"]), "company": j.get("companyName", ""), "title": j.get("jobTitle", ""),
                "location": f"Remote - {j.get('jobGeo', '') or 'Anywhere'}", "url": j.get("url", ""),
                "description": salary_line(j.get("salaryMin"), j.get("salaryMax"), j.get("salaryCurrency") or "USD", _period(j.get("salaryPeriod"))) + strip_html(j.get("jobDescription") or j.get("jobExcerpt") or ""),
                "posted_at": j.get("pubDate", ""),
            })
    return out


async def fetch_arbeitnow(client: httpx.AsyncClient) -> list[dict]:
    r = await client.get("https://www.arbeitnow.com/api/job-board-api")
    if r.status_code != 200:
        return []
    return [{
        "source": "Arbeitnow", "external_id": j["slug"], "company": j.get("company_name", ""), "title": j.get("title", ""),
        "location": ("Remote - " if j.get("remote") else "") + (j.get("location") or "Europe"), "url": j.get("url", ""),
        "description": strip_html(j.get("description", "")), "posted_at": _iso(j.get("created_at")),
    } for j in r.json().get("data", [])]


WWR_FEEDS = ["remote-programming-jobs", "remote-back-end-programming-jobs", "remote-front-end-programming-jobs", "remote-full-stack-programming-jobs", "remote-devops-sysadmin-jobs"]


async def fetch_wwr(client: httpx.AsyncClient) -> list[dict]:
    out, seen = [], set()
    for feed in WWR_FEEDS:
        r = await client.get(f"https://weworkremotely.com/categories/{feed}.rss")
        if r.status_code != 200:
            continue
        try:
            items = ET.fromstring(r.text).findall(".//item")
        except ET.ParseError:
            continue
        for it in items:
            text = lambda tag: (it.findtext(tag) or "").strip()  # noqa: E731
            guid = text("guid") or text("link")
            if not guid or guid in seen:
                continue
            seen.add(guid)
            company, _, title = text("title").partition(": ")
            out.append({
                "source": "We Work Remotely", "external_id": guid, "company": company if title else "", "title": title or company,
                "location": f"Remote - {text('region') or 'Anywhere'}", "url": text("link"), "description": strip_html(text("description")),
                "posted_at": text("pubDate"),
            })
    return out


FEED_FETCHERS = {
    "Remotive": fetch_remotive, "RemoteOK": fetch_remoteok, "Himalayas": fetch_himalayas,
    "Jobicy": fetch_jobicy, "We Work Remotely": fetch_wwr, "Arbeitnow": fetch_arbeitnow,
}

# ---- Adzuna: an aggregator of listings from many job sites (free API key) -------------------------------------
ADZUNA_COUNTRIES = {"in": ("India", "INR"), "gb": ("United Kingdom", "GBP"), "us": ("United States", "USD"), "ca": ("Canada", "CAD"), "au": ("Australia", "AUD")}


class AdzunaError(Exception):
    pass


def _adzuna_params(creds: dict, **extra) -> dict:
    return {"app_id": creds["app_id"], "app_key": creds["app_key"], "content-type": "application/json", **extra}


async def probe_adzuna(client: httpx.AsyncClient, creds: dict) -> int:
    """Checks the keys with a one-result search. Returns the number of matching listings."""
    try:
        r = await client.get(f"https://api.adzuna.com/v1/api/jobs/{creds.get('country', 'in')}/search/1", params=_adzuna_params(creds, results_per_page=1, what="engineer"))
    except httpx.HTTPError as e:
        raise AdzunaError(f"Could not reach Adzuna ({type(e).__name__}).")
    if r.status_code in (401, 403):
        raise AdzunaError("Adzuna rejected these keys. Check the App ID and App Key from your Adzuna account.")
    if r.status_code != 200:
        raise AdzunaError(f"Adzuna returned an error ({r.status_code}).")
    return int(r.json().get("count") or 0)


async def fetch_adzuna(client: httpx.AsyncClient, creds: dict, what: str, where: str = "", pages: int = 3) -> list[dict]:
    country = creds.get("country", "in")
    currency = ADZUNA_COUNTRIES.get(country, ("", "USD"))[1]
    clean = lambda s: (s or "").replace("**", "").strip()  # noqa: E731  (Adzuna wraps matched words in **)
    out = []
    for page in range(1, pages + 1):
        params = _adzuna_params(creds, results_per_page=50, what=what, **({"where": where} if where else {}))
        r = await client.get(f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}", params=params)
        if r.status_code in (401, 403):
            raise AdzunaError("Adzuna rejected the saved keys")
        if r.status_code != 200:
            break
        results = r.json().get("results") or []
        for j in results:
            predicted = str(j.get("salary_is_predicted", "0")) not in ("0", "False", "false", "")
            pay = "" if predicted else salary_line(j.get("salary_min"), j.get("salary_max"), currency)  # predicted figures are Adzuna's guess, not a posted salary
            out.append({
                "source": "Adzuna", "external_id": str(j.get("id")), "company": clean((j.get("company") or {}).get("display_name")) or "Unknown company",
                "title": clean(j.get("title")), "location": clean((j.get("location") or {}).get("display_name")), "url": j.get("redirect_url", ""),
                "description": pay + clean(j.get("description")), "posted_at": j.get("created", ""),
            })
        if len(results) < 50:
            break
    return out


# ---- Google Jobs (via SerpApi) and JSearch: licensed APIs that return listings from LinkedIn, Indeed, Glassdoor and others ---------
class JobApiError(Exception):
    pass


def _api_status(name: str, r: httpx.Response) -> None:
    if r.status_code in (401, 403):
        raise JobApiError(f"{name} rejected the API key. Check it in your {name} account.")
    if r.status_code == 429:
        raise JobApiError(f"{name}: monthly or rate limit reached on your plan.")
    if r.status_code >= 400:
        raise JobApiError(f"{name} returned an error ({r.status_code}).")


async def probe_serpapi(client: httpx.AsyncClient, api_key: str) -> int | None:
    """Checks the key with SerpApi's account endpoint, which doesn't use up a search. Returns searches left, if reported."""
    try:
        r = await client.get("https://serpapi.com/account.json", params={"api_key": api_key})
    except httpx.HTTPError as e:
        raise JobApiError(f"Could not reach SerpApi ({type(e).__name__}).")
    _api_status("SerpApi", r)
    left = r.json().get("total_searches_left")
    return int(left) if isinstance(left, (int, float)) else None


async def probe_jsearch(client: httpx.AsyncClient, api_key: str) -> None:
    try:
        r = await client.get("https://api.openwebninja.com/jsearch/search", params={"query": "software engineer", "num_pages": 1}, headers={"x-api-key": api_key})
    except httpx.HTTPError as e:
        raise JobApiError(f"Could not reach JSearch ({type(e).__name__}).")
    _api_status("JSearch", r)


async def fetch_serpapi(client: httpx.AsyncClient, api_key: str, query: str, place: str = "", pages: int = 2) -> list[dict]:
    """Google Jobs results. Each page is one SerpApi search (10 jobs) against the user's plan."""
    params = {"engine": "google_jobs", "q": query, "api_key": api_key, "hl": "en", **({"location": place} if place else {})}
    out = []
    for _ in range(pages):
        r = await client.get("https://serpapi.com/search.json", params=params)
        _api_status("SerpApi", r)
        data = r.json()
        if data.get("error"):
            if "hasn't returned any results" in data["error"]:
                break
            raise JobApiError(f"SerpApi: {str(data['error'])[:120]}")
        for j in data.get("jobs_results") or []:
            ext = j.get("detected_extensions") or {}
            options = j.get("apply_options") or []
            link = (options[0].get("link") if options else "") or j.get("share_link", "")
            pay = f"Salary listed: {ext['salary']}.\n" if ext.get("salary") else ""
            out.append({
                "source": "Google Jobs", "via": (j.get("via") or "").removeprefix("via ").strip(), "external_id": str(j.get("job_id") or link)[:200],
                "company": (j.get("company_name") or "").strip() or "Unknown company", "title": (j.get("title") or "").strip(), "location": (j.get("location") or "").strip(),
                "url": link, "description": pay + (j.get("description") or ""), "posted_at": "",
            })
        token = (data.get("serpapi_pagination") or {}).get("next_page_token")
        if not token:
            break
        params = {**params, "next_page_token": token}
    return out


async def fetch_jsearch(client: httpx.AsyncClient, api_key: str, query: str, country: str = "in", pages: int = 2) -> list[dict]:
    r = await client.get("https://api.openwebninja.com/jsearch/search", params={"query": query, "page": 1, "num_pages": pages, "country": country, "date_posted": "month"},
                         headers={"x-api-key": api_key})
    _api_status("JSearch", r)
    out = []
    for j in r.json().get("data") or []:
        place = ", ".join(p for p in (j.get("job_city"), j.get("job_state"), j.get("job_country")) if p)
        pay = salary_line(j.get("job_min_salary"), j.get("job_max_salary"), j.get("job_salary_currency") or "USD", _period(j.get("job_salary_period")) or "year")
        out.append({
            "source": "JSearch", "via": (j.get("job_publisher") or "").strip(), "external_id": str(j.get("job_id") or j.get("job_apply_link"))[:200],
            "company": (j.get("employer_name") or "").strip() or "Unknown company", "title": (j.get("job_title") or "").strip(),
            "location": place + (" (Remote)" if j.get("job_is_remote") and "remote" not in place.lower() else ""),
            "url": j.get("job_apply_link", ""), "description": pay + (j.get("job_description") or ""), "posted_at": j.get("job_posted_at_datetime_utc") or "",
        })
    return out


# ---- adding a company by link or name ---------------------------------------------------------------------------
_SLUG = r"([A-Za-z0-9][\w.-]{0,60})"
_LINKS = [
    ("greenhouse", rf"boards-api\.greenhouse\.io/v1/boards/{_SLUG}"),
    ("greenhouse", rf"greenhouse\.io/embed/job_board\?for={_SLUG}"),
    ("greenhouse", rf"(?:boards|job-boards)\.greenhouse\.io/{_SLUG}"),
    ("lever", rf"api\.lever\.co/v0/postings/{_SLUG}"),
    ("lever", rf"jobs\.lever\.co/{_SLUG}"),
    ("ashby", rf"api\.ashbyhq\.com/posting-api/job-board/{_SLUG}"),
    ("ashby", rf"jobs\.ashbyhq\.com/{_SLUG}"),
]


def detect_apply_target(url: str) -> tuple[str | None, str | None]:
    """(board, form URL) for a job link on a supported application system, so manually added jobs can be auto-applied too."""
    m = re.search(r"jobs\.lever\.co/([\w.-]+)/([0-9a-f-]{20,})", url or "", re.I)
    if m:
        return "lever", f"https://jobs.lever.co/{m.group(1)}/{m.group(2)}/apply"
    m = re.search(r"jobs\.ashbyhq\.com/([\w.%-]+)/([0-9a-f-]{20,})", url or "", re.I)
    if m:
        return "ashby", f"https://jobs.ashbyhq.com/{m.group(1)}/{m.group(2)}/application"
    m = re.search(r"greenhouse\.io/([\w.-]+)/jobs/(\d+)", url or "", re.I) or re.search(r"greenhouse\.io/embed/job_app\?for=([\w.-]+)&token=(\d+)", url or "", re.I)
    if m and m.group(1).lower() != "embed":
        return "greenhouse", f"https://job-boards.greenhouse.io/embed/job_app?for={m.group(1)}&token={m.group(2)}"
    return None, None


def parse_company_input(text: str) -> list[tuple[str, str]]:
    """A careers link on a supported board gives one (board, slug); a plain company name is tried on every board."""
    text = (text or "").strip()
    for ats, pattern in _LINKS:
        m = re.search(pattern, text, re.I)
        if m and m.group(1).lower() != "embed":
            return [(ats, m.group(1))]
    slug = re.sub(r"[^a-z0-9-]", "", text.lower().replace(" ", ""))
    return [(ats, slug) for ats in ATS_FETCHERS] if slug and "/" not in text and "." not in text else []


async def probe_board(client: httpx.AsyncClient, ats: str, slug: str) -> int:
    """Number of open postings on that board (0 if it doesn't exist)."""
    url = {
        "greenhouse": f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
        "lever": f"https://api.lever.co/v0/postings/{slug}?mode=json",
        "ashby": f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
    }[ats]
    try:
        r = await client.get(url)
        if r.status_code != 200:
            return 0
        data = r.json()
    except (httpx.HTTPError, ValueError):
        return 0
    return len(data) if isinstance(data, list) else len(data.get("jobs", []))
