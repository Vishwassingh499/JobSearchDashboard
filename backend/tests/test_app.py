import os
import tempfile

os.environ["JOBDASH_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ["JOBDASH_NO_STATIC"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import mailbox, matching, sources  # noqa: E402
from app.main import app  # noqa: E402
from app.options import LEVELS  # noqa: E402

INTERN, ENTRY, MID, SENIOR, LEAD = LEVELS

RESUME = ("Jane Doe\njane@example.com github.com/jane linkedin.com/in/jane\n## Skills\nPython, React, Node.js, PostgreSQL, Docker, Git, REST APIs, JavaScript\n"
          "## Experience\nIntern at Acme: built REST APIs in Python reducing latency by 30%.\n## Education\nB.Tech CS\n## Projects\nTodo app in React and Node.js. " * 3)


def test_skill_matching():
    m = matching.match(RESUME, "Needs React, Python, Kubernetes and AWS")
    assert set(m["matched"]) == {"react", "python"}
    assert set(m["missing"]) == {"kubernetes", "aws"}


def test_filters():
    base = {"location": "Bengaluru, India", "description": ""}
    ok = lambda title, **kw: sources.passes_filters({**base, "title": title, **kw}, "Frontend Developer", "Bangalore", [ENTRY])  # noqa: E731
    assert ok("Frontend Engineer")
    assert not ok("Senior Frontend Engineer")
    assert ok("Junior Frontend Developer")
    assert not ok("Backend Engineer")
    assert not ok("Frontend Engineer", location="Berlin")
    assert not ok("Frontend Engineer", description="Requires 5+ years of experience")
    assert not ok("Sales Engineer")


def test_mail_classification():
    assert mailbox.classify("Update", "Unfortunately we will not be moving forward") == "rejected"
    assert mailbox.classify("Interview invite", "Please schedule a call") == "interview"
    assert mailbox.classify("Thanks", "Thank you for applying to Acme") == "acknowledged"
    assert mailbox.next_status("interview", "acknowledged") == "interview"
    assert mailbox.next_status("applied", "rejected") == "rejected"
    assert mailbox.matches_company("Acme Pvt Ltd", "Acme Careers <jobs@acme.com>", "Hi", "")


def test_end_to_end_flow(monkeypatch):
    c = TestClient(app)
    assert c.get("/api/options").json()["locations"][1] == "Bangalore"

    files = {"file": ("resume.txt", RESUME.encode(), "text/plain")}
    r = c.post("/api/resume", files=files).json()
    assert r["analysis"]["skills"]

    async def fake_discover(settings, text):
        job = {"source": "Lever", "external_id": "1", "company": "Acme", "title": "Frontend Engineer", "location": "Bangalore",
               "url": "https://jobs.example/1", "description": "React and Python required", "posted_at": ""}
        m = matching.match(text, job["description"])
        return [{**job, "match_score": m["score"], "matched": m["matched"], "missing": m["missing"]}], {"fetched": 1, "errors": []}

    monkeypatch.setattr(sources, "discover", fake_discover)
    c.put("/api/settings", json={"role": "Frontend Developer", "location": "Bangalore"})
    assert c.post("/api/jobs/search").json()["found"] == 1
    jobs = c.get("/api/jobs").json()
    assert len(jobs) == 1 and jobs[0]["match_score"] == 100

    app_id = c.post(f"/api/applications/prepare/{jobs[0]['id']}").json()["id"]
    a = c.get(f"/api/applications/{app_id}").json()
    assert a["status"] == "draft" and "Skills relevant" in a["tailored_resume"]

    res = c.post(f"/api/applications/{app_id}/approve").json()
    assert res["apply_url"] == "https://jobs.example/1"
    assert c.post(f"/api/applications/{app_id}/approve").status_code == 400
    assert c.get(f"/api/applications/{app_id}/resume.docx").content[:2] == b"PK"

    from app.main import apply_messages, db
    with db.conn() as conn:
        n = apply_messages(conn, [{"message_id": "<m1>", "sender": "Acme Recruiting <hr@acme.com>", "subject": "Next steps", "body": "We'd like to schedule a call for an interview."}])
        assert n == 1
        assert apply_messages(conn, [{"message_id": "<m1>", "sender": "Acme <hr@acme.com>", "subject": "Next steps", "body": "interview"}]) == 0
    assert c.get(f"/api/applications/{app_id}").json()["status"] == "interview"
    s = c.get("/api/stats").json()
    assert s["applied"] == 1 and s["replied"] == 1 and s["response_rate"] == 100


def _passes(title, role="Any software development", levels=(), description=""):
    job = {"title": title, "location": "Bangalore", "description": description}
    return sources.passes_filters(job, role, "Bangalore", list(levels))


def test_level_title_boundaries():
    assert _passes("Software Engineer, New Grad", levels=[ENTRY]) and _passes("Software Development Engineer I", levels=[ENTRY]) and _passes("Associate Software Engineer", levels=[ENTRY])
    assert not _passes("Senior Software Engineer in Test", levels=[ENTRY]) and not _passes("Software Development Engineer III DevOps", levels=[ENTRY]) and not _passes("Software Engineer II", levels=[ENTRY])
    assert not _passes("Technical Operations Engineer")


def test_multi_select_levels():
    sde1, sde2, sde3 = "Software Development Engineer I", "Software Engineer II", "SDE 3"
    assert _passes(sde1, levels=[ENTRY, MID]) and _passes(sde2, levels=[ENTRY, MID]) and not _passes(sde3, levels=[ENTRY, MID])
    assert _passes(sde2, levels=[MID]) and not _passes(sde1, levels=[MID])
    assert _passes(sde3, levels=[SENIOR, LEAD]) and _passes("Staff Software Engineer", levels=[SENIOR, LEAD])
    assert _passes("Security Engineer IV", levels=[SENIOR]) and not _passes("Security Engineer IV", levels=[ENTRY, MID])
    assert _passes("Software Engineer Intern", levels=[INTERN]) and not _passes("Software Engineer Intern", levels=[ENTRY])
    assert all(_passes(t) for t in (sde1, sde2, sde3))  # no level selected = any level
    # No title marker: years of experience decide, and "unknown" stays visible for entry and mid.
    assert _passes("Software Engineer", levels=[ENTRY]) and _passes("Software Engineer", levels=[MID])
    assert not _passes("Software Engineer", levels=[ENTRY], description="5+ years of experience") and _passes("Software Engineer", levels=[MID], description="4 years of experience")


def test_non_engineering_roles():
    assert _passes("Business Analyst", "Business Analyst") and _passes("Junior Business Analyst", "Business Analyst", [ENTRY])
    assert _passes("Associate Product Analyst", "Product Analyst", [ENTRY]) and not _passes("Business Analyst", "Product Analyst")
    assert _passes("QA Analyst", "QA / Test Engineer (SDET)") and _passes("Quality Assurance Tester", "QA / Test Engineer (SDET)")
    assert _passes("Associate Product Manager", "Product Manager (incl. APM)", [ENTRY]) and not _passes("Senior Product Manager", "Product Manager (incl. APM)", [ENTRY])
    assert not _passes("Business Analyst")  # analysts are not software-development roles
    assert not _passes("Rapid Response Engineer", "Backend Developer")  # "api" must not match inside "rapid"


def test_analyst_skills_matching():
    m = matching.match("Analyst skilled in SQL, Tableau and Microsoft Excel. Wrote user stories in Jira.", "Needs SQL, Excel, Power BI, user stories")
    assert set(m["matched"]) == {"sql", "excel", "user stories"} and m["missing"] == ["power bi"]
    assert "excel" not in matching.extract_skills("We want people who excel at teamwork")


def test_gmail_connect_from_dashboard(monkeypatch):
    import imaplib
    import stat

    c = TestClient(app)
    assert c.get("/api/status").json()["gmail_configured"] is False

    class FakeImap:
        def login(self, user, pw):
            if pw != "abcdefghijklmnop":
                raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

        def logout(self):
            pass

    monkeypatch.setattr(mailbox, "_imap", lambda user, pw: (FakeImap().login(user, pw), FakeImap())[1])

    bad = c.post("/api/gmail/connect", json={"email": "me@gmail.com", "app_password": "wrong"})
    assert bad.status_code == 400 and not c.get("/api/status").json()["gmail_configured"]

    ok = c.post("/api/gmail/connect", json={"email": "me@gmail.com", "app_password": "abcd efgh ijkl mnop"})
    assert ok.status_code == 200
    st = c.get("/api/status").json()
    assert st["gmail_configured"] and st["gmail_user"] == "me@gmail.com"
    assert stat.S_IMODE(mailbox._cred_path().stat().st_mode) == 0o600

    c.delete("/api/gmail")
    assert not c.get("/api/status").json()["gmail_configured"]


class _Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


def test_free_ai_provider_connect_and_tailor(monkeypatch):
    import stat

    from app import ai

    c = TestClient(app)
    assert c.get("/api/status").json()["ai_enabled"] is False
    assert {"gemini", "openrouter", "ollama"} <= set(c.get("/api/ai/providers").json())

    calls = []
    tailored = {"tailored_resume": "# Jane\n## Skills\n- Python, React " * 10, "changes": [], "suggestions": ["Learn Kubernetes"], "match_score": 80, "missing_skills": [], "cover_note": "Hi"}

    def fake_request(method, url, headers=None, **kw):
        calls.append((method, url, headers.get("Authorization")))
        if url.endswith("/models"):
            return _Resp(200, {"data": [{"id": "models/gemini-x-flash"}, {"id": "models/text-embedding-1"}]})
        if headers.get("Authorization") != "Bearer good-key":
            return _Resp(401, {"error": {"message": "bad key"}})
        text = "```json\n" + json.dumps(tailored) + "\n```" if "JOB POSTING" in kw["json"]["messages"][1]["content"] else "ok"
        return _Resp(200, {"choices": [{"message": {"content": text}}]})

    import json
    monkeypatch.setattr(ai.httpx, "request", fake_request)

    assert c.post("/api/ai/models", json={"provider": "gemini", "api_key": "good-key"}).json() == {"models": ["gemini-x-flash"], "suggested": "gemini-x-flash"}
    bad = c.post("/api/ai/connect", json={"provider": "gemini", "api_key": "nope", "model": "gemini-x-flash"})
    assert bad.status_code == 502 and "rejected" in bad.json()["detail"] and not c.get("/api/status").json()["ai_enabled"]
    assert c.post("/api/ai/connect", json={"provider": "gemini", "api_key": "good-key", "model": ""}).status_code == 400

    assert c.post("/api/ai/connect", json={"provider": "gemini", "api_key": "good-key", "model": "gemini-x-flash"}).status_code == 200
    st = c.get("/api/status").json()
    assert st["ai_enabled"] and st["ai_provider"] == "gemini" and st["ai_model"] == "gemini-x-flash"
    assert stat.S_IMODE(ai._path().stat().st_mode) == 0o600

    res = ai.tailor_resume(RESUME, {"title": "Dev", "company": "Acme", "location": "", "description": "Python"})
    assert res["ai_used"] is True and res["suggestions"] == ["Learn Kubernetes"]

    monkeypatch.setattr(ai.httpx, "request", lambda *a, **k: _Resp(429, {"error": {"message": "quota"}}))
    fallback = ai.tailor_resume(RESUME, {"title": "Dev", "company": "Acme", "location": "", "description": "Python"})
    assert fallback["ai_used"] is False and "Rate limit" in fallback["ai_error"]

    c.delete("/api/ai")
    assert not c.get("/api/status").json()["ai_enabled"]
