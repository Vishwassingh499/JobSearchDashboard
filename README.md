# Job Search Dashboard

FastAPI + React app that finds entry-level software jobs, tailors your resume to each posting with Claude, lets you review and approve each application, and tracks company replies (Gmail) and status.

## Run

Full setup, refresh and troubleshooting steps are in [Deploy Dashboard.md](<Deploy Dashboard.md>).

```bash
# Backend
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # optional, everything can be connected from the dashboard
.venv/bin/uvicorn app.main:app --port 8000

# Frontend (dev, with hot reload) - http://localhost:5173
cd frontend && npm install && npm run dev
# or build once and let the backend serve it at http://localhost:8000
cd frontend && npm run build
```

Tests: `cd backend && .venv/bin/python -m pytest`

## Workflow

1. **Resume** - upload PDF/DOCX/TXT. You get a score, strengths, issues and suggestions (AI if connected, rule-based without).
2. **Jobs** - pick Role (developer, QA/SDET, Data/Product/Business Analyst, Product Manager, UI/UX, Solutions/Support), Location (e.g. Bangalore, Remote) and Source from the dropdowns, and tick one or more Levels (Intern, Entry/SDE 1, Mid/SDE 2, Senior/SDE 3, Lead/Staff). Click *Search jobs*; results are ranked by skill match. The level comes from the title (e.g. "Engineer II"), else from the years of experience in the posting; leave all levels unticked for any level.
3. **Tailor & draft** (one job, or bulk for top matches) - the connected AI rewrites your resume for that posting. It is instructed never to invent experience; changes and extra suggestions are listed for you.
4. **Applications** - review/edit the draft, then **Approve & apply**. The app marks it applied, downloads the tailored DOCX and opens the company's application page.
5. **Replies** - click the **Gmail** badge (or *Connect Gmail*) in the dashboard and enter your address plus a Google App Password; the login is verified and stored locally (`backend/data/gmail.json`, owner-read-only). Then *Check Gmail for replies* scans your inbox and moves applications to Replied / Assessment / Interview / Offer / Rejected. You can also set status manually.

## Job sources

Greenhouse and Lever public board APIs (company lists editable via `PUT /api/settings` keys `greenhouse_boards` / `lever_companies`) and Remotive. LinkedIn, Indeed and Naukri have no public API and forbid scraping/automation, so they are not included; use *Add job manually* for postings found there.

## Notes

- **Submission is approval-gated and assisted, not silent.** Company application forms are protected by captchas and per-company API keys, so the app prepares everything and opens the form rather than submitting blindly. Nothing is marked applied without your click.
- All data is local in `backend/data/jobs.db`. Secrets live in `backend/.env` (git-ignored).
- Behind a corporate TLS proxy? The app uses the OS trust store via `truststore`.

## AI providers (optional)

Click the **AI** badge in the dashboard, pick a provider, paste a key, click *Load models*, then *Test & connect*. The key is verified before it is saved to `backend/data/ai.json` (owner-read-only).

| Provider | Cost | Notes |
|---|---|---|
| Google Gemini | free tier | Key from https://aistudio.google.com/apikey. Free-tier prompts may be used by Google to improve its products. Some top models are paid only. |
| OpenRouter | free models | Key from https://openrouter.ai/keys. Only `$0` models are listed; rate limited. |
| Ollama | free, local | Nothing leaves your computer. Install from https://ollama.com, run `ollama pull <model>`. Small models write weaker resumes. |
| Other OpenAI-compatible | varies | Any `/chat/completions` API (Groq, LM Studio, ...). |
| Anthropic Claude | paid | Best tailoring quality. `ANTHROPIC_API_KEY` in `backend/.env` also works. |

Your resume text is sent to whichever provider you choose. If a call fails or the model returns unusable output, the dashboard falls back to basic mode and shows the reason.
