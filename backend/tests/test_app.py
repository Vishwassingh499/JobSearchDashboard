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


def test_posted_salary_parsing():
    from app import salary

    tiers = "For Bay Area based hires: Estimated annual salary of $138,000 - $190,000. For Portugal based hires: Estimated annual salary is between €66,000 - €91,000."
    assert salary.parse_posted(tiers, "Lisbon, Portugal")["currency"] == "EUR"
    first = salary.parse_posted(tiers, "Hybrid")
    assert (first["min"], first["max"], first["currency"]) == (138000, 190000, "USD") and "several" in first["note"]
    assert salary.parse_posted("Salary: $75k - $95k.", "")["max"] == 95000
    assert salary.parse_posted("Compensation range: $130-160k plus equity", "")["min"] == 130000
    assert salary.parse_posted("CTC: 18-25 LPA", "Bangalore") == {"min": 1_800_000, "max": 2_500_000, "currency": "INR", "period": "year", "source": "posted", "note": None}
    assert salary.parse_posted("Posted salary: $14 - $20/hour.", "")["period"] == "hour"
    # Volumes, revenue and headcount that look like ranges are not salaries.
    assert salary.parse_posted("Businesses processing $20M-$50M in annual payment volume; grew from $1B to $5B+; 10 - 20 engineers", "") is None


def test_salary_estimate_is_labelled_and_scaled():
    from app import salary

    entry = salary.estimate("Software Engineer, New Grad", "Bangalore", {ENTRY})
    senior = salary.estimate("Senior Software Engineer", "Bangalore", {SENIOR})
    analyst = salary.estimate("Business Analyst", "Bangalore", {ENTRY})
    assert entry["source"] == "estimate" and entry["currency"] == "INR" and "Not taken from the posting" in entry["note"]
    assert senior["min"] > entry["max"] and analyst["max"] < entry["max"]
    intern = salary.estimate("Software Engineer Intern", "Bangalore", {INTERN})
    assert intern["period"] == "month" and intern["min"] < 100_000
    assert salary.estimate("Software Engineer", "Berlin, Germany", {ENTRY})["currency"] == "USD"
    hybrid = salary.estimate("Senior Software Engineer", "Hybrid", {SENIOR})
    assert salary.region_of("Hybrid") == "UNKNOWN" and hybrid["min"] == 145_000 and "unstated location" in hybrid["note"]
    assert salary.region_of("Remote - Mexico") == "GLOBAL" and salary.region_of("Tel Aviv, Israel") == "OTHER"


def test_role_family_and_keyword_matching():
    from app.options import role_for_title, title_has

    assert role_for_title("Senior Software Engineer in Test") == "QA / Test Engineer (SDET)"
    assert role_for_title("Associate Product Manager") == "Product Manager (incl. APM)"
    assert role_for_title("JavaScript Developer") == "Any software development"  # "java" must not match "javascript"
    assert title_has("node.js developer", ["node"]) and title_has("sde1 backend", ["sde"]) and not title_has("rapid response", ["api"])


def test_jobs_list_includes_salary_and_prep_flow(monkeypatch):
    from app import ai, prep

    c = TestClient(app)
    posted = c.post("/api/jobs/manual", json={"company": "Acme", "title": "Associate Product Analyst", "url": "https://jobs.example/pa", "location": "Bangalore",
                                               "description": "Estimated annual salary of ₹14,00,000 - ₹20,00,000. SQL, Tableau, A/B testing, product analytics."}).json()["id"]
    twin = c.post("/api/jobs/manual", json={"company": "Acme", "title": "Associate Product Analyst", "url": "https://jobs.example/pa", "location": "Bangalore"})
    assert twin.status_code == 200 and twin.json()["id"] != posted  # two manual adds in the same second must not collide
    listed = {j["id"]: j for j in c.get("/api/jobs").json()}
    assert listed[posted]["salary"]["source"] == "posted" and listed[posted]["salary"]["min"] == 1_400_000

    builds = []
    real_build = prep.build
    monkeypatch.setattr(prep, "build", lambda *a, **k: (builds.append(1), real_build(*a, **k))[1])
    guide = c.post(f"/api/jobs/{posted}/prep").json()
    assert guide["family"] == "Product analyst" and guide["ai_used"] is False and guide["salary"]["source"] == "posted"
    assert {"SQL", "Tableau"} <= {f["topic"] for f in guide["focus_areas"]}
    assert len(guide["questions"]["technical"]) >= 8 and len(guide["study_plan"]) >= 5
    assert all(r["url"].startswith("https://") for r in guide["resources"] + guide["company_research"])
    assert c.post(f"/api/jobs/{posted}/prep").json()["generated_at"] == guide["generated_at"] and len(builds) == 1  # saved, not rebuilt
    c.post(f"/api/jobs/{posted}/prep?refresh=true")
    assert len(builds) == 2
    assert c.post("/api/jobs/999999/prep").status_code == 404

    # With an AI provider the questions/plan are replaced, but links stay curated; a bad answer falls back with a reason.
    answer = {"summary": "This role analyses product usage and needs strong SQL and experimentation skills for the growth team.",
              "technical_questions": [f"Question {i}" for i in range(8)], "role_questions": ["R1", "R2", "R3"], "behavioural_questions": ["B1", "B2", "B3", "B4"]}
    monkeypatch.setattr(ai, "available", lambda: True)
    monkeypatch.setattr(ai, "_ask", lambda *a, **k: answer)
    tailored = c.post(f"/api/jobs/{posted}/prep?refresh=true").json()
    assert tailored["ai_used"] is True and tailored["questions"]["technical"][0] == "Question 0" and tailored["resources"] == guide["resources"]
    monkeypatch.setattr(ai, "_ask", lambda *a, **k: {"summary": "x"})
    fallback = c.post(f"/api/jobs/{posted}/prep?refresh=true").json()
    assert fallback["ai_used"] is False and "could not be used" in fallback["ai_error"] and len(fallback["questions"]["technical"]) >= 8


def test_mts_and_sre_roles_and_levels():
    from app.options import ROLES

    assert "Site Reliability Engineer (SRE)" in ROLES and "Member of Technical Staff (MTS)" in ROLES
    level = lambda t, d="": sources.job_level(t, d)  # noqa: E731
    assert level("Member of Technical Staff") == {ENTRY, MID}  # "Technical Staff" is not "Staff" level
    assert level("MTS 2") == {MID} and level("Senior Member of Technical Staff") == {SENIOR} and level("Principal Member of Technical Staff") == {LEAD}
    assert level("Staff Software Engineer") == {LEAD} and level("SMTS Software Engineer") == {SENIOR}

    ok = lambda title, role, **kw: sources.passes_filters({"title": title, "location": "Bangalore", "description": ""}, role, "Bangalore", kw.get("levels", []), kw.get("custom", ""))  # noqa: E731
    assert ok("Site Reliability Engineer II", "Site Reliability Engineer (SRE)") and ok("SRE", "Site Reliability Engineer (SRE)")
    assert ok("Member of Technical Staff", "Member of Technical Staff (MTS)", levels=[ENTRY]) and not ok("Senior MTS", "Member of Technical Staff (MTS)", levels=[ENTRY])
    assert ok("SRE", "Any software development") and ok("Member of Technical Staff", "Any software development")
    assert not ok("Backend Engineer", "Site Reliability Engineer (SRE)")
    # Free-text title keywords replace the role choice.
    assert ok("Solutions Architect", "Backend Developer", custom="solutions architect, sre") and not ok("Backend Engineer", "Backend Developer", custom="sre")


def test_company_links_and_feed_parsing():
    from app import feeds

    p = feeds.parse_company_input
    assert p("https://boards.greenhouse.io/stripe/jobs/123") == [("greenhouse", "stripe")]
    assert p("https://job-boards.greenhouse.io/databricks") == [("greenhouse", "databricks")]
    assert p("https://boards.greenhouse.io/embed/job_board?for=okta") == [("greenhouse", "okta")]
    assert p("https://jobs.lever.co/paytm/abc-123") == [("lever", "paytm")]
    assert p("https://jobs.ashbyhq.com/sarvam") == [("ashby", "sarvam")]
    assert p("Sumo Logic") == [("greenhouse", "sumologic"), ("lever", "sumologic"), ("ashby", "sumologic")]
    assert p("https://example.com/careers") == [] and p("") == []
    assert feeds.salary_line(207000, 285000) == "Posted salary: USD 207,000 - 285,000 per year.\n" and feeds.salary_line(0, 0) == ""


def test_ashby_fetch_reads_posted_salary_and_remote():
    import asyncio

    from app import feeds, salary

    class Resp:
        status_code = 200

        def json(self):
            return {"jobs": [{"id": "a1", "title": "Software Engineer", "location": "Bengaluru", "secondaryLocations": [{"location": "Pune"}], "workplaceType": "Remote",
                              "descriptionPlain": "Build things with Python.", "jobUrl": "https://jobs.ashbyhq.com/acme/a1", "publishedAt": "2026-12-01",
                              "compensation": {"summaryComponents": [{"compensationType": "Salary", "interval": "1 YEAR", "currencyCode": "INR", "minValue": 2500000, "maxValue": 3500000},
                                                                      {"compensationType": "EquityCashValue", "interval": "1 YEAR", "currencyCode": "INR", "minValue": None, "maxValue": None}]}},
                             {"id": "a2", "title": "Hidden", "isListed": False}]}

    class Client:
        async def get(self, url, **kw):
            return Resp()

    jobs = asyncio.run(feeds.fetch_ashby(Client(), "acme"))
    assert len(jobs) == 1 and jobs[0]["company"] == "Acme" and jobs[0]["location"] == "Bengaluru; Pune (Remote)" and jobs[0]["source"] == "Ashby"
    posted = salary.for_job(jobs[0], {ENTRY})
    assert posted["source"] == "posted" and (posted["min"], posted["max"], posted["currency"]) == (2500000, 3500000, "INR")


def test_discover_merges_sources_and_removes_duplicates(monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager

    job = lambda src, i: {"source": src, "external_id": i, "company": "Acme", "title": "Backend Engineer", "location": "Bangalore", "url": "https://x", "description": "Python", "posted_at": ""}  # noqa: E731

    async def board(client, slug):
        return [job("Greenhouse", "1")]

    async def feed(client):
        return [job("RemoteOK", "9"), {**job("RemoteOK", "10"), "title": "Chef"}]

    @asynccontextmanager
    async def fake_client():
        yield None

    monkeypatch.setattr(sources, "make_client", fake_client)
    monkeypatch.setattr(sources, "ATS_FETCHERS", {"greenhouse": board})
    monkeypatch.setattr(sources, "FEED_FETCHERS", {"RemoteOK": feed})
    settings = {"role": "Backend Developer", "custom_title": "", "location": "Bangalore", "source": "All sources", "levels": [], "boards": {"greenhouse": ["acme", "acme2"]}}
    found, stats = asyncio.run(sources.discover(settings, None))
    assert [j["source"] for j in found] == ["Greenhouse"]  # same company/title/location from two boards and a non-matching "Chef" are dropped
    assert stats["by_source"] == {"Greenhouse": 2, "RemoteOK": 2} and stats["errors"] == []


def test_add_and_remove_company_boards(monkeypatch):
    from app import feeds

    c = TestClient(app)

    async def fake_probe(client, ats, slug):
        return 7 if (ats, slug) in {("greenhouse", "acme"), ("lever", "acme")} else 0

    monkeypatch.setattr(feeds, "probe_board", fake_probe)
    added = c.post("/api/sources/add", json={"text": "Acme"}).json()
    assert {(a["board"], a["slug"]) for a in added["added"]} == {("Greenhouse", "acme"), ("Lever", "acme")}
    assert "acme" in c.get("/api/sources").json()["boards"]["greenhouse"] and "okta" in c.get("/api/sources").json()["boards"]["greenhouse"]
    assert c.post("/api/sources/add", json={"text": "https://example.com/careers"}).status_code == 400
    assert c.post("/api/sources/add", json={"text": "nosuchcompany"}).status_code == 404
    c.post("/api/sources/add", json={"text": "https://jobs.lever.co/acme"})  # adding twice must not duplicate
    assert c.get("/api/sources").json()["boards"]["lever"].count("acme") == 1
    c.delete("/api/sources/greenhouse/acme")
    c.delete("/api/sources/lever/acme")
    boards = c.get("/api/sources").json()["boards"]
    assert "acme" not in boards["greenhouse"] and "acme" not in boards["lever"] and "paytm" in boards["lever"]
