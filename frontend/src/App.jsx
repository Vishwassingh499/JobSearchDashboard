import React, { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import Dashboard from './pages/Dashboard.jsx'
import Jobs from './pages/Jobs.jsx'
import Applications from './pages/Applications.jsx'
import Resume from './pages/Resume.jsx'

const TABS = ['Dashboard', 'Jobs', 'Applications', 'Resume']

export default function App() {
  const [tab, setTab] = useState('Dashboard')
  const [status, setStatus] = useState(null)
  const [toast, setToast] = useState(null)

  const refreshStatus = useCallback(() => api('/status').then(setStatus).catch(() => {}), [])
  useEffect(() => { refreshStatus() }, [refreshStatus])

  const notify = useCallback((msg, error = false) => {
    setToast({ msg, error })
    setTimeout(() => setToast(null), 5000)
  }, [])

  const ctx = { notify, status, refreshStatus, go: setTab }

  return (
    <div className="app">
      <header>
        <h1>Job Search Dashboard</h1>
        <nav>
          {TABS.map((t) => (
            <button key={t} className={t === tab ? 'active' : ''} onClick={() => setTab(t)}>{t}</button>
          ))}
        </nav>
        <div className="badges">
          <span className={`badge ${status?.ai_enabled ? 'ok' : 'warn'}`} title="Set ANTHROPIC_API_KEY in backend/.env">
            AI: {status?.ai_enabled ? 'Claude on' : 'off (basic mode)'}
          </span>
          <span className={`badge ${status?.gmail_configured ? 'ok' : 'warn'}`} title="Set GMAIL_USER and GMAIL_APP_PASSWORD in backend/.env">
            Gmail: {status?.gmail_configured ? 'connected' : 'not set'}
          </span>
        </div>
      </header>
      {toast && <div className={`toast ${toast.error ? 'error' : ''}`}>{toast.msg}</div>}
      <main>
        {tab === 'Dashboard' && <Dashboard {...ctx} />}
        {tab === 'Jobs' && <Jobs {...ctx} />}
        {tab === 'Applications' && <Applications {...ctx} />}
        {tab === 'Resume' && <Resume {...ctx} />}
      </main>
    </div>
  )
}
