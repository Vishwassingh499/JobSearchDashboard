import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { Salary, Score, StatusPill, fmtDate } from '../components.jsx'
import PrepDialog from './PrepDialog.jsx'

const MANUAL_STATUSES = ['applied', 'acknowledged', 'assessment', 'interview', 'offer', 'rejected', 'withdrawn']

export default function Applications({ notify, connectAi }) {
  const [apps, setApps] = useState([])
  const [open, setOpen] = useState(null)
  const [filter, setFilter] = useState('all')

  const load = useCallback(() => api('/applications').then(setApps), [])
  useEffect(() => { load() }, [load])

  const shown = apps.filter((a) => filter === 'all' || a.status === filter)

  return (
    <>
      <section className="panel">
        <div className="row">
          <h2>Applications</h2>
          <label className="field inline"><span>Filter</span>
            <select value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="all">All</option>
              {['draft', ...MANUAL_STATUSES].map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
        </div>
        <table>
          <thead><tr><th>Match</th><th>Company</th><th>Role</th><th>Status</th><th>Applied</th></tr></thead>
          <tbody>
            {shown.map((a) => (
              <tr key={a.id} className="clickable" onClick={() => setOpen(a.id)}>
                <td><Score value={a.suggestions.match_score ?? a.match_score} /></td>
                <td>{a.company}</td><td>{a.title}</td><td><StatusPill status={a.status} /></td><td>{fmtDate(a.applied_at)}</td>
              </tr>
            ))}
            {!shown.length && <tr><td colSpan="5" className="muted">Nothing here yet.</td></tr>}
          </tbody>
        </table>
      </section>
      {open && <Detail id={open} notify={notify} connectAi={connectAi} onClose={() => { setOpen(null); load() }} />}
    </>
  )
}

function Detail({ id, notify, connectAi, onClose }) {
  const [prepOpen, setPrepOpen] = useState(false)
  const [a, setA] = useState(null)
  const [resume, setResume] = useState('')
  const [cover, setCover] = useState('')
  const [busy, setBusy] = useState(false)

  const apply = (data) => { setA(data); setResume(data.tailored_resume || ''); setCover(data.cover_note || '') }
  useEffect(() => { api(`/applications/${id}`).then(apply) }, [id])

  if (!a) return null
  const isDraft = a.status === 'draft'
  const s = a.suggestions

  const save = () => api(`/applications/${id}`, { method: 'PUT', body: { tailored_resume: resume, cover_note: cover } })
  const approve = async () => {
    setBusy(true)
    try {
      await save()
      const r = await api(`/applications/${id}/approve`, { method: 'POST' })
      window.open(r.resume_url, '_blank')
      window.open(r.apply_url, '_blank')
      notify('Marked as applied. Attach the downloaded resume on the company page and submit.')
      apply(await api(`/applications/${id}`))
    } catch (e) { notify(e.message, true) } finally { setBusy(false) }
  }
  const setStatus = async (status) => apply(await api(`/applications/${id}/status`, { method: 'POST', body: { status } }))
  const remove = async () => {
    if (!confirm('Delete this application?')) return
    await api(`/applications/${id}`, { method: 'DELETE' }); onClose()
  }

  return (
    <div className="modal" onClick={onClose}>
      <div className="dialog wide" onClick={(e) => e.stopPropagation()}>
        <div className="row">
          <h2>{a.title} <small className="muted">@ {a.company}</small></h2>
          <button className="link" onClick={onClose}>Close ✕</button>
        </div>
        <p><StatusPill status={a.status} /> <a href={a.url} target="_blank" rel="noreferrer">Open job posting ↗</a> {s.match_score != null && <>Match <Score value={s.match_score} /></>}
          {a.salary && <> &nbsp;Salary: <Salary salary={a.salary} /></>} &nbsp;<button className="secondary" onClick={() => setPrepOpen(true)}>Interview prep</button></p>
        {prepOpen && <PrepDialog jobId={a.job_id} notify={notify} connectAi={connectAi} onClose={() => setPrepOpen(false)} />}
        {!s.ai_used && <p className="muted">Basic mode: your content is not rewritten. Connect an AI provider (AI badge, top right) for tailoring. {s.ai_error && <span className="error-text">({s.ai_error})</span>}</p>}

        <div className="two-col">
          <div>
            <h3>Tailored resume {isDraft ? '(editable)' : ''}</h3>
            <textarea className="editor" rows="22" value={resume} readOnly={!isDraft} onChange={(e) => setResume(e.target.value)} />
            <h3>Cover note</h3>
            <textarea rows="5" value={cover} readOnly={!isDraft} onChange={(e) => setCover(e.target.value)} />
          </div>
          <div>
            <h3>What changed</h3>
            <ul>{(s.changes || []).map((c, i) => <li key={i}><b>{c.section}:</b> {c.change}<br /><small className="muted">{c.reason}</small></li>)}
              {!s.changes?.length && <li className="muted">No changes</li>}</ul>
            <h3>Suggestions for you</h3>
            <ul>{(s.suggestions || []).map((t, i) => <li key={i}>{t}</li>)}</ul>
            {!!s.missing_skills?.length && <><h3>Skills the job wants that your resume lacks</h3>
              <div>{s.missing_skills.map((m) => <span key={m} className="tag miss">{m}</span>)}</div></>}
            <h3>History</h3>
            <ul className="timeline">{a.events.map((e, i) => <li key={i}><b>{e.kind}</b> - {e.note} <small className="muted">{fmtDate(e.ts)}</small></li>)}</ul>
          </div>
        </div>

        <div className="row gap footer">
          {isDraft ? (
            <>
              <button disabled={busy} onClick={approve}>{busy ? 'Working…' : 'Approve & apply'}</button>
              <button className="secondary" disabled={busy} onClick={() => save().then(() => notify('Saved'))}>Save draft</button>
            </>
          ) : (
            <>
              <a className="button secondary" href={`/api/applications/${id}/resume.docx`}>Download resume</a>
              <label className="field inline"><span>Update status</span>
                <select value={a.status} onChange={(e) => setStatus(e.target.value)}>
                  {MANUAL_STATUSES.map((x) => <option key={x}>{x}</option>)}
                </select>
              </label>
            </>
          )}
          <button className="danger" onClick={remove}>Delete</button>
        </div>
      </div>
    </div>
  )
}
