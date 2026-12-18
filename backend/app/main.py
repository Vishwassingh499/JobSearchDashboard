import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.responses import Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from . import ai, db, mailbox, matching, resume as resume_io, sources  # noqa: E402
from .options import LEVELS, LOCATIONS, ROLES, SOURCES, STATUSES  # noqa: E402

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


def log_event(c, app_id: int, kind: str, note: str = "", message_id: str | None = None):
    c.execute("INSERT OR IGNORE INTO events(application_id, ts, kind, note, message_id) VALUES (?,?,?,?,?)", (app_id, now(), kind, note, message_id))


# ---------- meta ----------
@app.get("/api/options")
def options():
    return {"roles": list(ROLES), "locations": list(LOCATIONS), "sources": SOURCES, "levels": LEVELS, "statuses": STATUSES}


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


# ---------- resume ----------
@app.post("/api/resume")
async def upload_resume(file: UploadFile = File(...)):
    try:
        text = resume_io.extract_text(file.filename or "", await file.read())
    except ValueError as e:
        raise HTTPException(400, str(e))
    analysis = ai.analyze_resume(text)
    with db.conn() as c:
        c.execute("INSERT INTO resume(filename, text, analysis) VALUES (?,?,?)", (file.filename, text, json.dumps(analysis)))
    return get_resume()


@app.get("/api/resume")
def get_resume():
    with db.conn() as c:
        r = latest_resume(c)
    if not r:
        return None
    r["analysis"] = json.loads(r["analysis"] or "{}")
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
                """INSERT INTO jobs(source, external_id, company, title, location, url, description, posted_at, match_score, matched, missing)
                   VALUES (:source,:external_id,:company,:title,:location,:url,:description,:posted_at,:match_score,:matched_json,:missing_json)
                   ON CONFLICT(source, external_id) DO UPDATE SET match_score=excluded.match_score, matched=excluded.matched, missing=excluded.missing""",
                {**j, "matched_json": json.dumps(j["matched"]), "missing_json": json.dumps(j["missing"])},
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
            and sources.passes_filters(r, settings["role"], settings["location"], settings["levels"])
        ):
            r.pop("description")
            out.append(parse_job(r))
    return out


class ManualJob(BaseModel):
    company: str
    title: str
    url: str
    location: str = ""
    description: str = ""


@app.post("/api/jobs/manual")
def add_manual_job(job: ManualJob):
    with db.conn() as c:
        r = latest_resume(c)
        m = matching.match(r["text"], f"{job.title}\n{job.description}") if r else {"score": 0, "matched": [], "missing": []}
        cur = c.execute(
            "INSERT INTO jobs(source, external_id, company, title, location, url, description, match_score, matched, missing) VALUES ('Manual',?,?,?,?,?,?,?,?,?)",
            (now(), job.company, job.title, job.location, job.url, job.description, m["score"], json.dumps(m["matched"]), json.dumps(m["missing"])),
        )
    return {"id": cur.lastrowid}


@app.post("/api/jobs/{job_id}/dismiss")
def dismiss_job(job_id: int):
    with db.conn() as c:
        c.execute("UPDATE jobs SET dismissed=1 WHERE id=?", (job_id,))
    return {"ok": True}


# ---------- applications ----------
def _prepare(c, job_id: int) -> int:
    existing = c.execute("SELECT id FROM applications WHERE job_id=?", (job_id,)).fetchone()
    if existing:
        return existing["id"]
    job = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    r = latest_resume(c)
    if not job or not r:
        raise HTTPException(400, "Job not found or no resume uploaded")
    t = ai.tailor_resume(r["text"], dict(job))
    cur = c.execute(
        "INSERT INTO applications(job_id, status, tailored_resume, suggestions, cover_note) VALUES (?,?,?,?,?)",
        (job_id, "draft", t["tailored_resume"], json.dumps({k: t.get(k) for k in ("changes", "suggestions", "match_score", "missing_skills", "ai_used", "ai_error")}), t.get("cover_note", "")),
    )
    log_event(c, cur.lastrowid, "draft", "Tailored resume prepared" + ("" if t.get("ai_used") else " (heuristic mode, no AI key)"))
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
    row = c.execute("""SELECT a.*, j.company, j.title, j.location, j.url, j.source, j.match_score
                       FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.id=?""", (app_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Application not found")
    d = dict(row)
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


class AppEdit(BaseModel):
    tailored_resume: str | None = None
    cover_note: str | None = None
    notes: str | None = None


@app.put("/api/applications/{app_id}")
def edit_application(app_id: int, body: AppEdit):
    with db.conn() as c:
        for field, value in body.model_dump(exclude_none=True).items():
            c.execute(f"UPDATE applications SET {field}=?, updated_at=? WHERE id=?", (value, now(), app_id))
        return _application(c, app_id)


@app.post("/api/applications/{app_id}/approve")
def approve(app_id: int):
    """Marks the draft as applied after you've reviewed it; returns the apply link and resume download."""
    with db.conn() as c:
        a = _application(c, app_id)
        if a["status"] != "draft":
            raise HTTPException(400, "Only drafts can be approved")
        c.execute("UPDATE applications SET status='applied', applied_at=?, updated_at=? WHERE id=?", (now(), now(), app_id))
        log_event(c, app_id, "applied", "Approved and submitted via company application page")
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
    with db.conn() as c:
        a = _application(c, app_id)
    name = f"resume-{a['company']}-{a['title']}".replace(" ", "_").replace("/", "-")[:80]
    return Response(resume_io.to_docx(a["tailored_resume"]), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{name}.docx"'})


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
