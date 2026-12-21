"""Dropdown options shared by the UI and the job matcher."""
import re

ROLES = {
    "Any software development": [],
    "Frontend Developer": ["frontend", "front-end", "front end", "react", "ui engineer", "web developer", "angular", "vue"],
    "Backend Developer": ["backend", "back-end", "back end", "api", "server-side", "java", "python", "golang", "node"],
    "Full Stack Developer": ["full stack", "full-stack", "fullstack"],
    "Software Engineer / SDE": ["software engineer", "software developer", "sde", "software development engineer", "associate engineer"],
    "Mobile Developer (Android/iOS)": ["android", "ios", "mobile", "react native", "flutter", "kotlin", "swift"],
    "DevOps / Cloud Engineer": ["devops", "sre", "site reliability", "cloud engineer", "platform engineer", "infrastructure"],
    "Site Reliability Engineer (SRE)": ["sre", "site reliability", "reliability engineer", "production engineer"],
    "Member of Technical Staff (MTS)": ["member of technical staff", "mts", "smts", "pmts", "lmts", "technical staff"],
    "Security Engineer": ["security engineer", "application security", "product security", "appsec", "cloud security", "devsecops", "security software engineer", "penetration tester", "security researcher"],
    "Embedded / Firmware Engineer": ["embedded", "firmware", "device driver", "rtos", "bsp"],
    "Technical Program / Project Manager": ["technical program manager", "program manager", "project manager", "tpm", "engineering program manager"],
    "QA / Test Engineer (SDET)": ["sdet", "qa", "quality assurance", "quality engineer", "test engineer", "tester", "test automation", "automation test", "software engineer in test", "engineer in test"],
    "Data Engineer": ["data engineer", "etl", "big data", "analytics engineer"],
    "Machine Learning / AI Engineer": ["machine learning", "ml engineer", "ai engineer", "applied scientist", "data scientist"],
    "Data Analyst": ["data analyst", "analytics analyst", "reporting analyst", "insights analyst", "bi analyst", "bi developer", "business intelligence"],
    "Product Analyst": ["product analyst", "product analytics", "growth analyst"],
    "Business Analyst": ["business analyst", "business systems analyst", "systems analyst", "functional analyst", "business analysis", "technical business analyst"],
    "Product Manager (incl. APM)": ["product manager", "associate product manager", "apm", "technical product manager", "product owner"],
    "UI/UX / Product Designer": ["ux", "ui designer", "product designer", "ux researcher", "interaction designer", "visual designer"],
    "Solutions / Support Engineer": ["solutions engineer", "support engineer", "technical support", "customer success engineer", "implementation engineer", "technical account", "sales engineer"],
}

# These roles aren't necessarily titled "engineer/developer", so the software-title gate is skipped for them.
UNGATED_ROLES = {
    "QA / Test Engineer (SDET)", "Data Engineer", "Machine Learning / AI Engineer", "Data Analyst", "Product Analyst",
    "Business Analyst", "Product Manager (incl. APM)", "UI/UX / Product Designer", "Solutions / Support Engineer",
    "DevOps / Cloud Engineer", "Site Reliability Engineer (SRE)", "Member of Technical Staff (MTS)", "Security Engineer",
    "Embedded / Firmware Engineer", "Technical Program / Project Manager",
}

DEFAULT_ROLE = "Any software development"
# Most specific first, so "Senior Software Engineer in Test" is QA rather than generic SDE.
ROLE_PRIORITY = [
    "QA / Test Engineer (SDET)", "Machine Learning / AI Engineer", "Data Engineer", "Product Analyst", "Business Analyst", "Data Analyst",
    "Technical Program / Project Manager", "Product Manager (incl. APM)", "UI/UX / Product Designer", "Solutions / Support Engineer",
    "Site Reliability Engineer (SRE)", "Security Engineer", "Embedded / Firmware Engineer", "DevOps / Cloud Engineer",
    "Mobile Developer (Android/iOS)", "Full Stack Developer", "Frontend Developer", "Backend Developer",
    "Member of Technical Staff (MTS)", "Software Engineer / SDE",
]

# What to type into other job sites' search boxes for each role.
ROLE_SEARCH_TERM = {
    "Any software development": "software engineer", "Frontend Developer": "frontend developer", "Backend Developer": "backend developer",
    "Full Stack Developer": "full stack developer", "Software Engineer / SDE": "software development engineer", "Mobile Developer (Android/iOS)": "mobile developer",
    "DevOps / Cloud Engineer": "devops engineer", "Site Reliability Engineer (SRE)": "site reliability engineer", "Member of Technical Staff (MTS)": "member of technical staff",
    "Security Engineer": "security engineer", "Embedded / Firmware Engineer": "embedded engineer", "Technical Program / Project Manager": "technical program manager",
    "QA / Test Engineer (SDET)": "QA engineer", "Data Engineer": "data engineer", "Machine Learning / AI Engineer": "machine learning engineer",
    "Data Analyst": "data analyst", "Product Analyst": "product analyst", "Business Analyst": "business analyst", "Product Manager (incl. APM)": "product manager",
    "UI/UX / Product Designer": "product designer", "Solutions / Support Engineer": "solutions engineer",
}


def title_has(title: str, keywords: list[str]) -> bool:
    """Word-aware keyword match: "java" must not match "javascript" or "api" match "rapid"; "node" still matches "node.js"."""
    return any(re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?:s|js|\.js)?(?![a-z])", title.lower()) for k in keywords)


def role_for_title(title: str) -> str:
    for role in ROLE_PRIORITY:
        if title_has(title, ROLES[role]):
            return role
    return DEFAULT_ROLE


LOCATIONS = {
    "Any location": [],
    "Bangalore": ["bangalore", "bengaluru"],
    "Remote": ["remote", "anywhere", "work from home", "wfh"],
    "Hyderabad": ["hyderabad"],
    "Pune": ["pune"],
    "Chennai": ["chennai"],
    "Mumbai": ["mumbai", "navi mumbai"],
    "Delhi NCR": ["delhi", "gurgaon", "gurugram", "noida"],
    "India (any city)": ["india"],
}

COMPANY_BOARD_SOURCES = ["Greenhouse", "Lever", "Ashby"]
SOURCES = ["All sources", *COMPANY_BOARD_SOURCES, "Remotive", "RemoteOK", "Himalayas", "Jobicy", "We Work Remotely", "Arbeitnow", "Adzuna", "Google Jobs", "JSearch"]

# Credit and link back to each source (RemoteOK, Jobicy and Adzuna require it in their terms).
SOURCE_LINKS = {
    "Greenhouse": "https://www.greenhouse.com/", "Lever": "https://www.lever.co/", "Ashby": "https://www.ashbyhq.com/",
    "Remotive": "https://remotive.com/", "RemoteOK": "https://remoteok.com/", "Himalayas": "https://himalayas.app/",
    "Jobicy": "https://jobicy.com/", "We Work Remotely": "https://weworkremotely.com/", "Arbeitnow": "https://www.arbeitnow.com/",
    "Adzuna": "https://www.adzuna.com/", "Google Jobs": "https://serpapi.com/google-jobs-api", "JSearch": "https://www.openwebninja.com/api/jsearch",
}

# Adzuna's "where" for each location choice (blank = whole country).
ADZUNA_WHERE = {"Bangalore": "bangalore", "Hyderabad": "hyderabad", "Pune": "pune", "Chennai": "chennai", "Mumbai": "mumbai", "Delhi NCR": "delhi"}
# Free-text place for Google Jobs / JSearch queries.
PLACE_TEXT = {"Bangalore": "Bengaluru, Karnataka, India", "Hyderabad": "Hyderabad, Telangana, India", "Pune": "Pune, Maharashtra, India", "Chennai": "Chennai, Tamil Nadu, India",
              "Mumbai": "Mumbai, Maharashtra, India", "Delhi NCR": "Delhi, India", "India (any city)": "India"}

LEVELS = ["Intern / Trainee", "Entry level (SDE 1)", "Mid level (SDE 2)", "Senior (SDE 3)", "Lead / Staff / Principal"]

# Company job boards read through their public APIs (slug = the name in the board's URL). Editable from the dashboard.
DEFAULT_BOARDS = {
    "greenhouse": [
        "okta", "mongodb", "zscaler", "databricks", "stripe", "rubrik", "highradius", "fivetran", "razorpaysoftwareprivatelimited", "gitlab",
        "sumologic", "toast", "elastic", "twilio", "groww", "newrelic", "airbnb", "datadog", "druva", "coinbase", "samsara", "appsflyer",
        "figma", "cloudflare", "dropbox", "pinterest", "lyft", "instacart", "robinhood", "asana", "pagerduty", "intercom", "reddit", "brex",
        "affirm", "grafanalabs", "gusto", "carta",
    ],
    "lever": ["paytm", "meesho", "zeta", "mindtickle", "cred", "palantir", "crypto"],
    "ashby": ["sarvam", "openai", "snowflake", "harvey", "notion", "ramp", "linear", "supabase", "cohere", "perplexity", "replit", "modal", "decagon"],
}

DEFAULT_SETTINGS = {
    "role": "Any software development",
    "custom_title": "",
    "location": "Bangalore",
    "source": "All sources",
    "levels": [LEVELS[1]],
    "min_match_for_bulk": 50,
    "boards": DEFAULT_BOARDS,
}

STATUSES = ["draft", "applied", "acknowledged", "assessment", "interview", "offer", "rejected", "withdrawn"]
