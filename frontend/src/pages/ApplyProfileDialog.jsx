import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

const TEXT = [
  ['first_name', 'First name', true], ['last_name', 'Last name', true], ['email', 'Email', true], ['phone', 'Phone (with country code)', true],
  ['country', 'Country', false], ['location', 'Current city', false], ['linkedin', 'LinkedIn URL', false], ['github', 'GitHub URL', false],
  ['portfolio', 'Portfolio / website', false], ['current_company', 'Current company', false], ['notice_period', 'Notice period', false],
  ['current_ctc', 'Current CTC', false], ['expected_ctc', 'Expected CTC', false], ['how_heard', 'How did you hear about us?', false],
]
const YESNO = [
  ['work_authorized', 'Authorised to work in the job’s country?'], ['needs_sponsorship', 'Need visa sponsorship?'],
  ['willing_relocate', 'Willing to relocate?'], ['previously_employed', 'Worked at that company before?'],
]

export default function ApplyProfileDialog({ onClose, notify }) {
  const [p, setP] = useState(null)
  const [required, setRequired] = useState([])
  const [cap, setCap] = useState(10)
  const [busy, setBusy] = useState(false)

  useEffect(() => { api('/apply-profile').then((r) => { setP(r.profile); setRequired(r.required); setCap(r.daily_cap) }) }, [])
  if (!p) return null

  const set = (k, v) => setP({ ...p, [k]: v })
  const setAnswer = (i, patch) => set('answers', p.answers.map((a, j) => (j === i ? { ...a, ...patch } : a)))
  const save = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      await api('/apply-profile', { method: 'PUT', body: p })
      notify('Apply profile saved')
      onClose()
    } catch (err) { notify(err.message, true); setBusy(false) }
  }

  return (
    <div className="modal" onClick={onClose}>
      <form className="dialog" onClick={(e) => e.stopPropagation()} onSubmit={save}>
        <div className="row">
          <h2>Apply profile</h2>
          <button type="button" className="link" onClick={onClose}>Close ✕</button>
        </div>
        <p className="muted small">
          What the dashboard types into application forms when it applies for you. Stored only on this computer. It never guesses: a question is answered only from
          this page, and anything not covered here (plus legal or consent tick-boxes) is left for you in the Chrome window.
        </p>
        <div className="grid2">
          {TEXT.map(([k, label, req]) => (
            <label key={k} className="field"><span>{label}{req ? ' *' : ''}</span>
              <input value={p[k] || ''} required={req && required.includes(k)} onChange={(e) => set(k, e.target.value)} />
            </label>
          ))}
          {YESNO.map(([k, label]) => (
            <label key={k} className="field"><span>{label}</span>
              <select value={p[k] || ''} onChange={(e) => set(k, e.target.value)}>
                <option value="">Don’t answer for me</option><option>Yes</option><option>No</option>
              </select>
            </label>
          ))}
        </div>
        <label className="check"><input type="checkbox" checked={!!p.eeo_decline} onChange={(e) => set('eeo_decline', e.target.checked)} />
          Choose “decline to self-identify” for voluntary diversity questions (gender, race, veteran, disability)</label>
        <label className="check"><input type="checkbox" checked={!!p.fill_cover_note} onChange={(e) => set('fill_cover_note', e.target.checked)} />
          Paste my cover note into “cover letter” fields</label>

        <h3>Your own answers</h3>
        <p className="muted small">If a question’s text contains the words on the left, the answer on the right is typed in. Example: “notice period” → “30 days”.</p>
        {p.answers.map((a, i) => (
          <div key={i} className="row gap" style={{ marginBottom: 6 }}>
            <input placeholder="question contains…" value={a.match} onChange={(e) => setAnswer(i, { match: e.target.value })} />
            <input placeholder="answer" value={a.answer} onChange={(e) => setAnswer(i, { answer: e.target.value })} />
            <button type="button" className="link" onClick={() => set('answers', p.answers.filter((_, j) => j !== i))}>Remove</button>
          </div>
        ))}
        <button type="button" className="secondary" onClick={() => set('answers', [...p.answers, { match: '', answer: '' }])}>+ Add answer</button>

        <p className="muted small">Safety limit: at most {cap} automatic applications per day.</p>
        <div className="row gap footer"><button disabled={busy}>{busy ? 'Saving…' : 'Save'}</button></div>
      </form>
    </div>
  )
}
