"""Job discovery from public, ToS-friendly job APIs (Greenhouse, Lever, Remotive)."""
import asyncio
import html
import re
import ssl
from datetime import datetime, timezone

import httpx

from . import matching
from .options import LEVELS, LOCATIONS, ROLES, UNGATED_ROLES

INTERN, ENTRY, MID, SENIOR, LEAD = LEVELS

DEV_TITLE = re.compile(r"engineer|developer|sde|programmer|software|swe\b", re.I)
NON_DEV_TITLE = re.compile(
    r"sales|support|solutions|customer|recruit|marketing|hardware|mechanical|electrical|manager|security analyst|account|partner"
    r"|technical (operations|services|account)|network|forward deployed|field|analytics engineer|operations engineer|implementation",
    re.I,
)

# Rung numbers attach to a role word ("Engineer II", "SDE 3", "Analyst I") so stray "I"/"V" words don't count.
_ROLE_WORD = r"(?:engineer|developer|sde|sdet|swe|analyst|tester|designer|scientist|manager|qa|consultant)"
INTERN_TITLE = re.compile(r"\b(intern|interns|internship|trainee|apprentice)\b", re.I)
LEAD_TITLE = re.compile(r"\b(staff|principal|lead|architect|distinguished|head of|director|vp|vice president|engineering manager)\b", re.I)
SENIOR_TITLE = re.compile(rf"\b(senior|sr|{_ROLE_WORD}[ ,-]*(?:iii|iv|v|3|4|5)|level[ -]?[3-5])\b", re.I)
MID_TITLE = re.compile(rf"\b({_ROLE_WORD}[ ,-]*(?:ii|2)|level[ -]?2)\b", re.I)
ENTRY_TITLE = re.compile(rf"\b(entry[- ]level|junior|jr|graduate|new grad|grad|associate|fresher|early career|{_ROLE_WORD}[ ,-]*(?:i|1)|level[ -]?1)\b", re.I)
TIMEOUT = httpx.Timeout(20.0)


def job_level(title: str, description: str = "") -> set[str]:
    """Levels a posting could belong to. Explicit title markers win; otherwise years of experience decide."""
    for level, pattern in ((INTERN, INTERN_TITLE), (LEAD, LEAD_TITLE), (SENIOR, SENIOR_TITLE), (MID, MID_TITLE), (ENTRY, ENTRY_TITLE)):
        if pattern.search(title):
            return {level}
    years = matching.years_required(description)
    if years is None:
        return {ENTRY, MID}  # unlabeled title with no stated experience could be either
    if years <= 1:
        return {ENTRY}
    if years == 2:
        return {ENTRY, MID}
    return {MID} if years <= 5 else {SENIOR}


def ssl_context():
    # Use the OS trust store so corporate TLS-inspection proxies work.
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return True


def strip_html(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", text)).strip()


def _title_has(title: str, keywords: list[str]) -> bool:
    # Prefix word boundary so short keywords like "api" don't match inside "rapid".
    return any(re.search(r"(?<![a-z0-9])" + re.escape(k), title) for k in keywords)


def passes_filters(job: dict, role: str, location: str, levels: list[str]) -> bool:
    """`levels` empty means any level."""
    title = job["title"].lower()
    if role not in UNGATED_ROLES and (not DEV_TITLE.search(title) or NON_DEV_TITLE.search(title)):
        return False
    keywords = ROLES.get(role, [])
    if keywords and not _title_has(title, keywords):
        return False
    loc_keywords = LOCATIONS.get(location, [])
    if loc_keywords and not any(k in (job.get("location") or "").lower() for k in loc_keywords):
        return False
    if levels and not (job_level(title, job.get("description", "")) & set(levels)):
        return False
    return True


async def fetch_greenhouse(client: httpx.AsyncClient, board: str) -> list[dict]:
    r = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", params={"content": "true"})
    if r.status_code != 200:
        return []
    out = []
    for j in r.json().get("jobs", []):
        out.append({
            "source": "Greenhouse", "external_id": str(j["id"]),
            "company": j.get("company_name") or board.title(), "title": j["title"],
            "location": (j.get("location") or {}).get("name", ""), "url": j["absolute_url"],
            "description": strip_html(j.get("content", "")), "posted_at": j.get("updated_at", ""),
        })
    return out


async def fetch_lever(client: httpx.AsyncClient, company: str) -> list[dict]:
    r = await client.get(f"https://api.lever.co/v0/postings/{company}", params={"mode": "json"})
    if r.status_code != 200:
        return []
    out = []
    for j in r.json():
        cats = j.get("categories") or {}
        loc = cats.get("location") or ""
        if j.get("workplaceType") == "remote":
            loc = f"{loc} Remote".strip()
        created = j.get("createdAt")
        out.append({
            "source": "Lever", "external_id": j["id"], "company": company.title(), "title": j["text"],
            "location": loc, "url": j["hostedUrl"], "description": j.get("descriptionPlain", ""),
            "posted_at": datetime.fromtimestamp(created / 1000, timezone.utc).isoformat() if created else "",
        })
    return out


async def fetch_remotive(client: httpx.AsyncClient) -> list[dict]:
    r = await client.get("https://remotive.com/api/remote-jobs", params={"category": "software-dev", "limit": 300})
    if r.status_code != 200:
        return []
    return [{
        "source": "Remotive", "external_id": str(j["id"]), "company": j["company_name"], "title": j["title"],
        "location": f"Remote - {j.get('candidate_required_location', '')}", "url": j["url"],
        "description": strip_html(j.get("description", "")), "posted_at": j.get("publication_date", ""),
    } for j in r.json().get("jobs", [])]


async def discover(settings: dict, resume_text: str | None) -> tuple[list[dict], dict]:
    """Returns (matching jobs, stats) where stats has fetched count and per-source errors."""
    role, location, source = settings["role"], settings["location"], settings["source"]
    want = lambda name: source in ("All sources", name)  # noqa: E731
    async with httpx.AsyncClient(timeout=TIMEOUT, verify=ssl_context(), headers={"User-Agent": "JobSearchDashboard/1.0"}, follow_redirects=True) as client:
        tasks = {}
        if want("Greenhouse"):
            tasks.update({f"greenhouse:{b}": fetch_greenhouse(client, b) for b in settings["greenhouse_boards"]})
        if want("Lever"):
            tasks.update({f"lever:{c}": fetch_lever(client, c) for c in settings["lever_companies"]})
        if want("Remotive"):
            tasks["remotive"] = fetch_remotive(client)
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)

    jobs, errors, fetched = [], [], 0
    for name, res in zip(tasks, results):
        if isinstance(res, Exception):
            errors.append(f"{name}: {type(res).__name__} {str(res)[:80]}")
            continue
        fetched += len(res)
        for job in res:
            if passes_filters(job, role, location, settings["levels"]):
                m = matching.match(resume_text, f"{job['title']}\n{job['description']}") if resume_text else {"score": 0, "matched": [], "missing": []}
                job.update(match_score=m["score"], matched=m["matched"], missing=m["missing"])
                jobs.append(job)
    return jobs, {"fetched": fetched, "errors": errors}
