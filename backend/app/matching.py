"""Skill extraction and resume<->job matching (no API key required)."""
import re

SKILLS = [
    "python", "java", "javascript", "typescript", "c++", "c#", "c", "go", "golang", "rust", "kotlin", "swift", "php", "ruby", "scala", "sql", "nosql", "bash",
    "react", "react native", "redux", "next.js", "angular", "vue", "svelte", "html", "css", "sass", "tailwind", "webpack", "vite", "jquery",
    "node.js", "express", "nestjs", "django", "flask", "fastapi", "spring", "spring boot", "hibernate", ".net", "asp.net", "rails", "laravel", "graphql", "rest", "grpc", "microservices",
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "kafka", "rabbitmq", "dynamodb", "cassandra", "sqlite", "oracle", "snowflake",
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible", "jenkins", "ci/cd", "github actions", "linux", "git", "nginx",
    "android", "ios", "flutter", "jetpack compose", "swiftui",
    "machine learning", "deep learning", "tensorflow", "pytorch", "pandas", "numpy", "spark", "airflow", "etl", "llm", "nlp",
    "junit", "pytest", "jest", "cypress", "selenium", "playwright", "testing", "tdd",
    "data structures", "algorithms", "system design", "oop", "agile", "scrum", "jira", "figma",
    # QA
    "manual testing", "automation testing", "api testing", "postman", "appium", "testng", "cucumber", "bdd", "jmeter", "load testing", "test cases", "regression testing",
    # analyst / product
    "excel", "power bi", "tableau", "looker", "data analysis", "data visualization", "statistics", "a/b testing", "product analytics", "mixpanel", "amplitude",
    "google analytics", "requirements gathering", "user stories", "stakeholder management", "product roadmap", "business analysis", "process mapping", "sdlc", "uml",
    "confluence", "sas", "vba", "dashboards",
    # design
    "wireframing", "prototyping", "user research", "adobe xd", "design systems",
    # SRE / security / embedded
    "prometheus", "grafana", "datadog", "splunk", "opentelemetry", "observability", "helm", "istio", "argo cd",
    "owasp", "penetration testing", "threat modeling", "siem", "iam", "encryption", "rtos", "firmware", "i2c", "spi", "uart",
]

ALIASES = {"golang": "go", "reactjs": "react", "react.js": "react", "nodejs": "node.js", "node": "node.js", "postgres": "postgresql",
           "k8s": "kubernetes", "js": "javascript", "ts": "typescript", "dsa": "data structures", "vuejs": "vue", "vue.js": "vue",
           "expressjs": "express", "nextjs": "next.js", "mongo": "mongodb", "dotnet": ".net", "cicd": "ci/cd"}


def _pattern(skill: str) -> re.Pattern:
    return re.compile(r"(?<![\w+#.])" + re.escape(skill) + r"(?![\w+#]|\.\w)", re.I)


_PATTERNS = {s: _pattern(s) for s in SKILLS + list(ALIASES)}

# Short or common-English words need stricter, sometimes case-sensitive, patterns.
_STRICT = {
    "go": re.compile(r"(?<![\w+#.])Go(?:lang)?(?![\w+#])"),
    "c": re.compile(r"(?<![\w+#.])C(?![\w+#.\-])"),
    "rest": re.compile(r"\b(?:REST|RESTful)\b"),
    "testing": re.compile(r"\b(?:unit|automated|integration) testing\b", re.I),
    "express": re.compile(r"\bExpress\.?js\b", re.I),
    "excel": re.compile(r"\b(?:MS |Microsoft |Google )?Excel\b(?! (?:in|at|with|as|on|by|within|through|when|to|your|the)\b)|\bpivot tables?\b"),
}


def extract_skills(text: str) -> set[str]:
    found = set()
    for name, pat in _PATTERNS.items():
        if name in _STRICT:
            pat = _STRICT[name]
        if name == "golang":
            continue
        if pat.search(text):
            found.add(ALIASES.get(name, name))
    return found


def years_required(text: str) -> int | None:
    nums = [int(n) for n in re.findall(r"(\d{1,2})\s*\+?\s*(?:years|yrs)", text[:6000], re.I)]
    return min(nums) if nums else None


def match(resume_text: str, job_text: str) -> dict:
    resume_skills = extract_skills(resume_text)
    job_skills = extract_skills(job_text)
    if not job_skills:
        return {"score": 0, "matched": [], "missing": []}
    matched = sorted(job_skills & resume_skills)
    missing = sorted(job_skills - resume_skills)
    return {"score": round(100 * len(matched) / len(job_skills)), "matched": matched, "missing": missing}


SECTION_HINTS = ["experience", "education", "skills", "projects", "summary", "objective", "certifications"]


def heuristic_resume_analysis(text: str) -> dict:
    """Baseline resume review used when no Anthropic key is configured."""
    issues, strengths = [], []
    words = len(text.split())
    lower = text.lower()
    skills = sorted(extract_skills(text))
    sections = [s for s in SECTION_HINTS if s in lower]

    if words < 150:
        issues.append("Resume looks very short; add projects, internships and measurable outcomes.")
    elif words > 900:
        issues.append("Resume is long for an entry-level profile; aim for one page (~400-600 words).")
    else:
        strengths.append("Length is appropriate.")
    for needed in ("experience", "education", "skills", "projects"):
        if needed not in sections:
            issues.append(f"No clear '{needed.title()}' section detected.")
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        issues.append("No email address found.")
    if not re.search(r"linkedin\.com|github\.com", lower):
        issues.append("Add LinkedIn and GitHub links; recruiters for developer roles expect them.")
    if len(re.findall(r"\d+\s*%|\$\s*\d+|\b\d{2,}\+?\s*(users|requests|ms|customers)", lower)) < 2:
        issues.append("Few quantified achievements; add numbers (e.g. 'reduced load time by 30%').")
    if len(skills) < 8:
        issues.append("Few recognisable technical skills; list your stack explicitly.")
    else:
        strengths.append(f"{len(skills)} technical skills detected.")
    score = max(10, 100 - 12 * len(issues))
    return {"score": score, "skills": skills, "strengths": strengths, "issues": issues, "ai_used": False}
