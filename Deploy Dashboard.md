# Deploy Dashboard

How to set up, run and refresh the Job Search Dashboard on a machine.

**Requirements:** Python 3.10+ and Node 18+. The backend install is large (about 400 MB) because PDF resumes are converted with `pdf2docx` (PyMuPDF, NumPy, OpenCV). If that package can't be installed on a machine, the app still runs; PDF resumes then fall back to plain text and tell you formatting can't be preserved. For **Apply for me in Chrome**, install Google Chrome on the machine that runs the backend (Playwright drives your installed Chrome; no extra browser download is needed).

## First-time setup

```bash
git clone https://github.com/Vishwassingh499/JobSearchDashboard.git
cd JobSearchDashboard

# 1. Build the frontend
cd frontend && npm install && npm run build && cd ..

# 2. Backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

Then open http://localhost:8000.

- **Windows:** use `.venv\Scripts\pip` and `.venv\Scripts\uvicorn` instead of `.venv/bin/...`, and `py -m venv .venv` if `python3` isn't found.
- **Resume, jobs and applications** are stored in `backend/data/` and survive restarts and rebuilds. Don't delete that folder.

## Starting the dashboard again later

```bash
cd JobSearchDashboard/backend
.venv/bin/uvicorn app.main:app --port 8000
```

Stop it with Ctrl+C.

## Refreshing after a change

| What changed | What to run |
|---|---|
| Frontend (`frontend/src`) | `cd frontend && npm run build`, then hard-refresh the browser (Cmd+Shift+R). No server restart needed. |
| Backend (`backend/app`) | Stop the server (Ctrl+C) and start it again. |
| `frontend/package.json` | `cd frontend && npm install && npm run build` |
| `backend/requirements.txt` | `cd backend && .venv/bin/pip install -r requirements.txt`, then restart the server. |

### Auto-restart the backend

```bash
cd backend
.venv/bin/uvicorn app.main:app --port 8000 --reload
```

The server restarts itself whenever a backend file changes.

### Development mode (no manual builds)

Use two terminals:

```bash
# Terminal 1: backend with auto-restart
cd backend && .venv/bin/uvicorn app.main:app --port 8000 --reload

# Terminal 2: frontend with live updates
cd frontend && npm install && npm run dev
```

Open http://localhost:5173 (not 8000) in this mode. Frontend edits show up instantly.

## Updating a machine to the latest version

```bash
cd JobSearchDashboard
git pull
cd frontend && npm install && npm run build && cd ..
cd backend && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

## Troubleshooting

- **`{"detail":"Not Found"}` at http://localhost:8000/:** the frontend hasn't been built. Run `cd frontend && npm install && npm run build`, then restart the backend. The backend only looks for the build when it starts.
- **`/api/...` works but the page is blank or old:** run `npm run build` again and hard-refresh the browser.
- **Port 8000 already in use:** stop the other server, or start this one on another port, for example `--port 8001`.
- **Certificate errors fetching jobs on a company network:** the app uses the operating system's trusted certificates, so install the company certificate in your system trust store.
- **Gmail won't connect:** some company networks block Gmail's IMAP connection (`imap.gmail.com:993`). Try another network.
- **"Apply for me" says Chrome wasn't found or fails to start:** install Google Chrome, and run the backend on the machine you're sitting at (the Chrome window opens on the backend's desktop, so it won't work on a remote server). Set `JOBDASH_CHROME_CHANNEL=msedge` to use Edge instead.
