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

1. **Resume** - upload your **Word (.docx)** or PDF (TXT also works). Your original file is kept and **its formatting is never rebuilt**: fonts, bold text, bullets, tabs, tables and layout stay as they are. A PDF is converted to Word so it can be edited (close, but upload the .docx for an exact match). You get a score, strengths, issues and suggestions (AI if connected, rule-based without).
2. **Jobs** - pick Role (developer, QA/SDET, Data/Product/Business Analyst, Product Manager, UI/UX, Solutions/Support), Location (e.g. Bangalore, Remote) and Source from the dropdowns, and tick one or more Levels (Intern, Entry/SDE 1, Mid/SDE 2, Senior/SDE 3, Lead/Staff). Click *Search jobs*; results are ranked by skill match. The level comes from the title (e.g. "Engineer II"), else from the years of experience in the posting; leave all levels unticked for any level.
   Each job also shows a **salary**: the range posted in the listing when there is one (about half of the postings on the default boards), otherwise a rough estimate by role, level and region, clearly labelled *est.* Estimates are ballparks, not market data; check Levels.fyi, AmbitionBox or Glassdoor.
   **Interview prep** (button on every job and application) builds a guide for that job: how the process usually goes, what to focus on (skills in the posting versus your resume), technical, role-specific and behavioural questions, practice tasks, a 14-day study plan, checked learning links, company-research searches and questions to ask. It is saved, can be rebuilt, and downloaded as Markdown. With an AI provider connected the questions and plan are tailored to the posting and your resume; links always come from a curated, link-checked list.
3. **Tailor & draft** (one job, or bulk for top matches) - the connected AI proposes **line-by-line rewrites** of your resume for that posting (at most about a dozen lines). Only the wording of those lines changes, applied inside your original document, so the format is untouched. Each rewrite is checked: it is dropped if it would change the line's length enough to reflow the page or if it adds a skill or number that is not already on your resume. Extra suggestions are listed separately and never applied.
4. **Applications** - tick or untick each proposed edit (and tweak its wording), then **Review & apply**, which walks you through three steps: (1) **download your resume** (your original file with only the accepted edits applied; use *Save as PDF* in Word if the company wants a PDF) and tick that you checked it, (2) **open the company's application page** and submit it there yourself, (3) click **I've submitted it**, optionally with a reference number. Companies' application forms can't be submitted by this app and it can't see them, so a job only becomes **Applied** after you confirm; the history records each step, and every application shows its **Application page** link and a Gmail search link for the confirmation email.
5. **Replies** - click the **Gmail** badge (or *Connect Gmail*) in the dashboard and enter your address plus a Google App Password; the login is verified and stored locally (`backend/data/gmail.json`, owner-read-only). Then *Check Gmail for replies* scans your inbox and moves applications to Replied / Assessment / Interview / Offer / Rejected. You can also set status manually.

## Job sources

Everything is read from public APIs and feeds that allow it, and each job links back to its original posting:

- **Company job boards** (about 65 companies by default, many with Bangalore/India roles): **Greenhouse**, **Lever** and **Ashby**. Add any company from the **Companies** button on the Jobs page by pasting its careers link (`boards.greenhouse.io/x`, `jobs.lever.co/x`, `jobs.ashbyhq.com/x`) or typing its name; the board is checked before it is saved. Ashby and some Greenhouse/Lever postings include real salary ranges.
- **Remote job boards:** Remotive, RemoteOK, Himalayas, Jobicy, We Work Remotely and Arbeitnow (Europe). RemoteOK and Jobicy require credit and a link back, which the Jobs page shows.
- **Adzuna** (optional, free key): a licensed job search service that gathers listings from many job sites, including Indian ones, and links each result to its original posting. Connect it from the **Companies** button (get an App ID and Key at developer.adzuna.com/signup); it then takes part in every search and in the "Job source" filter. No particular site is guaranteed to be included.
- **Google Jobs (SerpApi) and JSearch (OpenWeb Ninja)** (optional, each needs your own API key, connect from the **Companies** button): licensed services that return listings from **LinkedIn, Indeed, Glassdoor, Google for Jobs** and other sites, often including Naukri and Foundit postings. Each result shows which site it came from ("via LinkedIn") and opens the original posting. Both have small free plans and every search uses some of your quota (up to two search terms, about two pages each), so search deliberately. Which sites appear is up to the service; the app can't guarantee a given one. Jobs found this way are apply-on-site only (no automatic form filling).
- **LinkedIn, Naukri, Indeed, Glassdoor, Foundit and Google Jobs** have no public API and forbid automated scraping, so this app never scrapes them directly; the services above are the legitimate route to their listings. The Jobs page also has one-click links that open each site's search with your role, location and level filled in. Apply there and bring the job in with **+ Add job manually** (you can paste a link for company pages), or use **I applied there** on any listed job to track one you applied to yourself.
- **Apply for me (Greenhouse, Lever, Ashby jobs).** In **Review & apply**, *Apply for me in Chrome* opens the company's real application form in a Chrome window, fills it from your **Apply profile** (header button: name, phone, links, notice period, work authorisation, your own question→answer pairs) and attaches the resume you checked in step 1. It never ticks legal or consent boxes, never invents answers (a question is answered only from your profile; unknown ones are listed and left for you), and does not try to get past captchas or verification codes: it hands that to you in the same window. If you tick *Also press Submit for me*, it submits only when every required question was answered and no check is pending. It then watches for the company's confirmation page and only then marks the job **Applied** (with a screenshot in `backend/data/applications/`). A safety cap allows 10 automatic applications per day (`JOBDASH_AUTO_APPLY_DAILY_CAP`). Requires Google Chrome and a desktop session; one application at a time. Jobs on other sites (Adzuna results, Workable, Workday, LinkedIn, etc.) can't be filled automatically: use *Apply on site*.
- **Every job has an Apply on site ↗ button** that opens the original posting, so you can apply yourself instead of using the tailored-resume flow.
- **Roles and levels:** pick a role (including SRE, Member of Technical Staff, Security, Embedded and Technical Program Manager) or type your own title keywords, for example `sre, solutions architect`, which override the role.

## Notes

- **Submission is assisted, with you in control.** For Greenhouse, Lever and Ashby jobs the app can fill the form in Chrome and, only if you opt in per application, press Submit; captchas, verification codes, consent boxes and questions it has no saved answer for always come back to you. Everything else opens the company's page for you to submit. Nothing is marked applied without a seen confirmation page or your click.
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
