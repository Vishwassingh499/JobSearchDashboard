"""Dropdown options shared by the UI and the job matcher."""

ROLES = {
    "Any software development (entry level)": [],
    "Frontend Developer": ["frontend", "front-end", "front end", "react", "ui engineer", "web developer", "angular", "vue"],
    "Backend Developer": ["backend", "back-end", "back end", "api", "server-side", "java", "python", "golang", "node"],
    "Full Stack Developer": ["full stack", "full-stack", "fullstack"],
    "Software Engineer / SDE": ["software engineer", "software developer", "sde", "software development engineer", "associate engineer"],
    "Mobile Developer (Android/iOS)": ["android", "ios", "mobile", "react native", "flutter", "kotlin", "swift"],
    "DevOps / Cloud Engineer": ["devops", "sre", "site reliability", "cloud engineer", "platform engineer", "infrastructure"],
    "QA / SDET": ["sdet", "qa engineer", "quality engineer", "test automation", "software engineer in test"],
    "Data Engineer": ["data engineer", "etl", "big data", "analytics engineer"],
    "Machine Learning / AI Engineer": ["machine learning", "ml engineer", "ai engineer", "applied scientist", "data scientist"],
}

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

SOURCES = ["All sources", "Greenhouse", "Lever", "Remotive"]

# Title patterns (case-insensitive, word-bounded) that signal seniority / entry level.
SENIOR_RE = r"\b(senior|sr|staff|principal|lead|manager|director|head of|architect|vp|vice president|distinguished|ii|iii|iv|v)\b"
ENTRY_RE = r"\b(entry[- ]level|junior|jr|graduate|new grad|grad|intern|interns|internship|associate|fresher|early career|sde[- ]?(1|i)|(software )?(development )?engineer[- ](1|i)|developer[- ](1|i))\b"

DEFAULT_SETTINGS = {
    "role": "Any software development (entry level)",
    "location": "Bangalore",
    "source": "All sources",
    "entry_level_only": True,
    "min_match_for_bulk": 50,
    "greenhouse_boards": [
        "razorpaysoftwareprivatelimited", "groww", "databricks", "cloudflare", "mongodb",
        "elastic", "stripe", "coinbase", "twilio", "okta", "gitlab", "dropbox",
    ],
    "lever_companies": ["cred", "meesho"],
}

STATUSES = ["draft", "applied", "acknowledged", "assessment", "interview", "offer", "rejected", "withdrawn"]
