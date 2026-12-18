import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { Salary, Score, StatusPill, downloadFile, fmtDate } from '../components.jsx'
import PrepDialog from './PrepDialog.jsx'

const MANUAL_STATUSES = ['applied', 'acknowledged', 'assessment', 'interview', 'offer', 'rejected', 'withdrawn']

export default function Applications({ notify, connectAi, openProfile }) {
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
          <thead><tr><th>Match</th><th>Company</th><th>Role</th><th>Status</th><th>Applied</th><th>Links</th></tr></thead>
          <tbody>
            {shown.map((a) => (
              <tr key={a.id} className="clickable" onClick={() => setOpen(a.id)}>
                <td><Score value={a.suggestions.match_score ?? a.match_score} /></td>
                <td>{a.company}</td><td>{a.title}</td><td><StatusPill status={a.status} /></td><td>{fmtDate(a.applied_at)}</td>
                <td className="nowrap" onClick={(e) => e.stopPropagation()}>
                  <a href={a.url} target="_blank" rel="noreferrer">Application page ↗</a><br />
                  <a onClick={() => downloadFile(`/api/applications/${a.id}/resume.docx`)}>Download resume</a>
                </td>
              </tr>
            ))}
            {!shown.length && <tr><td colSpan="6" className="muted">Nothing here yet.</td></tr>}
          </tbody>
        </table>
      </section>
      {open && <Detail id={open} notify={notify} connectAi={connectAi} openProfile={openProfile} onClose={() => { setOpen(null); load() }} />}
    </>
  )
}

function Detail({ id, notify, connectAi, openProfile, onClose }) {
  const [prepOpen, setPrepOpen] = useState(false)
  const [a, setA] = useState(null)
  const [resume, setResume] = useState('')
  const [cover, setCover] = useState('')
  const [edits, setEdits] = useState(null)
  const [notes, setNotes] = useState('')
  const [review, setReview] = useState(false)
  const [busy, setBusy] = useState(false)

  const apply = (data) => { setA(data); setResume(data.tailored_resume || ''); setCover(data.cover_note || ''); setEdits(data.edits); setNotes(data.notes || '') }
  useEffect(() => { api(`/applications/${id}`).then(apply) }, [id])

  if (!a) return null
  const isDraft = a.status === 'draft'
  const s = a.suggestions
  const patchEdit = (eid, patch) => setEdits((list) => list.map((e) => (e.id === eid ? { ...e, ...patch } : e)))

  const save = () => api(`/applications/${id}`, {
    method: 'PUT',
    body: edits === null
      ? { tailored_resume: resume, cover_note: cover }
      : { cover_note: cover, edits: edits.map(({ id: eid, new: text, accepted }) => ({ id: eid, new: text, accepted })) },
  })
  const download = async () => { await save(); downloadFile(`/api/applications/${id}/resume.docx`) }
  const saveNotes = async () => { apply(await api(`/applications/${id}`, { method: 'PUT', body: { notes } })); notify('Saved') }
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
        <p><StatusPill status={a.status} /> <a href={a.url} target="_blank" rel="noreferrer">Application page ↗</a> {s.match_score != null && <>Match <Score value={s.match_score} /></>}
          {a.salary && <> &nbsp;Salary: <Salary salary={a.salary} /></>} &nbsp;<button className="secondary" onClick={() => setPrepOpen(true)}>Interview prep</button></p>
        {isDraft ? (
          <p className="muted small">Not submitted yet. {a.can_auto_apply ? 'Use “Review & apply” to let the dashboard fill the form in Chrome, or submit it yourself.' : 'This site can’t be filled automatically, so you submit it on the company’s website and confirm it here.'} It only shows as applied once a confirmation page is seen or you confirm.</p>
        ) : (
          <div className="callout">
            <b>Submitted</b> on {fmtDate(a.applied_at)} (confirmed by you).{' '}
            <a href={a.url} target="_blank" rel="noreferrer">Application page ↗</a>{' · '}
            <a href={`https://mail.google.com/mail/u/0/#search/${encodeURIComponent(`"${a.company}" application`)}`} target="_blank" rel="noreferrer">Look for the confirmation email in Gmail ↗</a>
            <p className="muted small">Companies usually email a confirmation within minutes. If Gmail is connected, "Check Gmail for replies" on the Dashboard records it automatically and marks the status "Replied".</p>
            <label className="field"><span>Confirmation notes (reference number, confirmation link, email subject)</span>
              <textarea rows="2" value={notes} onChange={(e) => setNotes(e.target.value)} />
            </label>
            <button className="secondary" disabled={notes === (a.notes || '')} onClick={saveNotes}>Save notes</button>
          </div>
        )}
        {prepOpen && <PrepDialog jobId={a.job_id} notify={notify} connectAi={connectAi} onClose={() => setPrepOpen(false)} />}
        {review && <ReviewDialog a={a} id={id} save={save} notify={notify} openProfile={openProfile} accepted={edits ? edits.filter((e) => e.accepted).length : null} total={edits ? edits.length : null}
          onClose={() => setReview(false)} onDone={async () => { setReview(false); apply(await api(`/applications/${id}`)) }} />}
        {!s.ai_used && !s.tracked_only && <p className="muted">Basic mode: your content is not rewritten. Connect an AI provider (AI badge, top right) for tailoring. {s.ai_error && <span className="error-text">({s.ai_error})</span>}</p>}

        <div className="two-col">
          <div>
            {s.tracked_only ? (
              <p className="muted">You applied yourself on the original site, so no resume was tailored here. This entry is for tracking: statuses, notes and replies.</p>
            ) : edits === null ? (
              <>
                <h3>Tailored resume {isDraft ? '(editable)' : ''}</h3>
                <textarea className="editor" rows="22" value={resume} readOnly={!isDraft} onChange={(e) => setResume(e.target.value)} />
              </>
            ) : (
              <>
                <h3>Proposed edits ({edits.filter((e) => e.accepted).length} of {edits.length} selected)</h3>
                <p className="muted small">
                  Your resume's formatting is untouched: fonts, bold text, bullets, spacing and layout stay exactly as in your file. Only the wording of the lines below changes.
                  {a.format_kind === 'pdf' && ' Your PDF was converted to Word for editing, so check the downloaded file before sending.'}
                </p>
                {s.dropped_edits > 0 && <p className="muted small">{s.dropped_edits} suggested rewrite(s) were blocked because they would change your layout or add facts that are not on your resume.</p>}
                {!edits.length && <p className="muted">No rewrites proposed. Your resume will be sent exactly as you uploaded it.</p>}
                {edits.map((e) => (
                  <div key={e.id} className={`edit-card ${e.accepted ? '' : 'off'}`}>
                    <label className="check">
                      <input type="checkbox" checked={e.accepted} disabled={!isDraft} onChange={(ev) => patchEdit(e.id, { accepted: ev.target.checked })} />
                      <b>{e.section || 'Resume'}</b>
                    </label>
                    <div className="old">{e.old}</div>
                    <textarea rows="2" value={e.new} readOnly={!isDraft} onChange={(ev) => patchEdit(e.id, { new: ev.target.value })} />
                    {e.reason && <small className="muted">{e.reason}</small>}
                  </div>
                ))}
              </>
            )}
            {!s.tracked_only && (
              <>
                <h3>Cover note</h3>
                <textarea rows="5" value={cover} readOnly={!isDraft} onChange={(e) => setCover(e.target.value)} />
              </>
            )}
          </div>
          <div>
            {edits === null && !s.tracked_only && (
              <>
                <h3>What changed</h3>
                <ul>{(s.changes || []).map((c, i) => <li key={i}><b>{c.section}:</b> {c.change}<br /><small className="muted">{c.reason}</small></li>)}
                  {!s.changes?.length && <li className="muted">No changes</li>}</ul>
              </>
            )}
            {!s.tracked_only && <><h3>Suggestions for you</h3>
              <ul>{(s.suggestions || []).map((t, i) => <li key={i}>{t}</li>)}</ul></>}
            {!!s.missing_skills?.length && <><h3>Skills the job wants that your resume lacks</h3>
              <div>{s.missing_skills.map((m) => <span key={m} className="tag miss">{m}</span>)}</div></>}
            <h3>History</h3>
            <ul className="timeline">{a.events.map((e, i) => <li key={i}><b>{e.kind}</b> - {e.note} <small className="muted">{fmtDate(e.ts)}</small></li>)}</ul>
          </div>
        </div>

        <div className="row gap footer">
          {isDraft ? (
            <>
              <button disabled={busy} onClick={() => save().then(() => setReview(true))}>Review &amp; apply…</button>
              <button className="secondary" disabled={busy} onClick={() => save().then(() => notify('Saved'))}>Save draft</button>
              <button className="secondary" disabled={busy} onClick={download}>Download resume to check (.docx)</button>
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

// Applying: either the dashboard fills the form in Chrome, or you submit it yourself. Nothing is marked as applied until the company's
// confirmation page is seen (automatic) or you say you submitted it (manual).
const AUTO_DONE = ['confirmed', 'failed', 'closed', 'stopped', 'timed_out']

function ReviewDialog({ a, id, save, notify, openProfile, accepted, total, onClose, onDone }) {
  const [downloaded, setDownloaded] = useState(false)
  const [checked, setChecked] = useState(false)
  const [opened, setOpened] = useState(false)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [submitForMe, setSubmitForMe] = useState(false)
  const [auto, setAuto] = useState(null)

  const running = auto && !AUTO_DONE.includes(auto.state) && auto.state !== 'idle'
  useEffect(() => { api(`/applications/${id}/auto-apply`).then(setAuto).catch(() => {}) }, [id])
  useEffect(() => {
    if (!running) return undefined
    const t = setInterval(async () => {
      const s = await api(`/applications/${id}/auto-apply`).catch(() => null)
      if (!s) return
      setAuto(s)
      if (s.state === 'confirmed') { notify('The company’s page confirmed your application. Marked as applied.'); onDone() }
    }, 2000)
    return () => clearInterval(t)
  }, [running, id])

  const startAuto = async () => {
    setBusy(true)
    try {
      await save()
      setAuto(await api(`/applications/${id}/auto-apply`, { method: 'POST', body: { submit: submitForMe } }))
    } catch (e) { notify(e.message, true) } finally { setBusy(false) }
  }
  const stopAuto = async () => { await api(`/applications/${id}/auto-apply/stop`, { method: 'POST' }); setAuto({ ...auto, state: 'stopped', message: 'Stopped.' }) }

  const download = async () => {
    await save()
    downloadFile(`/api/applications/${id}/resume.docx`)
    setDownloaded(true)
  }
  const openPage = () => {
    window.open(a.url, '_blank', 'noopener')
    api(`/applications/${id}/start`, { method: 'POST' }).catch(() => {})
    setOpened(true)
  }
  const submitted = async () => {
    setBusy(true)
    try {
      await api(`/applications/${id}/approve`, { method: 'POST', body: { note } })
      notify('Marked as applied. Watch your email for a confirmation from the company.')
      onDone()
    } catch (e) { notify(e.message, true); setBusy(false) }
  }

  return (
    <div className="modal" onClick={onClose}>
      <div className="dialog" onClick={(e) => e.stopPropagation()}>
        <div className="row">
          <h2>Apply to {a.company}</h2>
          <button className="link" onClick={onClose}>Close ✕</button>
        </div>
        <p className="muted small">The dashboard can fill the company's form for you in Chrome, or you can submit it yourself. Either way it records "Applied" only once it has seen the company's confirmation page or you tell it you submitted.</p>

        <h3>1. Download and check your resume</h3>
        <p className="small">{total === null ? 'Your tailored resume as a Word file.' : `Your original resume with ${accepted} of ${total} proposed edits applied; the formatting is untouched.`}</p>
        <button className="secondary" onClick={download}>{downloaded ? 'Download again' : 'Download resume (.docx)'}</button>
        <label className="check" style={{ marginTop: 8 }}>
          <input type="checkbox" checked={checked} disabled={!downloaded} onChange={(e) => setChecked(e.target.checked)} />
          I opened it and checked the wording and formatting
        </label>

        <h3>2. Apply</h3>
        {a.can_auto_apply ? (
          <div className="auto-box">
            <b>Apply for me in Chrome</b>
            <p className="muted small">
              Opens {a.company}'s real application form in a Chrome window, fills it from your <button className="link" onClick={openProfile}>apply profile</button> and
              attaches the resume above (with your accepted edits). It never ticks legal or consent boxes, never invents answers, and can't get past captchas or
              verification codes: anything it can't do is left for you in that window, and it keeps watching for the confirmation page.
            </p>
            <label className="check">
              <input type="checkbox" checked={submitForMe} disabled={running} onChange={(e) => setSubmitForMe(e.target.checked)} />
              Also press Submit for me when every question was answered
            </label>
            {!running && <button disabled={!checked || busy} onClick={startAuto}>{busy ? 'Starting…' : auto && auto.state !== 'idle' ? 'Run again' : 'Apply for me'}</button>}
            {running && <button className="secondary" onClick={stopAuto}>Stop</button>}
            {!checked && <p className="muted small">Tick the check in step 1 first.</p>}
            {auto && auto.state !== 'idle' && (
              <div className={`auto-status ${auto.state}`}>
                <b>{({ starting: 'Starting', filling: 'Filling in the form', ready_for_you: 'Your turn in Chrome', submitting: 'Submitting', confirmed: 'Confirmed', failed: 'Failed', closed: 'Window closed', stopped: 'Stopped', timed_out: 'Timed out' })[auto.state] || auto.state}</b>
                <div>{auto.message}</div>
                {!!auto.filled?.length && <small className="muted">Filled: {auto.filled.join(', ')}</small>}
                {!!auto.needs?.length && <ul>{auto.needs.map((n) => <li key={n}>{n}</li>)}</ul>}
              </div>
            )}
          </div>
        ) : (
          <p className="muted small">Automatic applying only works for jobs hosted on Greenhouse, Lever or Ashby. This one has to be submitted by you, below.</p>
        )}

        <b style={{ display: 'block', marginTop: 12 }}>{a.can_auto_apply ? 'Or apply yourself' : 'Apply yourself'}</b>
        <button className="secondary" disabled={!checked} onClick={openPage}>{opened ? 'Open the application page again ↗' : 'Open the application page ↗'}</button>
        <p className="muted small">Attach the file you downloaded and submit the form. Keep any confirmation page or reference number.</p>

        <h3>3. Confirm it's submitted (only if you applied yourself)</h3>
        <label className="field"><span>Confirmation (optional: reference number, confirmation link or email subject)</span>
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Application #48213" />
        </label>
        <button disabled={!opened || busy} onClick={submitted}>{busy ? 'Saving…' : "I've submitted it"}</button>
        <p className="muted small">The company's confirmation email is your proof. With Gmail connected, "Check Gmail for replies" finds it automatically.</p>
      </div>
    </div>
  )
}
