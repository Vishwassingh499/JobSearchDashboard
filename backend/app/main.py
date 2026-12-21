import asyncio
import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.responses import Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from . import ai, autoapply, db, docx_edit, feeds, jobapis, linkimport, mailbox, matching, prep, resume as resume_io, salary, sources  # noqa: E402
from .options import LEVELS, LOCATIONS, ROLES, ROLE_SEARCH_TERM, SOURCE_LINKS, SOURCES, STATUSES  # noqa: E402

app = FastAPI(title="Job Search Dashboard")
db.init()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def latest_resume(c) -> dict | None:
    r = c.execute("SELECT * FROM resume ORDER BY id DESC LIMIT 1").fetchone()
    return dict(r) if r else None


def parse_job(row: dict) -> dict:
    row["matched"] = json.loads(row.get("matched") or "[]")
    row["missing"] = json.loads(row.get("missing") or "[]")
    return row


def with_apply_target(row: dict) -> dict:
    """Adds can_auto_apply; jobs saved before this feature get their form URL worked out from the posting link."""
    if not row.get("apply_url"):
        row["ats"], row["apply_url"] = feeds.detect_apply_target(row.get("url") or "")
    row["can_auto_apply"] = bool(row.get("apply_url")) and row.get("ats") in autoapply.SUPPORTED
    return row


def log_event(c, app_id: int, kind: str, note: str = "", message_id: str | None = None):
    c.execute("INSERT OR IGNORE INTO events(application_id, ts, kind, note, message_id) VALUES (?,?,?,?,?)", (app_id, now(), kind, note, message_id))


# ---------- meta ----------
@app.get("/api/options")
def options():
    return {"roles": list(ROLES), "locations": list(LOCATIONS), "sources": SOURCES, "levels": LEVELS, "statuses": STATUSES,
            "search_terms": ROLE_SEARCH_TERM, "source_links": SOURCE_LINKS}


@app.get("/api/status")
def status():
    with db.conn() as c:
        has_resume = latest_resume(c) is not None
    return {"ai_enabled": ai.available(), **ai.describe(), "gmail_configured": mailbox.configured(), "gmail_user": mailbox.connected_user(), "has_resume": has_resume}


@app.get("/api/ai/providers")
def ai_providers():
    return {k: {kk: v[kk] for kk in ("label", "needs_key", "key_url", "base_url", "note")} for k, v in ai.PROVIDERS.items()}


class AIModelsRequest(BaseModel):
    provider: str
    api_key: str = ""
    base_url: str = ""


class AIConnect(AIModelsRequest):
    model: str = ""


@app.post("/api/ai/models")
def ai_models(body: AIModelsRequest):
    try:
        return ai.list_models(body.provider, body.api_key, body.base_url)
    except ai.AIError as e:
        raise HTTPException(502, str(e))


@app.post("/api/ai/connect")
def ai_connect(body: AIConnect):
    try:
        ai.connect(body.provider, body.api_key, body.model, body.base_url)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except ai.AIError as e:
        raise HTTPException(502, str(e))
    return ai.describe()


@app.delete("/api/ai")
def ai_disconnect():
    ai.disconnect()
    return {"ok": True}


class GmailLogin(BaseModel):
    email: str
    app_password: str


@app.post("/api/gmail/connect")
def gmail_connect(body: GmailLogin):
    try:
        mailbox.connect(body.email.strip(), body.app_password)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except ConnectionError as e:
        raise HTTPException(502, str(e))
    return {"gmail_user": mailbox.connected_user()}


@app.delete("/api/gmail")
def gmail_disconnect():
    mailbox.disconnect()
    return {"ok": True}


@app.get("/api/settings")
def get_settings():
    return db.get_settings()


@app.put("/api/settings")
def put_settings(values: dict):
    db.save_settings(values)
    return db.get_settings()


class AdzunaKeys(BaseModel):
    app_id: str
    app_key: str
    country: str = "in"


@app.get("/api/job-apis")
def job_apis():
    a = jobapis.adzuna()
    return {"adzuna": {"connected": bool(a), "country": a["country"] if a else None}, "countries": {k: v[0] for k, v in feeds.ADZUNA_COUNTRIES.items()},
            **{name: {"connected": bool(jobapis.keyed(name))} for name in jobapis.KEYED}}


class ApiKey(BaseModel):
    api_key: str


@app.post("/api/job-apis/key/{name}")
async def connect_keyed_api(name: str, body: ApiKey):
    """Google Jobs (SerpApi) and JSearch: verifies the key, then saves it on this computer."""
    if name not in jobapis.KEYED:
        raise HTTPException(404, "Unknown service")
    key = body.api_key.strip()
    if not key:
        raise HTTPException(400, "Enter your API key.")
    left = None
    async with feeds.make_client() as client:
        try:
            if name == "serpapi":
                left = await feeds.probe_serpapi(client, key)
            else:
                await feeds.probe_jsearch(client, key)
        except feeds.JobApiError as e:
            raise HTTPException(400, str(e))
    jobapis.save_keyed(name, key)
    return {"connected": True, "searches_left": left}


@app.delete("/api/job-apis/key/{name}")
def disconnect_keyed_api(name: str):
    if name not in jobapis.KEYED:
        raise HTTPException(404, "Unknown service")
    jobapis.clear_keyed(name)
    return {"connected": False}


@app.post("/api/job-apis/adzuna")
async def connect_adzuna(body: AdzunaKeys):
    """Verifies the free Adzuna keys with a one-result search, then saves them on this computer."""
    if body.country not in feeds.ADZUNA_COUNTRIES or not body.app_id.strip() or not body.app_key.strip():
        raise HTTPException(400, "Enter your Adzuna App ID and App Key, and choose a country.")
    creds = {"app_id": body.app_id.strip(), "app_key": body.app_key.strip(), "country": body.country}
    async with feeds.make_client() as client:
        try:
            await feeds.probe_adzuna(client, creds)
        except feeds.AdzunaError as e:
            raise HTTPException(400, str(e))
    jobapis.save_adzuna(**creds)
    return {"connected": True}


@app.delete("/api/job-apis/adzuna")
def disconnect_adzuna():
    jobapis.clear_adzuna()
    return {"connected": False}


# ---------- company job boards ----------
class SourceAdd(BaseModel):
    text: str


@app.get("/api/sources")
def get_sources():
    return {"boards": db.get_settings()["boards"], "feeds": list(feeds.FEED_FETCHERS)}


@app.post("/api/sources/add")
async def add_source(body: SourceAdd):
    """Add a company by pasting its careers link (boards.greenhouse.io/x, jobs.lever.co/x, jobs.ashbyhq.com/x) or just its name."""
    pairs = feeds.parse_company_input(body.text)
    if not pairs:
        raise HTTPException(400, "Paste a careers link from boards.greenhouse.io, jobs.lever.co or jobs.ashbyhq.com, or type the company name.")
    async with feeds.make_client() as client:
        counts = await asyncio.gather(*[feeds.probe_board(client, ats, slug) for ats, slug in pairs])
    found = [(ats, slug, n) for (ats, slug), n in zip(pairs, counts) if n > 0]
    if not found:
        raise HTTPException(404, "No open job board was found for that. Check the link, or find the company's careers page and copy the Greenhouse, Lever or Ashby link from it.")
    boards = {k: list(v) for k, v in db.get_settings()["boards"].items()}
    for ats, slug, _ in found:
        if slug.lower() not in [s.lower() for s in boards.setdefault(ats, [])]:
            boards[ats].append(slug)
    db.save_settings({"boards": boards})
    return {"added": [{"board": feeds.ATS_LABEL[a], "slug": s, "jobs": n} for a, s, n in found], "boards": boards}


@app.delete("/api/sources/{ats}/{slug}")
def remove_source(ats: str, slug: str):
    boards = {k: [s for s in v if s != slug] if k == ats else list(v) for k, v in db.get_settings()["boards"].items()}
    db.save_settings({"boards": boards})
    return {"boards": boards}


# ---------- resume ----------
@app.post("/api/resume")
async def upload_resume(file: UploadFile = File(...)):
    data = await file.read()
    name = file.filename or ""
    try:
        text = resume_io.extract_text(name, data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    base, kind, note = await run_in_threadpool(resume_io.prepare_base, name, data)
    analysis = ai.analyze_resume(text)
    with db.conn() as c:
        c.execute("INSERT INTO resume(filename, original_name, text, analysis, base_docx, format_kind, format_note) VALUES (?,?,?,?,?,?,?)",
                  (name, name, text, json.dumps(analysis), base, kind, note))
    return get_resume()


@app.get("/api/resume")
def get_resume():
    with db.conn() as c:
        r = latest_resume(c)
    if not r:
        return None
    r["analysis"] = json.loads(r["analysis"] or "{}")
    r.pop("base_docx", None)
    r["format_kind"] = r.get("format_kind") or "text"
    return r


@app.post("/api/resume/analyze")
def reanalyze():
    with db.conn() as c:
        r = latest_resume(c)
        if not r:
            raise HTTPException(400, "Upload a resume first")
        c.execute("UPDATE resume SET analysis=? WHERE id=?", (json.dumps(ai.analyze_resume(r["text"])), r["id"]))
    return get_resume()


class ResumeText(BaseModel):
    text: str


@app.put("/api/resume")
def edit_resume(body: ResumeText):
    with db.conn() as c:
        r = latest_resume(c)
        if not r:
            raise HTTPException(400, "Upload a resume first")
        if r.get("format_kind") in ("docx", "pdf"):
            raise HTTPException(400, "Edit your Word or PDF file and upload it again, so the text and the formatting stay in sync.")
        c.execute("UPDATE resume SET text=? WHERE id=?", (body.text, r["id"]))
    return get_resume()


# ---------- jobs ----------
@app.post("/api/jobs/search")
async def search_jobs():
    settings = db.get_settings()
    with db.conn() as c:
        r = latest_resume(c)
    found, info = await sources.discover(settings, r["text"] if r else None)
    with db.conn() as c:
        for j in found:
            c.execute(
                """INSERT INTO jobs(source, external_id, company, title, location, url, description, posted_at, match_score, matched, missing, ats, apply_url, via)
                   VALUES (:source,:external_id,:company,:title,:location,:url,:description,:posted_at,:match_score,:matched_json,:missing_json,:ats,:apply_url,:via)
                   ON CONFLICT(source, external_id) DO UPDATE SET match_score=excluded.match_score, matched=excluded.matched, missing=excluded.missing,
                       ats=excluded.ats, apply_url=excluded.apply_url, via=excluded.via""",
                {"ats": None, "apply_url": None, "via": None, **j, "matched_json": json.dumps(j["matched"]), "missing_json": json.dumps(j["missing"])},
            )
    return {"found": len(found), **info}


@app.get("/api/jobs")
def list_jobs(min_score: int = 0, show_dismissed: bool = False):
    settings = db.get_settings()
    with db.conn() as c:
        rows = db.rows(c, """SELECT j.*, a.id AS application_id, a.status AS application_status
                             FROM jobs j LEFT JOIN applications a ON a.job_id = j.id
                             WHERE (:d OR j.dismissed = 0) AND j.match_score >= :m ORDER BY j.match_score DESC, j.id DESC""",
                       {"d": int(show_dismissed), "m": min_score})
    out = []
    for r in rows:
        manual = r["source"] == "Manual"
        if manual or (
            (settings["source"] in ("All sources", r["source"]))
            and sources.passes_filters(r, settings["role"], settings["location"], settings["levels"], settings.get("custom_title", ""))
        ):
            r["salary"] = salary.for_job(r, sources.job_level(r["title"], r["description"]))
            with_apply_target(r)
            r.pop("description")
            out.append(parse_job(r))
    return out


class ManualJob(BaseModel):
    company: str
    title: str
    url: str
    location: str = ""
    description: str = ""


class LinkRequest(BaseModel):
    url: str


@app.post("/api/jobs/from-link")
async def job_from_link(body: LinkRequest):
    """Reads a pasted job link to pre-fill the add-job form (nothing is saved). Big job sites that forbid automated access are refused."""
    try:
        return await linkimport.fetch_job(body.url)
    except linkimport.LinkError as e:
        raise HTTPException(422, str(e))


@app.post("/api/jobs/manual")
def add_manual_job(job: ManualJob):
    with db.conn() as c:
        r = latest_resume(c)
        m = matching.match(r["text"], f"{job.title}\n{job.description}") if r else {"score": 0, "matched": [], "missing": []}
        ats, apply_url = feeds.detect_apply_target(job.url)
        cur = c.execute(
            "INSERT INTO jobs(source, external_id, company, title, location, url, description, match_score, matched, missing, ats, apply_url) VALUES ('Manual',?,?,?,?,?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, job.company, job.title, job.location, job.url, job.description, m["score"], json.dumps(m["matched"]), json.dumps(m["missing"]), ats, apply_url),
        )
    return {"id": cur.lastrowid}


@app.post("/api/jobs/{job_id}/dismiss")
def dismiss_job(job_id: int):
    with db.conn() as c:
        c.execute("UPDATE jobs SET dismissed=1 WHERE id=?", (job_id,))
    return {"ok": True}


@app.post("/api/jobs/{job_id}/prep")
def make_prep(job_id: int, refresh: bool = False):
    """Interview preparation guide for a job. Saved, so reopening is instant; refresh=true rebuilds it (e.g. after changing your resume)."""
    with db.conn() as c:
        stored = c.execute("SELECT content FROM prep WHERE job_id=?", (job_id,)).fetchone()
        if stored and not refresh:
            return json.loads(stored["content"])
        job = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not job:
            raise HTTPException(404, "Job not found")
        r = latest_resume(c)
    job = dict(job)
    resume_text = r["text"] if r else None
    levels = sources.job_level(job["title"], job["description"] or "")
    result = prep.build(job, resume_text, levels)
    result["salary"] = salary.for_job({**job, "description": job["description"] or ""}, levels)
    result = prep.enhance(result, job, resume_text)  # network call, so no database connection is held open
    with db.conn() as c:
        c.execute("INSERT OR REPLACE INTO prep(job_id, content, ai_used, created_at) VALUES (?,?,?,?)", (job_id, json.dumps(result), int(result["ai_used"]), now()))
    return result


# ---------- applications ----------
def _prepare(c, job_id: int) -> int:
    existing = c.execute("SELECT id FROM applications WHERE job_id=?", (job_id,)).fetchone()
    if existing:
        return existing["id"]
    job = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    r = latest_resume(c)
    if not job or not r:
        raise HTTPException(400, "Job not found or no resume uploaded")
    if r.get("base_docx"):
        # Format-preserving path: propose line edits against the original document; the file itself is never rebuilt.
        t = ai.tailor_docx(docx_edit.units(docx_edit.load(r["base_docx"])), r["text"], dict(job))
        stored_text, edits = r["text"], json.dumps(t["edits"])
    else:
        t = ai.tailor_resume(r["text"], dict(job))
        stored_text, edits = t["tailored_resume"], None
    cur = c.execute(
        "INSERT INTO applications(job_id, status, tailored_resume, suggestions, cover_note, edits, resume_id) VALUES (?,?,?,?,?,?,?)",
        (job_id, "draft", stored_text, json.dumps({k: t.get(k) for k in ("changes", "suggestions", "match_score", "missing_skills", "ai_used", "ai_error", "dropped_edits")}),
         t.get("cover_note", ""), edits, r["id"]),
    )
    note = "Tailored resume prepared" if edits is None else f"{len(t['edits'])} line edit(s) proposed; your resume's formatting is untouched"
    log_event(c, cur.lastrowid, "draft", note + ("" if t.get("ai_used") or edits is not None else " (heuristic mode, no AI key)"))
    return cur.lastrowid


@app.post("/api/applications/prepare/{job_id}")
def prepare(job_id: int):
    with db.conn() as c:
        return {"id": _prepare(c, job_id)}


@app.post("/api/applications/prepare-bulk")
def prepare_bulk(limit: int = 10):
    """Draft applications for the best-matching jobs. Nothing is submitted until you approve each draft."""
    threshold = db.get_settings()["min_match_for_bulk"]
    ids = [j["id"] for j in list_jobs(min_score=threshold) if not j["application_id"]][:limit]
    created = []
    for job_id in ids:
        with db.conn() as c:
            created.append(_prepare(c, job_id))
    return {"created": created}


def _application(c, app_id: int) -> dict:
    row = c.execute("""SELECT a.*, j.company, j.title, j.location, j.url, j.source, j.match_score, j.description AS job_description, j.ats, j.apply_url,
                              (SELECT format_kind FROM resume WHERE id = a.resume_id) AS format_kind
                       FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.id=?""", (app_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Application not found")
    d = with_apply_target(dict(row))
    d["edits"] = json.loads(d["edits"]) if d.get("edits") is not None else None  # None = text-only resume, [] = formatted resume with no proposed edits
    description = d.pop("job_description") or ""
    d["salary"] = salary.for_job({"title": d["title"], "location": d["location"], "description": description}, sources.job_level(d["title"], description))
    d["suggestions"] = json.loads(d["suggestions"] or "{}")
    d["events"] = db.rows(c, "SELECT ts, kind, note FROM events WHERE application_id=? ORDER BY id", (app_id,))
    return d


@app.get("/api/applications")
def list_applications():
    with db.conn() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM applications ORDER BY updated_at DESC, id DESC")]
        out = []
        for i in ids:
            d = _application(c, i)
            d.pop("tailored_resume")
            out.append(d)
    return out


@app.get("/api/applications/{app_id}")
def get_application(app_id: int):
    with db.conn() as c:
        return _application(c, app_id)


class EditPatch(BaseModel):
    id: int
    new: str | None = None
    accepted: bool | None = None


class AppEdit(BaseModel):
    tailored_resume: str | None = None
    cover_note: str | None = None
    notes: str | None = None
    edits: list[EditPatch] | None = None


@app.put("/api/applications/{app_id}")
def edit_application(app_id: int, body: AppEdit):
    with db.conn() as c:
        fields = body.model_dump(exclude_none=True, exclude={"edits"})
        for field, value in fields.items():
            c.execute(f"UPDATE applications SET {field}=?, updated_at=? WHERE id=?", (value, now(), app_id))
        if body.edits is not None:
            stored = _application(c, app_id)["edits"] or []
            patches = {p.id: p for p in body.edits}
            for e in stored:
                p = patches.get(e["id"])
                if p:
                    e["new"] = e["new"] if p.new is None else p.new
                    e["accepted"] = e["accepted"] if p.accepted is None else p.accepted
            c.execute("UPDATE applications SET edits=?, updated_at=? WHERE id=?", (json.dumps(stored), now(), app_id))
        return _application(c, app_id)


class Submitted(BaseModel):
    note: str = ""


@app.post("/api/applications/track/{job_id}")
def track_applied(job_id: int, body: Submitted = Submitted()):
    """For jobs you apply to yourself on the original site: records it as applied (no tailoring), so it still shows up in your tracker."""
    with db.conn() as c:
        if c.execute("SELECT 1 FROM applications WHERE job_id=?", (job_id,)).fetchone():
            raise HTTPException(400, "This job is already in your applications")
        if not c.execute("SELECT 1 FROM jobs WHERE id=?", (job_id,)).fetchone():
            raise HTTPException(404, "Job not found")
        r = latest_resume(c)
        note = body.note.strip()
        cur = c.execute(
            "INSERT INTO applications(job_id, status, tailored_resume, suggestions, cover_note, edits, resume_id, applied_at, notes) VALUES (?,?,?,?,?,?,?,?,?)",
            (job_id, "applied", r["text"] if r else "", json.dumps({"tracked_only": True, "ai_used": False, "changes": [], "suggestions": [], "missing_skills": []}), "",
             "[]" if r and r.get("base_docx") else None, r["id"] if r else None, now(), f"Confirmation: {note}" if note else ""),
        )
        log_event(c, cur.lastrowid, "applied", "You applied yourself on the original site and are tracking it here" + (f" ({note[:120]})" if note else ""))
        return {"id": cur.lastrowid}


@app.post("/api/applications/{app_id}/start")
def start_application(app_id: int):
    """Step 1: you download the resume and open the company's page. Nothing is marked as applied yet."""
    with db.conn() as c:
        a = _application(c, app_id)
        if a["status"] != "draft":
            raise HTTPException(400, "This application was already submitted")
        log_event(c, app_id, "opened", "Opened the company's application page to submit it yourself")
        return {"apply_url": a["url"], "resume_url": f"/api/applications/{app_id}/resume.docx"}


@app.post("/api/applications/{app_id}/approve")
def approve(app_id: int, body: Submitted = Submitted()):
    """Step 2: you confirm you submitted it on the company's site. The dashboard can't see or perform the submission itself."""
    with db.conn() as c:
        a = _application(c, app_id)
        if a["status"] != "draft":
            raise HTTPException(400, "This application was already marked as submitted")
        note = body.note.strip()
        notes = (a.get("notes") or "") + (("\n" if a.get("notes") else "") + f"Confirmation: {note}" if note else "")
        c.execute("UPDATE applications SET status='applied', applied_at=?, updated_at=?, notes=? WHERE id=?", (now(), now(), notes, app_id))
        log_event(c, app_id, "applied", "You confirmed this was submitted on the company's site" + (f" ({note[:120]})" if note else ""))
        return {"apply_url": a["url"], "resume_url": f"/api/applications/{app_id}/resume.docx"}


class StatusUpdate(BaseModel):
    status: str
    note: str = ""


@app.post("/api/applications/{app_id}/status")
def set_status(app_id: int, body: StatusUpdate):
    if body.status not in STATUSES:
        raise HTTPException(400, "Invalid status")
    with db.conn() as c:
        _application(c, app_id)
        c.execute("UPDATE applications SET status=?, updated_at=? WHERE id=?", (body.status, now(), app_id))
        log_event(c, app_id, body.status, body.note or "Status updated manually")
        return _application(c, app_id)


@app.delete("/api/applications/{app_id}")
def delete_application(app_id: int):
    with db.conn() as c:
        c.execute("DELETE FROM events WHERE application_id=?", (app_id,))
        c.execute("DELETE FROM applications WHERE id=?", (app_id,))
    return {"ok": True}


@app.get("/api/applications/{app_id}/resume.docx")
def download_resume(app_id: int):
    """The resume as a Word file. For formatted resumes this is the ORIGINAL document with only the accepted line edits applied."""
    with db.conn() as c:
        data, name = _resume_file(c, _application(c, app_id))
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{name}.docx"'})


def _resume_file(c, a: dict) -> tuple[bytes, str]:
    base = c.execute("SELECT base_docx, original_name FROM resume WHERE id=?", (a["resume_id"],)).fetchone() if a.get("resume_id") else None
    safe = lambda s: re.sub(r"[^\w-]+", "_", s).strip("_")[:60]  # noqa: E731
    if a["edits"] is not None and base and base["base_docx"]:
        stem = safe(Path(base["original_name"] or "resume").stem) or "resume"
        return docx_edit.apply_edits(base["base_docx"], a["edits"]), f"{stem}-{safe(a['company'])}"
    return resume_io.to_docx(a["tailored_resume"]), f"resume-{safe(a['company'])}-{safe(a['title'])}"


# ---------- apply for me (Chrome) ----------
@app.get("/api/apply-profile")
def get_apply_profile():
    return {"profile": db.get_profile(autoapply.PROFILE_DEFAULTS), "required": list(autoapply.REQUIRED_PROFILE), "daily_cap": AUTO_APPLY_DAILY_CAP}


@app.put("/api/apply-profile")
def put_apply_profile(values: dict):
    clean = {k: v for k, v in values.items() if k in autoapply.PROFILE_DEFAULTS}
    answers = [{"match": str(a.get("match", "")).strip(), "answer": str(a.get("answer", "")).strip()} for a in clean.get("answers", []) if isinstance(a, dict)]
    clean["answers"] = [a for a in answers if a["match"] and a["answer"]]
    db.save_profile({**db.get_profile(autoapply.PROFILE_DEFAULTS), **clean})
    return get_apply_profile()


AUTO_APPLY_DAILY_CAP = int(os.getenv("JOBDASH_AUTO_APPLY_DAILY_CAP", "10"))
SHOTS = db.DB_PATH.parent / "applications"


class _AutoHooks(autoapply.Hooks):
    LOGGED = {"ready_for_you": "Chrome is open with the form filled; waiting for you to finish it", "failed": "Automatic step failed", "stopped": "Automatic step stopped",
              "closed": "Chrome window closed before a confirmation page appeared", "timed_out": "Stopped waiting for a confirmation page"}

    def state(self, app_id: int, state: str, message: str) -> None:
        if state in self.LOGGED:
            with db.conn() as c:
                log_event(c, app_id, "auto_" + state, message)

    def confirmed(self, app_id: int, matched: str, screenshot: str | None) -> None:
        with db.conn() as c:
            row = c.execute("SELECT status FROM applications WHERE id=?", (app_id,)).fetchone()
            if row and row["status"] == "draft":
                c.execute("UPDATE applications SET status='applied', applied_at=?, updated_at=? WHERE id=?", (now(), now(), app_id))
            log_event(c, app_id, "applied", f"The company's page showed a confirmation (“{matched}”) after the dashboard filled the form in Chrome")


class AutoApplyRequest(BaseModel):
    submit: bool = False


@app.post("/api/applications/{app_id}/auto-apply")
async def auto_apply(app_id: int, body: AutoApplyRequest = AutoApplyRequest()):
    profile = db.get_profile(autoapply.PROFILE_DEFAULTS)
    with db.conn() as c:
        a = _application(c, app_id)
        if a["status"] != "draft":
            raise HTTPException(400, "This application was already submitted")
        if not a["can_auto_apply"]:
            raise HTTPException(400, "Automatic applying only works for jobs hosted on Greenhouse, Lever or Ashby. Use “Apply on site” for this one.")
        missing = autoapply.missing_profile(profile)
        if missing:
            raise HTTPException(400, "Fill in your apply profile first (missing: " + ", ".join(missing) + ").")
        busy = autoapply.active_run()
        if busy is not None:
            raise HTTPException(409, "Another automatic application is in progress. Finish or stop it first.")
        today = now()[:10]
        used = c.execute("SELECT COUNT(*) FROM events WHERE kind='auto_started' AND ts LIKE ?", (today + "%",)).fetchone()[0]
        if used >= AUTO_APPLY_DAILY_CAP:
            raise HTTPException(429, f"Daily limit of {AUTO_APPLY_DAILY_CAP} automatic applications reached. This protects your accounts from being flagged as spam.")
        data, name = _resume_file(c, a)
        log_event(c, app_id, "auto_started", "Dashboard opened the form in Chrome" + (" and will submit it if everything is answered" if body.submit else " and will fill it for you to review"))
    folder = Path(tempfile.mkdtemp(prefix="jobdash-"))
    resume_path = folder / f"{name}.docx"
    resume_path.write_bytes(data)
    SHOTS.mkdir(parents=True, exist_ok=True)
    return autoapply.start(app_id, a["apply_url"], profile, str(resume_path), a.get("cover_note") or "", body.submit, str(SHOTS / f"{app_id}-confirmation.png"), _AutoHooks())


@app.get("/api/applications/{app_id}/auto-apply")
def auto_apply_state(app_id: int):
    return autoapply.get_state(app_id) or {"state": "idle", "message": "", "needs": [], "filled": []}


@app.post("/api/applications/{app_id}/auto-apply/stop")
def auto_apply_stop(app_id: int):
    return {"stopped": autoapply.stop(app_id)}


@app.get("/api/applications/{app_id}/confirmation.png")
def confirmation_shot(app_id: int):
    path = SHOTS / f"{app_id}-confirmation.png"
    if not path.exists():
        raise HTTPException(404, "No confirmation screenshot")
    return Response(path.read_bytes(), media_type="image/png")


# ---------- replies & stats ----------
def apply_messages(c, messages: list[dict]) -> int:
    apps = db.rows(c, "SELECT a.id, a.status, j.company FROM applications a JOIN jobs j ON j.id=a.job_id WHERE a.status NOT IN ('draft','withdrawn')")
    changed = 0
    for msg in messages:
        detected = mailbox.classify(msg["subject"], msg["body"])
        if not detected:
            continue
        for a in apps:
            if not mailbox.matches_company(a["company"], msg["sender"], msg["subject"], msg["body"]):
                continue
            if c.execute("SELECT 1 FROM events WHERE application_id=? AND message_id=?", (a["id"], msg["message_id"])).fetchone():
                continue
            new = mailbox.next_status(a["status"], detected)
            log_event(c, a["id"], detected, f"Email: {msg['subject'][:120]}", msg["message_id"])
            if new != a["status"]:
                c.execute("UPDATE applications SET status=?, updated_at=? WHERE id=?", (new, now(), a["id"]))
                a["status"] = new
            changed += 1
    return changed


@app.post("/api/mail/sync")
def sync_mail(days: int = 30):
    if not mailbox.configured():
        raise HTTPException(400, "Connect your Gmail account first")
    try:
        messages = mailbox.fetch_recent(days)
    except Exception as e:
        raise HTTPException(502, f"Mailbox error: {e}")
    with db.conn() as c:
        return {"scanned": len(messages), "updates": apply_messages(c, messages)}


@app.get("/api/stats")
def stats():
    with db.conn() as c:
        counts = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM applications GROUP BY status")}
    total_jobs = len(list_jobs())
    applied = sum(v for k, v in counts.items() if k not in ("draft", "withdrawn"))
    replied = sum(counts.get(k, 0) for k in ("acknowledged", "assessment", "interview", "offer", "rejected"))
    return {"by_status": {s: counts.get(s, 0) for s in STATUSES}, "total_jobs": total_jobs, "applied": applied, "replied": replied,
            "response_rate": round(100 * replied / applied) if applied else 0}


_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.exists() and not os.getenv("JOBDASH_NO_STATIC"):
    app.mount("/", StaticFiles(directory=_dist, html=True), name="static")
