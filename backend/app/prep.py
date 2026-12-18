"""Builds the interview-preparation guide for one job.

The guide is always generated from the curated question banks and link-checked resources in knowledge.py, personalised with the
posting's skills and the candidate's resume. If an AI provider is connected, it additionally tailors the questions, plan and summary.
"""
import re
from datetime import datetime, timezone
from urllib.parse import quote_plus

from . import ai, knowledge as kb, matching
from .options import LEVELS, role_for_title

INTERN, ENTRY, MID, SENIOR, LEAD = LEVELS

LEVEL_NOTE = {
    INTERN: "For internships, interviewers care about fundamentals, curiosity and how quickly you learn.",
    ENTRY: "At entry level, expect strong emphasis on fundamentals, problem solving and the projects on your resume.",
    MID: "At mid level, expect fundamentals plus design, ownership and how you work with a team.",
    SENIOR: "At senior level, expect system design, trade-offs, mentoring and evidence of impact.",
    LEAD: "At lead or staff level, expect architecture, cross-team influence and strategy.",
}
LEVEL_NAME = {INTERN: "intern", ENTRY: "entry-level", MID: "mid-level", SENIOR: "senior", LEAD: "lead/staff"}

EXTRA_BEHAVIOURAL = {
    MID: ["Describe a feature you owned from design to production. What would you do differently?"],
    SENIOR: ["Describe an architecture decision you drove: the options, the trade-offs and the outcome.", "How do you mentor teammates and raise the quality bar?"],
    LEAD: ["Tell me about a time you influenced a decision across teams without formal authority.", "How do you set technical direction and handle disagreement?"],
}


def _google(query: str) -> str:
    return "https://www.google.com/search?q=" + quote_plus(query)


_PRETTY = {
    "rest": "REST", "sql": "SQL", "aws": "AWS", "gcp": "GCP", "ci/cd": "CI/CD", "oop": "OOP", "nlp": "NLP", "llm": "LLM", "html": "HTML", "css": "CSS",
    "sdlc": "SDLC", "uml": "UML", "grpc": "gRPC", "graphql": "GraphQL", "javascript": "JavaScript", "typescript": "TypeScript", "node.js": "Node.js",
    "next.js": "Next.js", "react native": "React Native", "postgresql": "PostgreSQL", "mysql": "MySQL", "mongodb": "MongoDB", "nosql": "NoSQL",
    "dynamodb": "DynamoDB", "fastapi": "FastAPI", "nestjs": "NestJS", "github actions": "GitHub Actions", "power bi": "Power BI", "a/b testing": "A/B testing",
    "tdd": "TDD", "bdd": "BDD", "etl": "ETL", "ios": "iOS", "swiftui": "SwiftUI", "tensorflow": "TensorFlow", "pytorch": "PyTorch", "numpy": "NumPy",
    "sas": "SAS", "vba": "VBA", "rabbitmq": "RabbitMQ", "c++": "C++", "c#": "C#", ".net": ".NET", "asp.net": "ASP.NET", "jquery": "jQuery",
    "junit": "JUnit", "testng": "TestNG", "pytest": "pytest", "api testing": "API testing", "jira": "Jira", "kubernetes": "Kubernetes",
}


def pretty(skill: str) -> str:
    return _PRETTY.get(skill, skill[:1].upper() + skill[1:])


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for i in items:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


# ---- study plans ---------------------------------------------------------------------------------------------------
def _tail(company: str) -> list[dict]:
    return [
        {"when": "Day 13", "focus": "Your stories", "tasks": ["Prepare 5 STAR stories: a project you owned, a hard problem, a conflict, a failure and an initiative.", "Rehearse your 2-minute introduction and your project walkthroughs."]},
        {"when": "Day 14", "focus": "Mock interview and logistics", "tasks": ["Do a timed mock interview with a friend or a recording and review mistakes.", f"Write 3-4 questions to ask {company}; check your video and internet setup for online rounds."]},
    ]


def _step(when: str, focus: str, *tasks: str) -> dict:
    return {"when": when, "focus": focus, "tasks": list(tasks)}


def build_plan(family: str, level: str, skills: list[str], company: str) -> list[dict]:
    s = ", ".join(skills[:4]) or "the main skills in the posting"
    decode = _step("Days 1-2", "Decode the role", "Mark every skill and tool in the posting against your resume and list the gaps.", f"Use {company}'s product and read its engineering or product blog.")
    if family in kb.DEV_FAMILIES:
        if level in (SENIOR, LEAD):
            return [decode,
                    _step("Days 3-8", "System design deep dives", "One full design a day (feed, chat, rate limiter, payments, search): requirements, capacity, data model, APIs, scaling, failure modes.", "Practise explaining trade-offs and what you would measure."),
                    _step("Days 9-10", f"Depth in {s}", "Prepare internals-level answers and production war stories for each key technology."),
                    _step("Days 11-12", "Leadership and impact", "Prepare stories on mentoring, cross-team influence, technical direction, incidents and measurable impact."),
                    _step("Day 13", "Coding refresher", "Two to three medium problems to stay sharp; practise narrating while coding."),
                    _tail(company)[1]]
        if level == MID:
            return [decode,
                    _step("Days 3-6", "Data structures and algorithms", "Arrays and hash maps, two pointers, sliding window, trees, graphs, basic dynamic programming.", "Aim for 2-3 medium problems a day and state the complexity every time."),
                    _step("Days 7-9", "Design", "Low-level design: model a parking lot, a rate limiter or an elevator with classes and patterns.", "System design basics: caching, queues, databases, scaling a service."),
                    _step("Days 10-11", f"Depth in {s}", "Review internals, trade-offs and gotchas for each technology and prepare examples from your work."),
                    _step("Days 12-13", "Ownership stories", "Prepare stories about features you owned, incidents you handled and how you worked with others.", "Rehearse your project walkthroughs."),
                    _tail(company)[1]]
        return [decode,
                _step("Days 3-7", "Data structures and algorithms", "Arrays, strings, hash maps, two pointers, sliding window (days 3-4); linked lists, stacks, queues, binary search (day 5); trees, BFS/DFS, recursion (days 6-7).", "Solve 2-3 problems a day and say the time and space complexity out loud."),
                _step("Days 8-10", f"Skills from the posting: {s}", "Build or extend a small project using them and write down 2-3 interview-style explanations for each.", "Re-read every project on your resume and be able to justify each decision."),
                _step("Days 11-12", "CS fundamentals", "OOP and design basics, SQL and indexes, how the web works (HTTP, DNS, browsers), processes vs threads."),
                *_tail(company)]
    plans = {
        "qa": [decode,
               _step("Days 3-5", "Testing fundamentals", "Test design techniques: equivalence partitioning, boundary values, decision tables, state transitions.", "Bug reports, severity vs priority, the test pyramid, SDLC and STLC."),
               _step("Days 6-9", f"Automation ({s})", "Automate a login and checkout flow with the page-object pattern and handle waits and flaky tests.", "Run the tests in a CI pipeline."),
               _step("Days 10-11", "API testing and SQL", "Postman collections with assertions, auth and negative tests.", "SQL joins and aggregates to verify data."),
               _step("Day 12", "Coding basics", "Strings, arrays, loops and collections in your automation language."),
               *_tail(company)],
        "data_analyst": [decode,
                         _step("Days 3-6", "SQL", "Window functions, CTEs, joins, aggregation: 3 problems a day.", "Explain every query in plain language."),
                         _step("Days 7-8", f"Tools ({s})", "Build one dashboard and one pivot-table analysis from a public dataset."),
                         _step("Days 9-10", "Statistics and metric investigation", "Mean vs median, distributions, p-values and confidence intervals.", "Practise the 'KPI dropped' framework: check data, segment, find causes, recommend."),
                         _step("Days 11-12", "Case study", "Analyse a dataset end to end and present three insights in one page.", "Practise explaining them to a non-technical manager."),
                         *_tail(company)],
        "product_analyst": [decode,
                            _step("Days 3-5", "SQL for product metrics", "DAU/WAU/MAU, retention, funnels, cohort queries: 3 problems a day."),
                            _step("Days 6-8", "Metrics and experimentation", "North-star and input metrics, guardrails; A/B test design, sample size, SRM and peeking."),
                            _step("Days 9-11", "Product sense", f"Teardown {company}'s product: users, value, metrics, and what you would test.", "Practise diagnosing a funnel drop out loud."),
                            _step("Day 12", "Case practice", f"Define success metrics for a feature of {company} and design its experiment."),
                            *_tail(company)],
        "business_analyst": [decode,
                             _step("Days 3-4", "BA fundamentals", "SDLC, requirement types, BRD/FRD/SRS, stakeholder analysis, MoSCoW prioritisation."),
                             _step("Days 5-7", "User stories and acceptance criteria", "Write 10 user stories with acceptance criteria for features of products you use.", "Practise elicitation questions."),
                             _step("Days 8-9", "Process mapping, SQL and Excel", "Draw as-is and to-be flows; do 10-15 SQL queries; pivot tables."),
                             _step("Days 10-12", f"Agile, UAT and tools ({s})", "Scrum roles and ceremonies, backlog refinement, UAT planning, Jira/Confluence basics.", "Prepare a scope-creep story."),
                             *_tail(company)],
        "pm": [decode,
               _step("Days 3-6", "Product sense", "One product design and one improvement question a day with a fixed framework: users, pain points, solutions, trade-offs, metrics."),
               _step("Days 7-9", "Metrics and execution", "Define success metrics, diagnose a drop, prioritise with RICE or MoSCoW and write a short PRD."),
               _step("Day 10", "Technical basics", "How APIs, databases and deployments work at a level you can discuss with engineers."),
               _step("Days 11-12", "Strategy and estimation", f"Competitor and market analysis for {company}; two estimation questions."),
               *_tail(company)],
        "design": [decode,
                   _step("Days 3-6", "Portfolio", "Rewrite 2-3 case studies: problem, your role, process, decisions, outcome and what you would change."),
                   _step("Days 7-10", "Design challenges", "Two timed challenges (60 minutes each); present your reasoning aloud."),
                   _step("Days 11-12", "Critique, accessibility and systems", f"Critique {company}'s product; revise accessibility basics (contrast, focus order); review design-system concepts."),
                   *_tail(company)],
        "solutions": [decode,
                      _step("Days 3-6", "APIs and HTTP debugging", "Reproduce and diagnose API errors in Postman and curl; study status codes, auth, webhooks and OAuth."),
                      _step("Days 7-8", "SQL and logs", "10 support-style SQL queries; practise finding a root cause from logs."),
                      _step("Days 9-12", "Customer scenarios and demos", f"Rehearse a 5-minute demo of {company}'s product, an angry-customer role-play and a prioritisation scenario."),
                      *_tail(company)],
        "tpm": [decode,
                _step("Days 3-5", "Program planning", "Practise breaking a launch into milestones, dependencies, owners and risks; write a one-page plan.", "Review estimation under uncertainty and how to set a realistic critical path."),
                _step("Days 6-8", "Technical fluency", f"Review system basics (APIs, databases, deployments, reliability) and the technologies in the posting ({s}) well enough to ask good questions.", "Practise explaining a system to an executive and to an engineer."),
                _step("Days 9-11", "Execution and risk", "Prepare stories on missed deadlines, escalations, scope cuts and cross-team conflicts.", "Learn the metrics used to report program health."),
                _step("Day 12", "Agile delivery", "Scrum, Kanban, retrospectives and post-mortems: run one on a past project."),
                *_tail(company)],
    }
    return plans.get(family) or plans["qa"]


# ---- the guide -----------------------------------------------------------------------------------------------------
def build(job: dict, resume_text: str | None, levels: set[str]) -> dict:
    title, company = job["title"], job["company"]
    role = role_for_title(title)
    family = kb.ROLE_TO_FAMILY.get(role, "software")
    fam = kb.FAMILIES[family]
    level = next((lv for lv in LEVELS if lv in levels), ENTRY)

    text = f"{title}\n{job.get('description', '')}"
    job_skills = matching.extract_skills(text)
    resume_skills = matching.extract_skills(resume_text) if resume_text else set()
    count = {s: len(re.findall(re.escape(s), text, re.I)) for s in job_skills}
    ordered = sorted(job_skills, key=lambda s: (-count[s], s))
    gaps = [s for s in ordered if resume_text and s not in resume_skills]
    known = [s for s in ordered if not resume_text or s in resume_skills]

    focus = [{"topic": pretty(s), "priority": "high", "why": "In the posting but not on your resume. Learn the fundamentals and be honest about your depth."} for s in gaps[:6]]
    focus += [{"topic": pretty(s), "priority": "medium", "why": "In the posting and on your resume: expect deep questions and be ready with examples." if resume_text else "Named in the posting."} for s in known[:6]]
    focus += [{"topic": c, "priority": "core", "why": f"Core for {fam['label'].lower()} interviews."} for c in fam["core"]]

    skill_focus = gaps[:6] + known[:6]
    technical = list(fam["technical"])
    for s in skill_focus[:8]:
        technical += kb.SKILLS.get(s, {}).get("questions") or [f"Be ready to explain how you have used {pretty(s)}, the trade-offs you faced and when you would not use it."]
    role_q = list(fam["role"]) + [f"Why {company}? What would you build or improve in your first 90 days as a {title}?"]
    behavioural = kb.BEHAVIOURAL + EXTRA_BEHAVIOURAL.get(level, [])

    resources = [{"topic": f"Core: {fam['label']}", "title": t, "url": u} for t, u in fam["resources"]]
    for s in skill_focus[:8]:
        found = kb.SKILLS.get(s, {}).get("resources") or [(f"Search: {pretty(s)} interview questions", _google(f"{s} interview questions"))]
        resources += [{"topic": pretty(s), "title": t, "url": u} for t, u in found]
    resources += [{"topic": "Behavioural interviews", "title": t, "url": u} for t, u in kb.BEHAVIOURAL_RESOURCES]
    resources += [{"topic": "Salary research", "title": t, "url": u} for t, u in kb.COMPENSATION_RESOURCES]
    seen = set()
    resources = [r for r in resources if not (r["url"] in seen or seen.add(r["url"]))]

    q = f"{company} {title}"
    research = [{"title": "The job posting", "url": job["url"]}] if job.get("url") else []
    research += [
        {"title": "Interview experiences", "url": _google(f"{q} interview experience")},
        {"title": "Interview questions candidates report", "url": _google(f"{q} interview questions")},
        {"title": "Glassdoor reviews and interviews", "url": _google(f"{company} interview site:glassdoor.co.in")},
        {"title": "AmbitionBox reviews and interviews", "url": _google(f"{company} interview questions site:ambitionbox.com")},
        {"title": "Engineering or product blog", "url": _google(f"{company} engineering blog")},
        {"title": "Recent news", "url": _google(f"{company} news")},
        {"title": "Salary data", "url": _google(f"{q} salary site:levels.fyi")},
    ]

    talking = [f"{pretty(s)}: it appears in both the posting and your resume, so lead with your best example." for s in known[:5]] if resume_text else []
    top = ", ".join(pretty(s) for s in ordered[:5]) or ", ".join(fam["core"][:3])
    return {
        "job": {"id": job.get("id"), "title": title, "company": company, "location": job.get("location", ""), "url": job.get("url", "")},
        "role": role, "family": fam["label"], "level": level,
        "summary": f"{title} at {company} reads as a {LEVEL_NAME[level]} {fam['label'].lower()} role. Interviewers will most likely probe: {top}. {LEVEL_NOTE[level]}",
        "process": fam["process"], "focus_areas": focus[:14],
        "questions": {"technical": _dedupe(technical)[:20], "role_specific": role_q, "behavioural": _dedupe(behavioural)},
        "practice_tasks": fam["practice"], "study_plan": build_plan(family, level, skill_focus, company),
        "resources": resources, "company_research": research, "questions_to_ask": kb.QUESTIONS_TO_ASK, "talking_points": talking,
        "resume_used": bool(resume_text), "ai_used": False, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


# ---- optional AI tailoring ----------------------------------------------------------------------------------------
PREP_SYSTEM = """You are an interview coach preparing a candidate for one specific job.
Rules: be specific to this posting's responsibilities and skills; make questions realistic for the stated level; do not invent facts about the company;
do not include URLs. Return ONLY JSON with these keys:
{"summary": str (3-4 sentences: what the role is and what interviewers will probe),
"focus_areas": [{"topic": str, "why": str, "priority": "high"|"medium"|"low"}] (max 10),
"technical_questions": [str] (10-12), "role_questions": [str] (5-6 practical or scenario questions),
"behavioural_questions": [str] (6-8, tailored to the responsibilities), "practice_tasks": [str] (5-6 concrete exercises),
"talking_points": [str] (4-6 points from the candidate's resume worth emphasising; empty if no resume), "questions_to_ask": [str] (5-6),
"study_plan": [{"when": str, "focus": str, "tasks": [str]}] (a 14-day plan)}"""


def _strings(value, minimum: int, maximum: int) -> list[str] | None:
    if not isinstance(value, list):
        return None
    items = [v.strip() for v in value if isinstance(v, str) and v.strip()]
    return items[:maximum] if len(items) >= minimum else None


def _focus(value) -> list[dict] | None:
    if not isinstance(value, list):
        return None
    out = []
    for v in value:
        if isinstance(v, dict) and isinstance(v.get("topic"), str) and v["topic"].strip():
            priority = str(v.get("priority", "medium")).lower()
            out.append({"topic": v["topic"].strip(), "why": str(v.get("why", "")).strip(), "priority": priority if priority in ("high", "medium", "low") else "medium"})
    return out[:12] if len(out) >= 3 else None


def _plan(value) -> list[dict] | None:
    if not isinstance(value, list):
        return None
    out = []
    for v in value:
        tasks = _strings(v.get("tasks"), 1, 6) if isinstance(v, dict) else None
        if tasks and isinstance(v.get("when"), str) and isinstance(v.get("focus"), str):
            out.append({"when": v["when"].strip(), "focus": v["focus"].strip(), "tasks": tasks})
    return out[:14] if len(out) >= 3 else None


def enhance(prep: dict, job: dict, resume_text: str | None) -> dict:
    """Replaces generic sections with model-written ones when valid; learning links always stay curated."""
    if not ai.available():
        return prep
    posting = f"{job['title']} at {job['company']} ({job.get('location', '')})\nLevel: {prep['level']}\nRole family: {prep['role']}\n\n{job.get('description', '')[:ai.MAX_JOB_CHARS]}"
    user = f"JOB POSTING:\n{posting}\n\nCANDIDATE RESUME:\n{(resume_text or 'Not provided')[:6000]}"
    try:
        res = ai._ask(PREP_SYSTEM, user, 4000)
    except Exception as exc:  # keep the built-in guide rather than failing
        prep["ai_error"] = str(exc)
        return prep
    changed = False
    summary = res.get("summary")
    if isinstance(summary, str) and len(summary.strip()) > 40:
        prep["summary"], changed = summary.strip(), True
    for key, target, minimum, maximum in (("technical_questions", "technical", 5, 20), ("role_questions", "role_specific", 3, 8), ("behavioural_questions", "behavioural", 4, 10)):
        items = _strings(res.get(key), minimum, maximum)
        if items:
            prep["questions"][target], changed = items, True
    for key, target, minimum, maximum in (("practice_tasks", "practice_tasks", 3, 8), ("talking_points", "talking_points", 2, 8), ("questions_to_ask", "questions_to_ask", 3, 8)):
        items = _strings(res.get(key), minimum, maximum)
        if items:
            prep[target], changed = items, True
    focus, plan = _focus(res.get("focus_areas")), _plan(res.get("study_plan"))
    if focus:
        prep["focus_areas"], changed = focus, True
    if plan:
        prep["study_plan"], changed = plan, True
    if changed:
        prep["ai_used"] = True
    else:
        prep["ai_error"] = "The model's answer could not be used, so the built-in guide is shown. Try a stronger model."
    return prep
