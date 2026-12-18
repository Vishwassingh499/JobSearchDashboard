"""Dropdown options shared by the UI and the job matcher."""

ROLES = {
    "Any software development": [],
    "Frontend Developer": ["frontend", "front-end", "front end", "react", "ui engineer", "web developer", "angular", "vue"],
    "Backend Developer": ["backend", "back-end", "back end", "api", "server-side", "java", "python", "golang", "node"],
    "Full Stack Developer": ["full stack", "full-stack", "fullstack"],
    "Software Engineer / SDE": ["software engineer", "software developer", "sde", "software development engineer", "associate engineer"],
    "Mobile Developer (Android/iOS)": ["android", "ios", "mobile", "react native", "flutter", "kotlin", "swift"],
    "DevOps / Cloud Engineer": ["devops", "sre", "site reliability", "cloud engineer", "platform engineer", "infrastructure"],
    "QA / Test Engineer (SDET)": ["sdet", "qa", "quality assurance", "quality engineer", "test engineer", "tester", "test automation", "automation test", "software engineer in test"],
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

LEVELS = ["Intern / Trainee", "Entry level (SDE 1)", "Mid level (SDE 2)", "Senior (SDE 3)", "Lead / Staff / Principal"]

DEFAULT_SETTINGS = {
    "role": "Any software development",
    "location": "Bangalore",
    "source": "All sources",
    "levels": [LEVELS[1]],
    "min_match_for_bulk": 50,
    "greenhouse_boards": [
        "razorpaysoftwareprivatelimited", "groww", "databricks", "cloudflare", "mongodb",
        "elastic", "stripe", "coinbase", "twilio", "okta", "gitlab", "dropbox",
    ],
    "lever_companies": ["cred", "meesho"],
}

STATUSES = ["draft", "applied", "acknowledged", "assessment", "interview", "offer", "rejected", "withdrawn"]
