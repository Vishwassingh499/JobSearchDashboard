import os
import tempfile

os.environ["JOBDASH_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ["JOBDASH_NO_STATIC"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import mailbox, matching, sources  # noqa: E402
from app.main import app  # noqa: E402

RESUME = ("Jane Doe\njane@example.com github.com/jane linkedin.com/in/jane\n## Skills\nPython, React, Node.js, PostgreSQL, Docker, Git, REST APIs, JavaScript\n"
          "## Experience\nIntern at Acme: built REST APIs in Python reducing latency by 30%.\n## Education\nB.Tech CS\n## Projects\nTodo app in React and Node.js. " * 3)


def test_skill_matching():
    m = matching.match(RESUME, "Needs React, Python, Kubernetes and AWS")
    assert set(m["matched"]) == {"react", "python"}
    assert set(m["missing"]) == {"kubernetes", "aws"}


def test_filters():
    base = {"location": "Bengaluru, India", "description": ""}
    ok = lambda title, **kw: sources.passes_filters({**base, "title": title, **kw}, "Frontend Developer", "Bangalore", True)  # noqa: E731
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


def test_entry_level_title_boundaries():
    f = lambda title: sources.passes_filters({"title": title, "location": "Bangalore", "description": ""}, "Any software development (entry level)", "Bangalore", True)  # noqa: E731
    assert f("Software Engineer, New Grad") and f("Software Development Engineer I") and f("Associate Software Engineer")
    assert not f("Senior Software Engineer in Test") and not f("Software Development Engineer III DevOps") and not f("Software Engineer II")
    assert not f("Technical Operations Engineer")
