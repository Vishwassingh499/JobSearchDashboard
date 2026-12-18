import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { StatusPill, fmtDate } from '../components.jsx'

const FUNNEL = ['applied', 'acknowledged', 'assessment', 'interview', 'offer', 'rejected']

export default function Dashboard({ notify, status, go, connectGmail }) {
  const [stats, setStats] = useState(null)
  const [apps, setApps] = useState([])
  const [syncing, setSyncing] = useState(false)

  const load = useCallback(() => {
    api('/stats').then(setStats)
    api('/applications').then(setApps)
  }, [])
  useEffect(load, [load])

  const sync = async () => {
    setSyncing(true)
    try {
      const r = await api('/mail/sync', { method: 'POST' })
      notify(`Scanned ${r.scanned} emails, ${r.updates} application update(s)`)
      load()
    } catch (e) { notify(e.message, true) } finally { setSyncing(false) }
  }

  if (!stats) return <p>Loading…</p>
  const max = Math.max(1, ...FUNNEL.map((s) => stats.by_status[s]))

  return (
    <>
      {!status?.has_resume && (
        <div className="callout">Start by <a onClick={() => go('Resume')}>uploading your resume</a>, then find jobs.</div>
      )}
      <div className="cards">
        <div className="card"><b>{stats.total_jobs}</b><span>Jobs found</span></div>
        <div className="card"><b>{stats.by_status.draft}</b><span>Drafts to review</span></div>
        <div className="card"><b>{stats.applied}</b><span>Applied</span></div>
        <div className="card"><b>{stats.replied}</b><span>Companies replied</span></div>
        <div className="card"><b>{stats.response_rate}%</b><span>Response rate</span></div>
      </div>

      <section className="panel">
        <h2>Pipeline</h2>
        {FUNNEL.map((s) => (
          <div className="bar-row" key={s}>
            <StatusPill status={s} />
            <div className="bar"><div className={`fill s-${s}`} style={{ width: `${(stats.by_status[s] / max) * 100}%` }} /></div>
            <span>{stats.by_status[s]}</span>
          </div>
        ))}
      </section>

      <section className="panel">
        <div className="row">
          <h2>Applications</h2>
          {status?.gmail_configured
            ? <button onClick={sync} disabled={syncing}>{syncing ? 'Checking inbox…' : 'Check Gmail for replies'}</button>
            : <button onClick={connectGmail}>Connect Gmail to track replies</button>}
        </div>
        <table>
          <thead><tr><th>Company</th><th>Role</th><th>Applied</th><th>Status</th><th>Last update</th></tr></thead>
          <tbody>
            {apps.map((a) => (
              <tr key={a.id} onClick={() => go('Applications')} className="clickable">
                <td>{a.company}</td><td onClick={(e) => e.stopPropagation()}><a href={a.url} target="_blank" rel="noreferrer">{a.title} ↗</a></td><td>{fmtDate(a.applied_at)}</td>
                <td><StatusPill status={a.status} /></td>
                <td>{a.events.length ? `${a.events[a.events.length - 1].note}` : ''}</td>
              </tr>
            ))}
            {!apps.length && <tr><td colSpan="5" className="muted">No applications yet. Find jobs and prepare a draft.</td></tr>}
          </tbody>
        </table>
      </section>
    </>
  )
}
