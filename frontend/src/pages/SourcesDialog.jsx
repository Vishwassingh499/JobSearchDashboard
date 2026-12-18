import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

const GROUPS = [['greenhouse', 'Greenhouse'], ['lever', 'Lever'], ['ashby', 'Ashby']]

export default function SourcesDialog({ onClose, onChanged, notify }) {
  const [data, setData] = useState(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { api('/sources').then(setData) }, [])

  const add = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await api('/sources/add', { method: 'POST', body: { text } })
      setData((d) => ({ ...d, boards: r.boards }))
      notify('Added ' + r.added.map((a) => `${a.slug} on ${a.board} (${a.jobs} openings)`).join(', ') + '. Search again to include it.')
      setText(''); onChanged()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  const remove = async (ats, slug) => {
    const r = await api(`/sources/${ats}/${encodeURIComponent(slug)}`, { method: 'DELETE' })
    setData((d) => ({ ...d, boards: r.boards })); onChanged()
  }

  if (!data) return null
  const total = GROUPS.reduce((n, [k]) => n + (data.boards[k]?.length || 0), 0)

  return (
    <div className="modal" onClick={onClose}>
      <div className="dialog wide" onClick={(e) => e.stopPropagation()}>
        <div className="row">
          <h2>Companies searched <small className="muted">({total})</small></h2>
          <button className="link" onClick={onClose}>Close ✕</button>
        </div>
        <p className="muted">
          Many companies publish their openings on Greenhouse, Lever or Ashby. The dashboard reads those boards directly. Add any company by pasting its careers link
          (for example <code>boards.greenhouse.io/stripe</code>, <code>jobs.lever.co/paytm</code> or <code>jobs.ashbyhq.com/openai</code>) or just typing its name.
          If a company's careers page uses one of these, the link is usually what the "Apply" button opens.
        </p>
        <form className="row gap" onSubmit={add}>
          <input style={{ flex: 1 }} value={text} onChange={(e) => setText(e.target.value)} placeholder="Careers link or company name" required />
          <button type="submit" disabled={busy}>{busy ? 'Checking…' : 'Add company'}</button>
        </form>
        {error && <p className="error-text">{error}</p>}

        {GROUPS.map(([key, label]) => (
          <div key={key}>
            <h3>{label} ({data.boards[key]?.length || 0})</h3>
            <div className="chips">
              {(data.boards[key] || []).map((slug) => (
                <span key={slug} className="chip on">{slug}<button className="link x" title="Remove" onClick={() => remove(key, slug)}>✕</button></span>
              ))}
              {!(data.boards[key] || []).length && <span className="muted">None</span>}
            </div>
          </div>
        ))}
        <h3>Always-on remote job boards</h3>
        <p className="muted small">{data.feeds.join(', ')}. Pick one in the "Job source" filter to search only that board.</p>
      </div>
    </div>
  )
}
