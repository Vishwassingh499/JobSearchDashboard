"""Read one job page the user pasted (company careers pages and most job boards publish schema.org JobPosting data) to pre-fill the "add job" form.

This is a single request the user asked for, not searching. Large job sites that forbid automated access are refused up front,
so the user is told to copy the description by hand instead.
"""
import ipaddress
import json
import re
import socket
from urllib.parse import urlparse

from .feeds import make_client, salary_line, strip_html

# These sites' terms prohibit automated access, so they are never fetched.
NO_AUTOMATION = ("linkedin.com", "indeed.", "glassdoor.", "naukri.com", "foundit.in", "monster.", "ziprecruiter.", "wellfound.com", "instahyre.com", "google.")


class LinkError(Exception):
    pass


def _check_url(url: str) -> str:
    p = urlparse(url.strip())
    if p.scheme not in ("http", "https") or not p.hostname:
        raise LinkError("Paste a full link starting with https://")
    host = p.hostname.lower()
    if any(b in host for b in NO_AUTOMATION):
        raise LinkError(f"{host} doesn't allow automated reading of its pages. Open the job, copy its description, and paste it below with + Add job manually.")
    if host == "localhost" or host.endswith(".local"):
        raise LinkError("That address isn't a public website.")
    try:
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                raise LinkError("That address isn't a public website.")
    except socket.gaierror:
        raise LinkError("Couldn't find that website. Check the link.")
    return url.strip()


def _jobposting(html_text: str) -> dict | None:
    for block in re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html_text, re.S | re.I):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            d = stack.pop()
            if not isinstance(d, dict):
                continue
            kind = d.get("@type")
            if kind == "JobPosting" or (isinstance(kind, list) and "JobPosting" in kind):
                return d
            stack.extend(d.get("@graph") or [])
    return None


def _place(loc) -> str:
    out = []
    for item in loc if isinstance(loc, list) else [loc]:
        if isinstance(item, dict):
            addr = item.get("address") or {}
            if isinstance(addr, str):
                out.append(addr)
                continue
            country = addr.get("addressCountry")
            country = country.get("name") if isinstance(country, dict) else country
            out.append(", ".join(str(x) for x in (addr.get("addressLocality"), addr.get("addressRegion"), country) if x))
    return "; ".join(o for o in out if o)


def parse_page(html_text: str, url: str) -> dict:
    """Job details from a page: schema.org JobPosting when present, otherwise just the page title (marked partial)."""
    job = _jobposting(html_text)
    if job:
        org = job.get("hiringOrganization")
        company = org.get("name", "") if isinstance(org, dict) else str(org or "")
        place = _place(job.get("jobLocation"))
        if job.get("jobLocationType") == "TELECOMMUTE":
            place = ("Remote - " + place) if place else "Remote"
        pay = ""
        base = job.get("baseSalary")
        if isinstance(base, dict):
            val = base.get("value") if isinstance(base.get("value"), dict) else {}
            unit = str(val.get("unitText", "")).lower()
            period = "year" if "year" in unit else "month" if "month" in unit else "hour" if "hour" in unit else ""
            pay = salary_line(val.get("minValue"), val.get("maxValue"), base.get("currency") or "USD", period)
        return {"title": strip_html(str(job.get("title", ""))), "company": strip_html(company), "location": place, "url": url,
                "description": pay + strip_html(str(job.get("description", ""))), "complete": True}
    title = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\'](.*?)["\']', html_text, re.I | re.S) or re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
    site = re.search(r'<meta[^>]+property=["\']og:site_name["\'][^>]+content=["\'](.*?)["\']', html_text, re.I | re.S)
    desc = re.search(r'<meta[^>]+(?:name|property)=["\'](?:og:)?description["\'][^>]+content=["\'](.*?)["\']', html_text, re.I | re.S)
    return {"title": strip_html(title.group(1)) if title else "", "company": strip_html(site.group(1)) if site else "", "location": "", "url": url,
            "description": strip_html(desc.group(1)) if desc else "", "complete": False}


async def fetch_job(url: str) -> dict:
    url = _check_url(url)
    async with make_client() as client:
        try:
            r = await client.get(url)
        except Exception:
            raise LinkError("Couldn't open that link. Check it and try again.")
    if r.status_code in (401, 403, 429) or "text/html" not in r.headers.get("content-type", ""):
        raise LinkError("That page can't be read automatically (it blocks bots or needs a login). Copy the job description and use + Add job manually.")
    if r.status_code >= 400:
        raise LinkError(f"That page returned an error ({r.status_code}).")
    return parse_page(r.text[:3_000_000], str(r.url))
