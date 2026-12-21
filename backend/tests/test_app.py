import asyncio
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


def _formatted_docx() -> bytes:
    import io

    from docx import Document
    from docx.shared import Pt, RGBColor

    d = Document()
    p = d.add_paragraph(); r = p.add_run("Jane Doe"); r.bold = True; r.font.size = Pt(22)
    d.add_paragraph().add_run("jane@example.com | github.com/jane")
    p = d.add_paragraph(); r = p.add_run("TECHNICAL SKILLS"); r.bold = True; r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    p = d.add_paragraph(); r = p.add_run("Languages: "); r.bold = True; p.add_run("Python, JavaScript, SQL, Docker, Git, React, Node.js, PostgreSQL")
    p = d.add_paragraph(style="List Bullet"); p.add_run("Built REST APIs in "); r = p.add_run("Python"); r.bold = True; p.add_run(" serving 20k requests a day, cutting latency by 30%.")
    p = d.add_paragraph(); p.add_run("Acme Technologies"); p.add_run("\tJun 2025 - Dec 2025")
    d.add_paragraph("Education: B.Tech in Computer Science, Example Institute of Technology, 2025, CGPA 8.4 out of 10.")
    buf = io.BytesIO(); d.save(buf)
    return buf.getvalue()


def test_docx_line_edits_keep_every_bit_of_formatting():
    import io

    from docx import Document

    from app import docx_edit

    data = _formatted_docx()
    us = docx_edit.units(docx_edit.load(data))
    assert [u["editable"] for u in us] == [False, False, False, True, True, True, True]  # name, contact line and heading are locked
    out = docx_edit.apply_edits(data, [
        {"id": 3, "new": "Languages: Python, SQL, JavaScript, Docker, Git, React, Node.js, PostgreSQL", "accepted": True},
        {"id": 4, "new": "Built and documented REST APIs in Python serving 20k requests a day, cutting latency by 30%.", "accepted": True},
        {"id": 5, "new": "Acme Technologies, Bengaluru\tJun 2025 - Dec 2025", "accepted": True},
        {"id": 6, "new": "Education: B.Tech in CS", "accepted": False},  # rejected edits are not applied
    ])
    before, after = Document(io.BytesIO(data)), Document(io.BytesIO(out))
    assert len(before.paragraphs) == len(after.paragraphs)
    para = {p.text.split(":")[0].split(" ")[0]: p for p in after.paragraphs if p.text}
    assert para["Languages"].runs[0].text == "Languages: " and para["Languages"].runs[0].bold and "Python, SQL, JavaScript" in para["Languages"].text
    built = para["Built"]
    assert built.style.name == "List Bullet" and "documented" in built.text and [r.text for r in built.runs if r.bold] == ["Python"]
    assert "\t" in para["Acme"].text and "Bengaluru" in para["Acme"].text and para["Education"].text.startswith("Education: B.Tech in Computer Science")
    assert after.paragraphs[0].runs[0].font.size.pt == 22 and after.paragraphs[0].runs[0].bold
    assert str(after.paragraphs[2].runs[0].font.color.rgb) == "1F3A5F"


def test_vetting_blocks_edits_that_would_change_layout_or_invent_facts():
    from app import ai, docx_edit

    data = _formatted_docx()
    us = docx_edit.units(docx_edit.load(data))
    resume = "Python, JavaScript, SQL, Docker, Git, React. REST APIs serving 20k requests a day, latency cut by 30%."
    good = {"id": 4, "text": "Built and documented REST APIs in Python serving 20k requests a day, cutting latency by 30%.", "reason": "More specific"}
    kept, dropped = ai.vet_edits(us, [
        good,
        {"id": 3, "text": "Languages: Python, JavaScript, SQL, Docker, Kubernetes, Terraform, Git, React, Node.js, PostgreSQL"},  # skills not on the resume
        {"id": 4, "text": "Built REST APIs in Python serving 50k requests a day, cutting latency by 80%."},  # invented numbers
        {"id": 5, "text": "Acme Technologies " + "x" * 80 + "\tJun 2025 - Dec 2025"},  # far longer: would reflow the page
        {"id": 2, "text": "SKILLS"},  # heading is locked
        {"id": 99, "text": "nope"},
    ], resume)
    assert [e["id"] for e in kept] == [4] and kept[0]["section"] == "Technical Skills" and dropped == 5


def test_upload_docx_propose_accept_reject_and_download(monkeypatch):
    import io

    from docx import Document

    from app import ai

    c = TestClient(app)
    up = c.post("/api/resume", files={"file": ("Jane_Resume.docx", _formatted_docx(), "application/octet-stream")}).json()
    assert up["format_kind"] == "docx" and "formatting is kept" in up["format_note"] and "base_docx" not in up
    assert c.put("/api/resume", json={"text": "changed"}).status_code == 400  # text must stay in sync with the file

    job = c.post("/api/jobs/manual", json={"company": "Initech", "title": "Backend Engineer", "url": "https://jobs.example/b", "location": "Pune", "description": "Python, PostgreSQL, Docker, REST."}).json()["id"]
    monkeypatch.setattr(ai, "available", lambda: True)
    monkeypatch.setattr(ai, "_ask", lambda *a, **k: {
        "edits": [{"id": 4, "text": "Built and documented REST APIs in Python serving 20k requests a day, cutting latency by 30%.", "reason": "Highlights REST + Python"},
                  {"id": 3, "text": "Languages: Python, SQL, JavaScript, Docker, Git, React, Node.js, PostgreSQL, Kubernetes", "reason": "bad: adds Kubernetes"}],
        "suggestions": ["Learn Kubernetes basics"], "match_score": 82, "missing_skills": ["kubernetes"], "cover_note": "Hello Initech"})
    app_id = c.post(f"/api/applications/prepare/{job}").json()["id"]
    a = c.get(f"/api/applications/{app_id}").json()
    assert a["format_kind"] == "docx" and len(a["edits"]) == 1 and a["edits"][0]["old"].startswith("Built REST APIs") and a["suggestions"]["dropped_edits"] == 1
    assert a["edits"][0]["accepted"] is True

    def download():
        r = c.get(f"/api/applications/{app_id}/resume.docx")
        assert r.status_code == 200 and "Jane_Resume-Initech.docx" in r.headers["content-disposition"]
        return Document(io.BytesIO(r.content))

    doc = download()
    built = next(p for p in doc.paragraphs if p.text.startswith("Built"))
    assert "documented" in built.text and built.style.name == "List Bullet" and [r.text for r in built.runs if r.bold] == ["Python"]
    c.put(f"/api/applications/{app_id}", json={"edits": [{"id": 4, "accepted": False}]})
    assert next(p for p in download().paragraphs if p.text.startswith("Built")).text.startswith("Built REST APIs")  # rejected edit leaves the original line
    c.put(f"/api/applications/{app_id}", json={"edits": [{"id": 4, "accepted": True, "new": "Built reliable REST APIs in Python serving 20k requests a day, cutting latency by 30%."}]})
    assert "reliable" in next(p for p in download().paragraphs if p.text.startswith("Built")).text  # the user's own rewording is applied


def test_without_ai_a_formatted_resume_is_left_untouched(monkeypatch):
    import io

    from docx import Document

    from app import ai

    c = TestClient(app)
    c.post("/api/resume", files={"file": ("Jane_Resume.docx", _formatted_docx(), "application/octet-stream")})
    job = c.post("/api/jobs/manual", json={"company": "Hooli", "title": "Backend Engineer", "url": "https://jobs.example/h", "location": "Pune", "description": "Python, Kafka."}).json()["id"]
    monkeypatch.setattr(ai, "available", lambda: False)
    app_id = c.post(f"/api/applications/prepare/{job}").json()["id"]
    a = c.get(f"/api/applications/{app_id}").json()
    assert a["edits"] == [] and a["suggestions"]["ai_used"] is False
    original = Document(io.BytesIO(_formatted_docx()))
    sent = Document(io.BytesIO(c.get(f"/api/applications/{app_id}/resume.docx").content))
    assert [p.text for p in sent.paragraphs] == [p.text for p in original.paragraphs]


def test_pdf_is_converted_to_an_editable_word_file_with_formatting():
    import io

    import pytest

    fitz = pytest.importorskip("fitz")
    pytest.importorskip("pdf2docx")
    from docx import Document

    from app import docx_edit, resume as resume_io

    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((60, 70), "Jane Doe", fontsize=22, fontname="hebo")
    page.insert_text((60, 100), "jane@example.com | Bengaluru, India", fontsize=9, fontname="helv")
    page.insert_text((60, 140), "EXPERIENCE", fontsize=12, fontname="hebo")
    page.insert_text((60, 165), "Built REST APIs in Python serving 20k requests a day and cutting latency by 30 percent.", fontsize=10, fontname="helv")
    page.insert_text((60, 185), "Containerised three services with Docker and wrote CI pipelines for faster releases.", fontsize=10, fontname="helv")
    data = pdf.tobytes()

    base, kind, note = resume_io.prepare_base("resume.pdf", data)
    assert kind == "pdf" and base and "converted to Word" in note
    doc = docx_edit.load(base)
    us = docx_edit.units(doc)
    texts = [u["text"] for u in us]
    assert any("Built REST APIs" in t for t in texts) and any("Jane Doe" in t for t in texts)
    runs = [r for p in Document(io.BytesIO(base)).paragraphs for r in p.runs if r.text.strip()]
    assert any(r.font.size and round(r.font.size.pt) == 22 for r in runs)  # the 22pt name kept its size
    assert any(r.bold for r in runs)  # bold headings stay bold


def test_application_is_only_marked_applied_when_you_confirm_it():
    c = TestClient(app)
    job = c.post("/api/jobs/manual", json={"company": "Soylent", "title": "Backend Engineer", "url": "https://jobs.example/s", "location": "Pune", "description": "Python, SQL."}).json()["id"]
    app_id = c.post(f"/api/applications/prepare/{job}").json()["id"]

    opened = c.post(f"/api/applications/{app_id}/start").json()  # download the resume and open the company's page
    assert opened["apply_url"] == "https://jobs.example/s" and opened["resume_url"].endswith("/resume.docx")
    a = c.get(f"/api/applications/{app_id}").json()
    assert a["status"] == "draft" and a["applied_at"] is None and "opened" in [e["kind"] for e in a["events"]]  # opening the page is not applying

    c.post(f"/api/applications/{app_id}/approve", json={"note": "Ref APP-4821, email 'Thanks for applying'"})
    a = c.get(f"/api/applications/{app_id}").json()
    assert a["status"] == "applied" and a["applied_at"] and "APP-4821" in a["notes"]
    assert "confirmed" in a["events"][-1]["note"] and "APP-4821" in a["events"][-1]["note"]
    assert c.post(f"/api/applications/{app_id}/approve").status_code == 400 and c.post(f"/api/applications/{app_id}/start").status_code == 400


def test_import_job_details_from_a_pasted_link():
    import pytest

    from app import linkimport

    page = '''<html><head><title>Careers</title><script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"WebSite","name":"Acme"},
        {"@type":"JobPosting","title":"Site Reliability Engineer","hiringOrganization":{"@type":"Organization","name":"Acme Corp"},"jobLocationType":"TELECOMMUTE",
        "jobLocation":{"@type":"Place","address":{"addressLocality":"Bengaluru","addressCountry":{"name":"India"}}},
        "baseSalary":{"@type":"MonetaryAmount","currency":"INR","value":{"minValue":2400000,"maxValue":3600000,"unitText":"YEAR"}},
        "description":"<p>Run <b>Kubernetes</b> in production.</p><ul><li>Terraform</li></ul>"}]}</script></head></html>'''
    job = linkimport.parse_page(page, "https://acme.example/jobs/1")
    assert job["complete"] and job["title"] == "Site Reliability Engineer" and job["company"] == "Acme Corp" and job["location"] == "Remote - Bengaluru, India"
    assert "Posted salary: INR 2,400,000 - 3,600,000 per year" in job["description"] and "Kubernetes" in job["description"]
    partial = linkimport.parse_page('<head><title>Backend Dev | Foo</title><meta property="og:site_name" content="Foo"><meta name="description" content="Join us"></head>', "https://foo.example/x")
    assert not partial["complete"] and partial["company"] == "Foo" and partial["title"] == "Backend Dev | Foo"

    for bad in ("https://www.linkedin.com/jobs/view/123", "https://in.indeed.com/viewjob?jk=1", "https://www.naukri.com/job-listings-x", "http://localhost:8000/x", "http://192.168.1.5/job", "ftp://x.example/a", "not a link"):
        with pytest.raises(linkimport.LinkError):
            linkimport._check_url(bad)
    r = TestClient(app).post("/api/jobs/from-link", json={"url": "https://www.linkedin.com/jobs/view/123"})
    assert r.status_code == 422 and "doesn't allow automated reading" in r.json()["detail"]


def test_adzuna_results_link_out_and_never_pass_off_guesses_as_posted_pay():
    import asyncio

    from app import feeds, salary

    class Resp:
        status_code = 200

        def json(self):
            return {"count": 2, "results": [
                {"id": "1", "title": "**Backend** **Engineer**", "company": {"display_name": "Acme"}, "location": {"display_name": "Bengaluru, Karnataka"},
                 "description": "Build **Python** services", "redirect_url": "https://www.adzuna.in/land/ad/1", "created": "2026-12-01T00:00:00Z", "salary_min": 1800000, "salary_max": 2600000, "salary_is_predicted": "0"},
                {"id": "2", "title": "Java Developer", "company": {"display_name": "Globex"}, "location": {"display_name": "Pune"},
                 "description": "Java", "redirect_url": "https://www.adzuna.in/land/ad/2", "salary_min": 900000, "salary_max": 1200000, "salary_is_predicted": "1"}]}

    calls = []

    class Client:
        async def get(self, url, params=None, **kw):
            calls.append((url, params))
            return Resp()

    jobs = asyncio.run(feeds.fetch_adzuna(Client(), {"app_id": "a", "app_key": "k", "country": "in"}, "backend engineer", "bangalore", pages=1))
    assert calls[0][0].endswith("/jobs/in/search/1") and calls[0][1]["where"] == "bangalore" and calls[0][1]["what"] == "backend engineer"
    assert [j["title"] for j in jobs] == ["Backend Engineer", "Java Developer"] and jobs[0]["description"].endswith("Build Python services")
    assert jobs[0]["url"].startswith("https://www.adzuna.in/") and jobs[0]["source"] == "Adzuna"
    assert salary.for_job(jobs[0], {ENTRY})["source"] == "posted" and salary.for_job(jobs[1], {ENTRY})["source"] == "estimate"  # Adzuna's predicted salary is a guess


def test_connect_adzuna_with_free_keys_and_search_it(monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager

    from app import feeds, jobapis

    c = TestClient(app)
    assert c.get("/api/job-apis").json()["adzuna"]["connected"] is False

    async def fake_probe(client, creds):
        if creds["app_key"] != "good":
            raise feeds.AdzunaError("Adzuna rejected these keys. Check the App ID and App Key from your Adzuna account.")
        return 120

    monkeypatch.setattr(feeds, "probe_adzuna", fake_probe)
    bad = c.post("/api/job-apis/adzuna", json={"app_id": "id", "app_key": "nope", "country": "in"})
    assert bad.status_code == 400 and "rejected" in bad.json()["detail"] and not c.get("/api/job-apis").json()["adzuna"]["connected"]
    assert c.post("/api/job-apis/adzuna", json={"app_id": "id", "app_key": "good", "country": "xx"}).status_code == 400
    assert c.post("/api/job-apis/adzuna", json={"app_id": "id", "app_key": "good", "country": "in"}).status_code == 200
    assert c.get("/api/job-apis").json()["adzuna"] == {"connected": True, "country": "in"}
    assert oct(jobapis._path().stat().st_mode & 0o777) == "0o600"

    seen = []

    async def fake_adzuna(client, creds, what, where, pages=3):
        seen.append((what, where))
        return [{"source": "Adzuna", "external_id": "9", "company": "Acme", "title": "Site Reliability Engineer", "location": "Bengaluru", "url": "https://www.adzuna.in/land/ad/9", "description": "", "posted_at": ""}]

    @asynccontextmanager
    async def fake_client():
        yield None

    monkeypatch.setattr(sources, "fetch_adzuna", fake_adzuna)
    monkeypatch.setattr(sources, "make_client", fake_client)
    monkeypatch.setattr(sources, "ATS_FETCHERS", {})
    monkeypatch.setattr(sources, "FEED_FETCHERS", {})
    settings = {"role": "Site Reliability Engineer (SRE)", "custom_title": "", "location": "Bangalore", "source": "All sources", "levels": [], "boards": {}}
    found, stats = asyncio.run(sources.discover(settings, None))
    assert seen == [("site reliability engineer", "bangalore")] and found[0]["url"].startswith("https://www.adzuna.in/") and stats["by_source"] == {"Adzuna": 1}
    asyncio.run(sources.discover({**settings, "custom_title": "sre, mts", "location": "Remote"}, None))
    assert seen[1:] == [("sre remote", ""), ("mts remote", "")]  # one search per keyword; "remote" has no city

    c.delete("/api/job-apis/adzuna")
    assert c.get("/api/job-apis").json()["adzuna"]["connected"] is False
    _, stats = asyncio.run(sources.discover({**settings, "source": "Adzuna"}, None))
    assert "not connected" in stats["errors"][0]


def test_track_a_job_you_applied_to_yourself():
    c = TestClient(app)
    job = c.post("/api/jobs/manual", json={"company": "Umbrella", "title": "SRE", "url": "https://www.naukri.com/job/123", "location": "Bangalore", "description": "Kubernetes"}).json()["id"]
    app_id = c.post(f"/api/applications/track/{job}", json={"note": "Naukri ref 9981"}).json()["id"]
    a = c.get(f"/api/applications/{app_id}").json()
    assert a["status"] == "applied" and a["applied_at"] and a["suggestions"]["tracked_only"] and "9981" in a["notes"] and a["url"].endswith("/job/123")
    assert "yourself" in a["events"][-1]["note"] and c.get(f"/api/applications/{app_id}/resume.docx").status_code == 200
    assert c.post(f"/api/applications/track/{job}").status_code == 400 and c.post("/api/applications/track/999999").status_code == 404


# ---------- apply for me ----------
FORM = """<html><body><form>
<label for=n>Full name *</label><input id=n required>
<label for=e>Email *</label><input id=e type=email required>
<label for=p>Phone *</label><input id=p required>
<label for=r>Resume/CV *</label><input id=r type=file required>
<label for=l>LinkedIn URL</label><input id=l>
<label for=s>Expected CTC? *</label><textarea id=s required></textarea>
<fieldset><legend>Are you authorized to work in India? *</legend>
<label><input type=radio name=w required> Yes</label><label><input type=radio name=w> No</label></fieldset>
<label for=g>Gender</label><select id=g><option value="">Select</option><option>Male</option><option>Decline to self-identify</option></select>
%s
<button type=button onclick="document.body.innerHTML='<h1>Thank you for applying</h1>'">Submit application</button>
</form></body></html>"""
UNKNOWN = '<label for=o>Do you have experience with COBOL? *</label><input id=o required>'
CONSENT = '<label><input type=checkbox id=c required> I agree to the privacy policy *</label>'


def _chrome_or_skip(monkeypatch):
    import pytest
    from app import autoapply
    pytest.importorskip("playwright")
    monkeypatch.setattr(autoapply, "HEADLESS", True)
    return autoapply


def _profile(autoapply, **kw):
    return {**autoapply.PROFILE_DEFAULTS, "first_name": "Jane", "last_name": "Doe", "email": "jane@example.com", "phone": "+91 98765 43210",
            "linkedin": "https://linkedin.com/in/jane", "expected_ctc": "12 LPA", "work_authorized": "Yes", "eeo_decline": True, **kw}


def test_apply_profile_answers_only_what_the_user_saved():
    from app import autoapply, feeds
    p = _profile(autoapply, answers=[{"match": "cobol", "answer": "3 years"}])
    assert autoapply.answer_for("First Name *", p) == ("Jane", "text") and autoapply.answer_for("Full name", p) == ("Jane Doe", "text")
    assert autoapply.answer_for("Are you legally authorized to work in India?", p) == ("Yes", "yesno")
    assert autoapply.answer_for("Do you have COBOL experience?", p) == ("3 years", "text")
    assert autoapply.answer_for("Will you require visa sponsorship?", p) == (None, "none")  # not saved -> never guessed
    assert autoapply.answer_for("Gender", p)[1] == "decline" and autoapply.answer_for("Gender", {**p, "eeo_decline": False}) == (None, "none")
    assert autoapply.answer_for("Why do you want to work here?", p) == (None, "none")
    assert autoapply.pick_option(["Select", "Yes, I am", "No"], "Yes", "yesno") == 1
    assert autoapply.pick_option(["Male", "I prefer not to say"], "", "decline") == 1
    assert autoapply.missing_profile({**p, "phone": ""}) == ["phone"]
    assert feeds.detect_apply_target("https://jobs.lever.co/acme/864ac315-d7c5-4cd5-ab44-0e33d08f48f1") == ("lever", "https://jobs.lever.co/acme/864ac315-d7c5-4cd5-ab44-0e33d08f48f1/apply")
    assert feeds.detect_apply_target("https://boards.greenhouse.io/acme/jobs/12345")[0] == "greenhouse"
    assert feeds.detect_apply_target("https://www.naukri.com/job/1") == (None, None)


def test_form_filling_never_ticks_consent_and_leaves_unknown_questions(monkeypatch, tmp_path):
    from playwright.async_api import async_playwright
    autoapply = _chrome_or_skip(monkeypatch)
    page_file = tmp_path / "form.html"
    page_file.write_text(FORM % (UNKNOWN + CONSENT))
    resume = tmp_path / "resume.docx"
    resume.write_bytes(b"x")

    async def go():
        async with async_playwright() as p:
            browser = await p.chromium.launch(channel="chrome", headless=True)
            page = await browser.new_page()
            await page.goto(page_file.as_uri())
            result = await autoapply.fill_form(page, _profile(autoapply), str(resume), "")
            out = {
                "values": [await page.input_value(f"#{i}") for i in ("n", "e", "p", "l", "s", "g")],
                "radio": await page.locator("input[name=w]").first.is_checked(),
                "consent": await page.locator("#c").is_checked(),
                "file": await page.evaluate("document.querySelector('#r').files.length"),
            }
            await browser.close()
            return result, out
    result, out = asyncio.run(go())
    assert out["values"] == ["Jane Doe", "jane@example.com", "+91 98765 43210", "https://linkedin.com/in/jane", "12 LPA", "Decline to self-identify"]
    assert out["radio"] and out["file"] == 1
    assert out["consent"] is False  # legal/consent boxes are only ever ticked by the user
    assert any("COBOL" in n for n in result["needs"]) and any("privacy policy" in n for n in result["needs"]) and not any("Resume" in n for n in result["needs"])


class _Recorder:
    def __init__(self):
        self.states, self.confirmed = [], []


def _recorder(autoapply):
    rec = _Recorder()
    return type("H", (autoapply.Hooks,), {"state": lambda s, i, st, m: rec.states.append(st), "confirmed": lambda s, i, m, shot: rec.confirmed.append((i, m, shot))})(), rec


def test_auto_submit_only_when_everything_is_answered(monkeypatch, tmp_path):
    autoapply = _chrome_or_skip(monkeypatch)
    resume = tmp_path / "resume.docx"
    resume.write_bytes(b"x")
    complete, partial = tmp_path / "complete.html", tmp_path / "partial.html"
    complete.write_text(FORM % "")
    partial.write_text(FORM % (UNKNOWN + CONSENT))

    async def go():
        hooks, done = _recorder(autoapply)
        await autoapply.run(1, complete.as_uri(), _profile(autoapply), str(resume), "", True, str(tmp_path / "shot.png"), hooks)
        hooks2, held = _recorder(autoapply)
        autoapply.start(2, partial.as_uri(), _profile(autoapply), None, "", True, str(tmp_path / "shot2.png"), hooks2)
        for _ in range(60):
            await asyncio.sleep(0.5)
            if autoapply.RUNS[2]["state"] == "ready_for_you":
                break
        state_before_stop = dict(autoapply.get_state(2))
        autoapply.stop(2)
        await asyncio.sleep(1)
        return done, state_before_stop, held, autoapply.get_state(2)

    done, before, held, after = asyncio.run(go())
    assert done.confirmed and "Thank you for applying" in done.confirmed[0][1] and (tmp_path / "shot.png").exists() and autoapply.get_state(1)["state"] == "confirmed"
    assert before["state"] == "ready_for_you" and any("COBOL" in n for n in before["needs"]) and "privacy" in " ".join(before["needs"])
    assert not held.confirmed and after["state"] == "stopped"  # nothing was submitted for an incomplete form


def test_auto_apply_endpoint_guards_and_hands_off_to_the_runner(monkeypatch):
    from app import autoapply, main
    c = TestClient(app)
    lever = "https://jobs.lever.co/acme/864ac315-d7c5-4cd5-ab44-0e33d08f48f1"
    job = c.post("/api/jobs/manual", json={"company": "Acme", "title": "SRE", "url": lever, "location": "Bangalore", "description": "Kubernetes"}).json()["id"]
    other = c.post("/api/jobs/manual", json={"company": "Initech", "title": "SRE", "url": "https://www.naukri.com/job/77", "location": "Bangalore", "description": ""}).json()["id"]
    app_id = c.post(f"/api/applications/prepare/{job}").json()["id"]
    other_app = c.post(f"/api/applications/prepare/{other}").json()["id"]
    assert c.get(f"/api/applications/{app_id}").json()["can_auto_apply"] is True and c.get(f"/api/applications/{other_app}").json()["can_auto_apply"] is False
    assert c.post(f"/api/applications/{other_app}/auto-apply").status_code == 400  # unsupported site
    r = c.post(f"/api/applications/{app_id}/auto-apply")
    assert r.status_code == 400 and "first_name" in r.json()["detail"]  # no profile yet

    saved = c.put("/api/apply-profile", json={"first_name": "Jane", "last_name": "Doe", "email": "jane@example.com", "phone": "123", "bogus": 1,
                                              "answers": [{"match": "cobol", "answer": "3y"}, {"match": "", "answer": "x"}]}).json()
    assert saved["profile"]["first_name"] == "Jane" and "bogus" not in saved["profile"] and saved["profile"]["answers"] == [{"match": "cobol", "answer": "3y"}]
    assert "apply_profile" not in c.get("/api/settings").json()

    calls = []
    monkeypatch.setattr(autoapply, "start", lambda *a: calls.append(a) or {"state": "starting"})
    assert c.post(f"/api/applications/{app_id}/auto-apply", json={"submit": True}).json()["state"] == "starting"
    _, url, profile, resume_path, _, submit, _, _ = calls[0]
    assert url.endswith("/apply") and profile["email"] == "jane@example.com" and submit is True and resume_path.endswith(".docx") and os.path.exists(resume_path)
    os.remove(resume_path)
    assert "auto_started" in [e["kind"] for e in c.get(f"/api/applications/{app_id}").json()["events"]]

    monkeypatch.setattr(main, "AUTO_APPLY_DAILY_CAP", 1)
    assert c.post(f"/api/applications/{app_id}/auto-apply").status_code == 429
    assert c.get(f"/api/applications/{app_id}/auto-apply").json()["state"] in ("idle", "starting")


def test_ai_connect_falls_back_when_the_chosen_model_is_not_available(monkeypatch):
    import pytest
    from app import ai
    gemini = ["gemini-1.5-flash", "gemini-2.0-flash", "gemini-2.5-flash-preview-05-20", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro", "gemma-3-27b-it"]
    assert ai.ranked("gemini", gemini)[:3] == ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]  # newest stable Flash first, previews last
    assert ai.ranked("openrouter", ["a/zzz:free", "meta-llama/llama-3.3-70b-instruct:free"])[0].startswith("meta-llama/llama-3.3")

    tried = []

    def fake_chat(cfg, system, user, max_tokens):
        tried.append(cfg["model"])
        if cfg["model"] != "gemini-2.5-flash":
            raise ai.AIError("not found", 404)
        return "ok"

    monkeypatch.setattr(ai, "_chat", fake_chat)
    monkeypatch.setattr(ai, "list_models", lambda *a: {"models": gemini})
    try:
        ai.connect("gemini", "key", "gemini-1.5-flash", "")
        assert tried == ["gemini-1.5-flash", "gemini-2.5-flash"] and ai.describe()["ai_model"] == "gemini-2.5-flash"
        monkeypatch.setattr(ai, "_chat", lambda *a: (_ for _ in ()).throw(ai.AIError("nope", 404)))
        with pytest.raises(ai.AIError):
            ai.connect("gemini", "key", "gemini-1.5-flash", "")
        monkeypatch.setattr(ai, "_chat", lambda *a: (_ for _ in ()).throw(ai.AIError("bad key", 401)))
        with pytest.raises(ai.AIError, match="bad key"):
            ai.connect("gemini", "key", "gemini-2.5-flash", "")  # other errors are not retried
    finally:
        ai.disconnect()


def test_google_jobs_and_jsearch_listings_from_licensed_apis(monkeypatch):
    import httpx
    import pytest
    from contextlib import asynccontextmanager

    from app import feeds, jobapis

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.host == "serpapi.com" and request.url.path == "/account.json":
            return httpx.Response(200, json={"total_searches_left": 87}) if request.url.params["api_key"] == "good" else httpx.Response(401, json={"error": "Invalid API key"})
        if request.url.host == "serpapi.com":
            if request.url.params.get("next_page_token"):
                return httpx.Response(200, json={"jobs_results": [{"title": "QA Engineer", "company_name": "Initech", "location": "Pune", "via": "via Naukri", "job_id": "b2", "apply_options": []}]})
            return httpx.Response(200, json={"jobs_results": [{
                "title": "SRE", "company_name": "Acme", "location": "Bengaluru, Karnataka", "via": "via LinkedIn", "job_id": "a1", "description": "Run Kubernetes.",
                "detected_extensions": {"salary": "₹12–18 LPA"}, "apply_options": [{"title": "LinkedIn", "link": "https://www.linkedin.com/jobs/view/1"}, {"title": "Indeed", "link": "https://in.indeed.com/viewjob?jk=1"}],
            }], "serpapi_pagination": {"next_page_token": "tok"}})
        if request.headers["x-api-key"] != "good":
            return httpx.Response(401, json={"message": "Unauthorized"})
        return httpx.Response(200, json={"status": "OK", "data": [{
            "job_id": "j1", "employer_name": "Globex", "job_title": "Backend Engineer", "job_city": "Bengaluru", "job_state": "KA", "job_country": "IN", "job_publisher": "Glassdoor",
            "job_apply_link": "https://www.glassdoor.co.in/job/1", "job_description": "Python", "job_min_salary": 1500000, "job_max_salary": 2500000, "job_salary_currency": "INR",
            "job_salary_period": "YEAR", "job_posted_at_datetime_utc": "2026-12-01T00:00:00.000Z", "job_is_remote": False}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    google = asyncio.run(feeds.fetch_serpapi(client, "good", "sre", "Bengaluru, Karnataka, India"))
    assert [j["title"] for j in google] == ["SRE", "QA Engineer"] and len(calls) == 2  # followed the next-page token once
    assert google[0]["source"] == "Google Jobs" and google[0]["via"] == "LinkedIn" and google[0]["url"] == "https://www.linkedin.com/jobs/view/1" and "₹12–18 LPA" in google[0]["description"]
    assert google[1]["via"] == "Naukri" and google[1]["url"] == ""  # no apply link given -> nothing made up
    js = asyncio.run(feeds.fetch_jsearch(client, "good", "backend engineer in Bengaluru"))
    assert js[0]["via"] == "Glassdoor" and js[0]["location"] == "Bengaluru, KA, IN" and "Posted salary: INR 1,500,000 - 2,500,000 per year" in js[0]["description"]
    assert asyncio.run(feeds.probe_serpapi(client, "good")) == 87
    with pytest.raises(feeds.JobApiError, match="rejected"):
        asyncio.run(feeds.probe_serpapi(client, "bad"))
    with pytest.raises(feeds.JobApiError, match="rejected"):
        asyncio.run(feeds.fetch_jsearch(client, "bad", "x"))

    # connect / disconnect through the API
    @asynccontextmanager
    async def fake_client():
        yield client

    monkeypatch.setattr(feeds, "make_client", fake_client)
    c = TestClient(app)
    assert c.get("/api/job-apis").json()["serpapi"]["connected"] is False
    assert c.post("/api/job-apis/key/serpapi", json={"api_key": "bad"}).status_code == 400 and c.post("/api/job-apis/key/nope", json={"api_key": "x"}).status_code == 404
    assert c.post("/api/job-apis/key/serpapi", json={"api_key": "good"}).json() == {"connected": True, "searches_left": 87}
    assert c.post("/api/job-apis/key/jsearch", json={"api_key": "good"}).json()["connected"] is True
    assert "Google Jobs" in c.get("/api/options").json()["sources"] and "JSearch" in c.get("/api/options").json()["sources"]

    # search uses them (two terms at most) and only when connected
    from app import sources
    seen = []

    async def fake_serp(cl, key, query, place, pages=2):
        seen.append(("serp", key, query, place))
        return [{"source": "Google Jobs", "via": "LinkedIn", "external_id": "z", "company": "Acme", "title": "SRE Engineer", "location": "Bengaluru", "url": "u", "description": "", "posted_at": ""}]

    async def fake_js(cl, key, query, country="in", pages=2):
        seen.append(("js", key, query))
        return []

    monkeypatch.setattr(sources, "fetch_serpapi", fake_serp)
    monkeypatch.setattr(sources, "fetch_jsearch", fake_js)
    monkeypatch.setattr(sources, "make_client", fake_client)
    monkeypatch.setattr(sources, "ATS_FETCHERS", {})
    monkeypatch.setattr(sources, "FEED_FETCHERS", {})
    settings = {"role": "Site Reliability Engineer (SRE)", "custom_title": "sre, mts, devops", "location": "Bangalore", "source": "All sources", "levels": [], "boards": {}}
    found, stats = asyncio.run(sources.discover(settings, None))
    assert [s[2] for s in seen if s[0] == "serp"] == ["sre", "mts"] and [s[2] for s in seen if s[0] == "js"] == ["sre in Bengaluru, Karnataka, India", "mts in Bengaluru, Karnataka, India"]
    assert found[0]["via"] == "LinkedIn" and stats["by_source"]["Google Jobs"] == 2

    c.delete("/api/job-apis/key/serpapi")
    c.delete("/api/job-apis/key/jsearch")
    seen.clear()
    _, stats = asyncio.run(sources.discover({**settings, "source": "JSearch"}, None))
    assert not seen and "not connected" in stats["errors"][0]
