import React, { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import Dashboard from './pages/Dashboard.jsx'
import Jobs from './pages/Jobs.jsx'
import Applications from './pages/Applications.jsx'
import Resume from './pages/Resume.jsx'
import GmailDialog from './pages/GmailDialog.jsx'
import AiDialog from './pages/AiDialog.jsx'
import ApplyProfileDialog from './pages/ApplyProfileDialog.jsx'

const TABS = ['Dashboard', 'Jobs', 'Applications', 'Resume']

export default function App() {
  const [tab, setTab] = useState('Dashboard')
  const [status, setStatus] = useState(null)
  const [toast, setToast] = useState(null)
  const [gmailOpen, setGmailOpen] = useState(false)
  const [aiOpen, setAiOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'light')

  useEffect(() => { document.documentElement.dataset.theme = theme }, [theme])
  useEffect(() => {
    // Follow the system setting until the user picks a theme explicitly.
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (e) => { if (!localStorage.getItem('theme')) setTheme(e.matches ? 'dark' : 'light') }
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark'
    localStorage.setItem('theme', next)
    setTheme(next)
  }

  const refreshStatus = useCallback(() => api('/status').then(setStatus).catch(() => {}), [])
  useEffect(() => { refreshStatus() }, [refreshStatus])

  const notify = useCallback((msg, error = false) => {
    setToast({ msg, error })
    setTimeout(() => setToast(null), 5000)
  }, [])

  const ctx = { notify, status, refreshStatus, go: setTab, connectGmail: () => setGmailOpen(true), connectAi: () => setAiOpen(true), openProfile: () => setProfileOpen(true) }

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
          <button className="theme-toggle" onClick={toggleTheme} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`} title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}>
            {theme === 'dark' ? '☀️ Light' : '🌙 Dark'}
          </button>
          <button className="badge" onClick={() => setProfileOpen(true)} title="What the dashboard types into application forms when it applies for you">
            Apply profile
          </button>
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
      {profileOpen && <ApplyProfileDialog notify={notify} onClose={() => setProfileOpen(false)} />}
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
