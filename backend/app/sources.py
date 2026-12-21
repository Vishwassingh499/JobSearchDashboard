"""Which postings to keep (role, location, level) and the search that pulls from every source."""
import asyncio
import re

from . import jobapis, matching
from .feeds import ATS_FETCHERS, ATS_LABEL, FEED_FETCHERS, fetch_adzuna, fetch_jsearch, fetch_serpapi, make_client, ssl_context, strip_html  # noqa: F401  (some re-exported)
from .options import ADZUNA_WHERE, LEVELS, LOCATIONS, PLACE_TEXT, ROLE_SEARCH_TERM, ROLES, UNGATED_ROLES, title_has

INTERN, ENTRY, MID, SENIOR, LEAD = LEVELS

DEV_TITLE = re.compile(r"engineer|developer|sde|programmer|software|swe\b|\bmts\b|technical staff|\bsre\b|devops|reliability", re.I)
NON_DEV_TITLE = re.compile(
    r"sales|support|solutions|customer|recruit|marketing|hardware|mechanical|electrical|manager|security analyst|account|partner"
    r"|technical (operations|services|account)|network|forward deployed|field|analytics engineer|operations engineer|implementation",
    re.I,
)

# Rung numbers attach to a role word ("Engineer II", "SDE 3", "MTS 2", "Analyst I") so stray "I"/"V" words don't count.
_ROLE_WORD = r"(?:engineer|developer|sde|sdet|swe|analyst|tester|designer|scientist|manager|qa|consultant|mts)"
INTERN_TITLE = re.compile(r"\b(intern|interns|internship|trainee|apprentice)\b", re.I)
LEAD_TITLE = re.compile(r"\b(staff|principal|lead|architect|distinguished|head of|director|vp|vice president|engineering manager|pmts|lmts)\b", re.I)
SENIOR_TITLE = re.compile(rf"\b(senior|sr|smts|{_ROLE_WORD}[ ,-]*(?:iii|iv|v|3|4|5)|level[ -]?[3-5])\b", re.I)
MID_TITLE = re.compile(rf"\b({_ROLE_WORD}[ ,-]*(?:ii|2)|level[ -]?2)\b", re.I)
ENTRY_TITLE = re.compile(rf"\b(entry[- ]level|junior|jr|graduate|new grad|grad|associate|fresher|early career|{_ROLE_WORD}[ ,-]*(?:i|1)|level[ -]?1)\b", re.I)
_MTS = re.compile(r"\b(?:member of )?technical staff\b", re.I)


def job_level(title: str, description: str = "") -> set[str]:
    """Levels a posting could belong to. Explicit title markers win; otherwise years of experience decide."""
    title = _MTS.sub("MTS", title)  # "Member of Technical Staff" is a generic engineer title, not "Staff" level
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


def passes_filters(job: dict, role: str, location: str, levels: list[str], custom_title: str = "") -> bool:
    """`levels` empty means any level. Custom title keywords (comma-separated) replace the role choice when given."""
    title = job["title"].lower()
    custom = [k.strip().lower() for k in (custom_title or "").split(",") if k.strip()]
    if custom:
        if not title_has(title, custom):
            return False
    else:
        if role not in UNGATED_ROLES and (not DEV_TITLE.search(title) or NON_DEV_TITLE.search(title)):
            return False
        keywords = ROLES.get(role, [])
        if keywords and not title_has(title, keywords):
            return False
    loc_keywords = LOCATIONS.get(location, [])
    if loc_keywords and not any(k in (job.get("location") or "").lower() for k in loc_keywords):
        return False
    if levels and not (job_level(title, job.get("description", "")) & set(levels)):
        return False
    return True


async def discover(settings: dict, resume_text: str | None) -> tuple[list[dict], dict]:
    """Returns (matching jobs, stats): how many postings were fetched per source, and any source that failed."""
    role, location, source, custom = settings["role"], settings["location"], settings["source"], settings.get("custom_title", "")
    want = lambda name: source in ("All sources", name)  # noqa: E731
    sem = asyncio.Semaphore(12)
    adzuna = jobapis.adzuna()

    async def limited(coro):
        async with sem:
            return await coro

    async with make_client() as client:
        tasks = {}
        for ats, fetch in ATS_FETCHERS.items():
            if want(ATS_LABEL[ats]):
                for slug in settings["boards"].get(ats, []):
                    tasks[f"{ATS_LABEL[ats]}:{slug}"] = limited(fetch(client, slug))
        for name, fetch in FEED_FETCHERS.items():
            if want(name):
                tasks[name] = limited(fetch(client))
        if adzuna and want("Adzuna"):
            terms = [t.strip() for t in custom.split(",") if t.strip()][:3] or [ROLE_SEARCH_TERM.get(role, "software engineer")]
            for term in terms:
                tasks[f"Adzuna:{term}"] = limited(fetch_adzuna(client, adzuna, term + (" remote" if location == "Remote" else ""), ADZUNA_WHERE.get(location, "")))
        # Google Jobs and JSearch bill per request, so use at most two search terms each.
        paid_terms = [t.strip() for t in custom.split(",") if t.strip()][:2] or [ROLE_SEARCH_TERM.get(role, "software engineer")]
        serpapi_key, jsearch_key = jobapis.keyed("serpapi"), jobapis.keyed("jsearch")
        for term in paid_terms:
            query = term + (" remote" if location == "Remote" else "")
            if serpapi_key and want("Google Jobs"):
                tasks[f"Google Jobs:{term}"] = limited(fetch_serpapi(client, serpapi_key, query, PLACE_TEXT.get(location, "India")))
            if jsearch_key and want("JSearch"):
                place = PLACE_TEXT.get(location, "India")
                tasks[f"JSearch:{term}"] = limited(fetch_jsearch(client, jsearch_key, f"{query} in {place}" if location != "Remote" else query))
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)

    jobs, errors, seen, by_source = [], [], set(), {}
    if source == "Adzuna" and not adzuna:
        errors.append("Adzuna: not connected. Add your free Adzuna key under Companies.")
    for name, key, label in (("Google Jobs", serpapi_key, "SerpApi"), ("JSearch", jsearch_key, "JSearch")):
        if source == name and not key:
            errors.append(f"{name}: not connected. Add your {label} key under Companies.")
    for name, res in zip(tasks, results):
        if isinstance(res, Exception):
            errors.append(f"{name}: {type(res).__name__} {str(res)[:80]}")
            continue
        by_source[name.split(":")[0]] = by_source.get(name.split(":")[0], 0) + len(res)
        for job in res:
            if not job["title"] or not passes_filters(job, role, location, settings["levels"], custom):
                continue
            key = (job["company"].lower(), job["title"].lower(), (job["location"] or "").lower())
            if key in seen:  # the same posting can appear on two boards
                continue
            seen.add(key)
            m = matching.match(resume_text, f"{job['title']}\n{job['description']}") if resume_text else {"score": 0, "matched": [], "missing": []}
            job.update(match_score=m["score"], matched=m["matched"], missing=m["missing"])
            jobs.append(job)
    return jobs, {"fetched": sum(by_source.values()), "by_source": by_source, "errors": errors}
