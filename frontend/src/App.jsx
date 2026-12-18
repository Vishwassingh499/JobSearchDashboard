import React, { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import Dashboard from './pages/Dashboard.jsx'
import Jobs from './pages/Jobs.jsx'
import Applications from './pages/Applications.jsx'
import Resume from './pages/Resume.jsx'
import GmailDialog from './pages/GmailDialog.jsx'
import AiDialog from './pages/AiDialog.jsx'

const TABS = ['Dashboard', 'Jobs', 'Applications', 'Resume']

export default function App() {
  const [tab, setTab] = useState('Dashboard')
  const [status, setStatus] = useState(null)
  const [toast, setToast] = useState(null)
  const [gmailOpen, setGmailOpen] = useState(false)
  const [aiOpen, setAiOpen] = useState(false)

  const refreshStatus = useCallback(() => api('/status').then(setStatus).catch(() => {}), [])
  useEffect(() => { refreshStatus() }, [refreshStatus])

  const notify = useCallback((msg, error = false) => {
    setToast({ msg, error })
    setTimeout(() => setToast(null), 5000)
  }, [])

  const ctx = { notify, status, refreshStatus, go: setTab, connectGmail: () => setGmailOpen(true), connectAi: () => setAiOpen(true) }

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
          <button className={`badge ${status?.ai_enabled ? 'ok' : 'warn'}`} onClick={() => setAiOpen(true)} title={status?.ai_enabled ? `${status.ai_provider} / ${status.ai_model}` : 'Click to connect an AI provider'}>
            AI: {status?.ai_enabled ? `${status.ai_provider} on` : 'off (basic mode)'}
          </button>
          <button className={`badge ${status?.gmail_configured ? 'ok' : 'warn'}`} onClick={() => setGmailOpen(true)} title={status?.gmail_configured ? `Connected as ${status.gmail_user}` : 'Click to connect Gmail'}>
            Gmail: {status?.gmail_configured ? 'connected' : 'connect'}
          </button>
        </div>
      </header>
      {gmailOpen && <GmailDialog status={status} notify={notify} onClose={() => setGmailOpen(false)} onChanged={refreshStatus} />}
      {aiOpen && <AiDialog status={status} notify={notify} onClose={() => setAiOpen(false)} onChanged={refreshStatus} />}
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
