# Job Search Dashboard

FastAPI + React app that finds entry-level software jobs, tailors your resume to each posting with Claude, lets you review and approve each application, and tracks company replies (Gmail) and status.

## Run

```bash
# Backend
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # add ANTHROPIC_API_KEY and Gmail App Password (both optional)
.venv/bin/uvicorn app.main:app --port 8000

# Frontend (dev, with hot reload) - http://localhost:5173
cd frontend && npm install && npm run dev
# or build once and let the backend serve it at http://localhost:8000
cd frontend && npm run build
```

Tests: `cd backend && .venv/bin/python -m pytest`

## Workflow

1. **Resume** - upload PDF/DOCX/TXT. You get a score, strengths, issues and suggestions (AI with a key, rule-based without).
2. **Jobs** - pick Role / Location (e.g. Bangalore, Remote) / Source from the dropdowns, click *Search jobs*. Results are ranked by skill match.
3. **Tailor & draft** (one job, or bulk for top matches) - Claude rewrites your resume for that posting. It is instructed never to invent experience; changes and extra suggestions are listed for you.
4. **Applications** - review/edit the draft, then **Approve & apply**. The app marks it applied, downloads the tailored DOCX and opens the company's application page.
5. **Replies** - *Check Gmail for replies* scans your inbox and moves applications to Replied / Assessment / Interview / Offer / Rejected. You can also set status manually.

## Job sources

Greenhouse and Lever public board APIs (company lists editable via `PUT /api/settings` keys `greenhouse_boards` / `lever_companies`) and Remotive. LinkedIn, Indeed and Naukri have no public API and forbid scraping/automation, so they are not included; use *Add job manually* for postings found there.

## Notes

- **Submission is approval-gated and assisted, not silent.** Company application forms are protected by captchas and per-company API keys, so the app prepares everything and opens the form rather than submitting blindly. Nothing is marked applied without your click.
- All data is local in `backend/data/jobs.db`. Secrets live in `backend/.env` (git-ignored).
- Behind a corporate TLS proxy? The app uses the OS trust store via `truststore`.
