import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { Score, Select } from '../components.jsx'

export default function Jobs({ notify, status, go }) {
  const [opts, setOpts] = useState(null)
  const [settings, setSettings] = useState(null)
  const [jobs, setJobs] = useState([])
  const [busy, setBusy] = useState('')
  const [minScore, setMinScore] = useState(0)
  const [manual, setManual] = useState(null)
  const [dirty, setDirty] = useState(false)

  const loadJobs = useCallback(() => api(`/jobs?min_score=${minScore}`).then(setJobs), [minScore])
  useEffect(() => { api('/options').then(setOpts); api('/settings').then(setSettings) }, [])
  useEffect(() => { loadJobs() }, [loadJobs])

  const update = async (patch) => {
    const next = { ...settings, ...patch }
    setSettings(next)
    setDirty(true)
    await api('/settings', { method: 'PUT', body: patch })
    loadJobs()
  }
  const toggleLevel = (level) => {
    const has = settings.levels.includes(level)
    update({ levels: has ? settings.levels.filter((l) => l !== level) : [...settings.levels, level] })
  }

  const run = async (label, fn) => {
    setBusy(label)
    try { await fn() } catch (e) { notify(e.message, true) } finally { setBusy('') }
  }

  const search = () => run('search', async () => {
    const r = await api('/jobs/search', { method: 'POST' })
    setDirty(false)
    const failed = r.errors.length
    notify(`Fetched ${r.fetched} postings, ${r.found} match your filters` + (failed ? `. ${failed} source(s) failed: ${r.errors[0]}` : ''), failed > 0 && r.fetched === 0)
    await loadJobs()
  })
  const prepare = (id) => run(`p${id}`, async () => {
    await api(`/applications/prepare/${id}`, { method: 'POST' })
    notify('Draft ready - review it in Applications')
    await loadJobs()
  })
  const bulk = () => run('bulk', async () => {
    const r = await api('/applications/prepare-bulk?limit=10', { method: 'POST' })
    notify(`${r.created.length} draft(s) prepared for review`)
    await loadJobs()
  })
  const dismiss = async (id) => { await api(`/jobs/${id}/dismiss`, { method: 'POST' }); loadJobs() }
  const addManual = () => run('manual', async () => {
    await api('/jobs/manual', { method: 'POST', body: manual })
    setManual(null)
    await loadJobs()
  })

  if (!opts || !settings) return <p>Loading…</p>

  return (
    <>
      <section className="panel filters">
        <Select label="Role" value={settings.role} options={opts.roles} onChange={(v) => update({ role: v })} />
        <Select label="Location" value={settings.location} options={opts.locations} onChange={(v) => update({ location: v })} />
        <Select label="Job source" value={settings.source} options={opts.sources} onChange={(v) => update({ source: v })} />
        <div className="field"><span>Level <em className="sub">(select one or more)</em></span>
          <div className="chips">
            {opts.levels.map((l) => (
              <label key={l} className={`chip ${settings.levels.includes(l) ? 'on' : ''}`}>
                <input type="checkbox" checked={settings.levels.includes(l)} onChange={() => toggleLevel(l)} />
                {l}
              </label>
            ))}
          </div>
        </div>
        <button className={dirty ? 'pulse' : ''} onClick={search} disabled={!!busy}>{busy === 'search' ? 'Searching…' : 'Search jobs'}</button>
        {dirty && <span className="muted hint">Filters changed. Search again to fetch matching postings.</span>}
      </section>

      {!status?.has_resume && <div className="callout">Upload your resume to get match scores and tailored drafts.</div>}

      <section className="panel">
        <div className="row">
          <h2>{jobs.length} jobs</h2>
          <div className="row gap">
            <label className="field inline"><span>Min match</span>
              <select value={minScore} onChange={(e) => setMinScore(+e.target.value)}>
                {[0, 30, 50, 70].map((n) => <option key={n} value={n}>{n}%</option>)}
              </select>
            </label>
            <button className="secondary" onClick={() => setManual({ company: '', title: '', url: '', location: '', description: '' })}>+ Add job manually</button>
            <button onClick={bulk} disabled={!!busy || !status?.has_resume}>{busy === 'bulk' ? 'Preparing…' : `Prepare drafts for top matches (≥${settings.min_match_for_bulk}%)`}</button>
          </div>
        </div>
        <table>
          <thead><tr><th>Match</th><th>Company</th><th>Role</th><th>Location</th><th>Source</th><th>Skills</th><th /></tr></thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td><Score value={j.match_score} /></td>
                <td>{j.company}</td>
                <td><a href={j.url} target="_blank" rel="noreferrer">{j.title}</a></td>
                <td>{j.location}</td><td>{j.source}</td>
                <td className="skills">
                  {j.matched.slice(0, 5).map((s) => <span key={s} className="tag ok">{s}</span>)}
                  {j.missing.slice(0, 3).map((s) => <span key={s} className="tag miss">{s}</span>)}
                </td>
                <td className="actions">
                  {j.application_id
                    ? <button className="secondary" onClick={() => go('Applications')}>View application</button>
                    : <>
                        <button disabled={!!busy || !status?.has_resume} onClick={() => prepare(j.id)}>{busy === `p${j.id}` ? 'Tailoring…' : 'Tailor & draft'}</button>
                        <button className="link" onClick={() => dismiss(j.id)}>Hide</button>
                      </>}
                </td>
              </tr>
            ))}
            {!jobs.length && <tr><td colSpan="7" className="muted">No jobs yet. Pick your filters and click “Search jobs”.</td></tr>}
          </tbody>
        </table>
      </section>

      {manual && (
        <div className="modal" onClick={() => setManual(null)}>
          <div className="dialog" onClick={(e) => e.stopPropagation()}>
            <h2>Add a job</h2>
            {['company', 'title', 'url', 'location'].map((k) => (
              <label className="field" key={k}><span>{k}</span>
                <input value={manual[k]} onChange={(e) => setManual({ ...manual, [k]: e.target.value })} />
              </label>
            ))}
            <label className="field"><span>Job description</span>
              <textarea rows="8" value={manual.description} onChange={(e) => setManual({ ...manual, description: e.target.value })} />
            </label>
            <div className="row gap">
              <button disabled={!manual.company || !manual.title || !manual.url} onClick={addManual}>Add</button>
              <button className="secondary" onClick={() => setManual(null)}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
