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
   Each job also shows a **salary**: the range posted in the listing when there is one (about half of the postings on the default boards), otherwise a rough estimate by role, level and region, clearly labelled *est.* Estimates are ballparks, not market data; check Levels.fyi, AmbitionBox or Glassdoor.
   **Interview prep** (button on every job and application) builds a guide for that job: how the process usually goes, what to focus on (skills in the posting versus your resume), technical, role-specific and behavioural questions, practice tasks, a 14-day study plan, checked learning links, company-research searches and questions to ask. It is saved, can be rebuilt, and downloaded as Markdown. With an AI provider connected the questions and plan are tailored to the posting and your resume; links always come from a curated, link-checked list.
3. **Tailor & draft** (one job, or bulk for top matches) - the connected AI rewrites your resume for that posting. It is instructed never to invent experience; changes and extra suggestions are listed for you.
4. **Applications** - review/edit the draft, then **Approve & apply**. The app marks it applied, downloads the tailored DOCX and opens the company's application page.
5. **Replies** - click the **Gmail** badge (or *Connect Gmail*) in the dashboard and enter your address plus a Google App Password; the login is verified and stored locally (`backend/data/gmail.json`, owner-read-only). Then *Check Gmail for replies* scans your inbox and moves applications to Replied / Assessment / Interview / Offer / Rejected. You can also set status manually.

## Job sources

Everything is read from public APIs and feeds that allow it, and each job links back to its original posting:

- **Company job boards** (about 65 companies by default, many with Bangalore/India roles): **Greenhouse**, **Lever** and **Ashby**. Add any company from the **Companies** button on the Jobs page by pasting its careers link (`boards.greenhouse.io/x`, `jobs.lever.co/x`, `jobs.ashbyhq.com/x`) or typing its name; the board is checked before it is saved. Ashby and some Greenhouse/Lever postings include real salary ranges.
- **Remote job boards:** Remotive, RemoteOK, Himalayas, Jobicy, We Work Remotely and Arbeitnow (Europe). RemoteOK and Jobicy require credit and a link back, which the Jobs page shows.
- **LinkedIn, Naukri, Indeed, Glassdoor, Foundit and Google Jobs** have no public API and forbid automated scraping, so they are not searched here. The Jobs page has one-click links that open each site's search with your role, location and level filled in; apply there and track the job with **+ Add job manually**.
- **Roles and levels:** pick a role (including SRE, Member of Technical Staff, Security, Embedded and Technical Program Manager) or type your own title keywords, for example `sre, solutions architect`, which override the role.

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

## Appearance

Dark mode: use the **Dark / Light** button in the header. It follows your system setting until you choose, then remembers your choice in the browser.
