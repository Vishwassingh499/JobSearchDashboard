import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import { Score } from '../components.jsx'

const List = ({ title, items, cls }) =>
  items?.length ? (<><h3>{title}</h3><ul className={cls}>{items.map((i, n) => <li key={n}>{i}</li>)}</ul></>) : null

export default function Resume({ notify, refreshStatus, connectAi }) {
  const [resume, setResume] = useState(undefined)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)

  const load = () => api('/resume').then((r) => { setResume(r); setText(r?.text || '') })
  useEffect(() => { load() }, [])

  const upload = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    setBusy(true)
    try {
      const r = await api('/resume', { method: 'POST', form })
      setResume(r); setText(r.text); refreshStatus(); notify('Resume analysed')
    } catch (err) { notify(err.message, true) } finally { setBusy(false); e.target.value = '' }
  }
  const act = async (fn, msg) => {
    setBusy(true)
    try { const r = await fn(); setResume(r); notify(msg) } catch (err) { notify(err.message, true) } finally { setBusy(false) }
  }

  if (resume === undefined) return <p>Loading…</p>
  const a = resume?.analysis

  return (
    <div className="two-col">
      <section className="panel">
        <div className="row">
          <h2>Your resume {resume && <small className="muted">({resume.filename})</small>}</h2>
          <label className="button">{busy ? 'Working…' : resume ? 'Replace' : 'Upload (PDF, DOCX, TXT)'}
            <input type="file" accept=".pdf,.docx,.txt,.md" hidden onChange={upload} disabled={busy} />
          </label>
        </div>
        {resume ? (
          <>
            <p className={`small ${resume.format_kind === 'text' ? 'error-text' : 'muted'}`}>
              {resume.format_kind === 'docx' ? '✓ ' : resume.format_kind === 'pdf' ? '≈ ' : '⚠ '}{resume.format_note}
            </p>
            <textarea className="editor" rows="28" value={text} readOnly={resume.format_kind !== 'text'} onChange={(e) => setText(e.target.value)} />
            {resume.format_kind !== 'text' && <p className="muted small">This is the text read from your file, used for matching and AI. To change it, edit your file and upload it again so the formatting stays in sync.</p>}
            <div className="row gap">
              {resume.format_kind === 'text' && <button disabled={busy || text === resume.text} onClick={() => act(() => api('/resume', { method: 'PUT', body: { text } }), 'Saved')}>Save edits</button>}
              <button className="secondary" disabled={busy} onClick={() => act(() => api('/resume/analyze', { method: 'POST' }), 'Re-analysed')}>Re-analyse</button>
            </div>
          </>
        ) : <p className="muted">Upload your base resume. Tailored versions are generated per job and never overwrite it.</p>}
      </section>

      <section className="panel">
        <h2>Analysis</h2>
        {!a ? <p className="muted">Nothing to analyse yet.</p> : (
          <>
            <p>Overall score <Score value={a.score} /> {!a.ai_used && <span className="muted"> (basic checks. <a onClick={connectAi}>Connect an AI provider</a> for a deeper review)</span>}</p>
            {a.ai_error && <p className="error-text">AI error: {a.ai_error}</p>}
            <List title="Strengths" items={a.strengths} cls="good" />
            <List title="Issues" items={a.issues} cls="bad" />
            <List title="Suggestions" items={a.suggestions} />
            <h3>Detected skills</h3>
            <div>{(a.skills || []).map((s) => <span key={s} className="tag ok">{s}</span>)}</div>
          </>
        )}
      </section>
    </div>
  )
}
