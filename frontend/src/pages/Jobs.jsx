import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { Salary, Score, Select } from '../components.jsx'
import PrepDialog from './PrepDialog.jsx'
import SourcesDialog from './SourcesDialog.jsx'

// LinkedIn experience-level codes per level (same order as the Level options): 1 intern, 2 entry, 3 associate, 4 mid-senior, 5 director.
const LINKEDIN_LEVEL = ['1', '2,3', '3,4', '4', '4,5']

function siteLinks(opts, s) {
  const e = encodeURIComponent
  const q = (s.custom_title || '').split(',')[0].trim() || opts.search_terms[s.role] || 'software engineer'
  const loc = { 'Any location': '', 'Delhi NCR': 'Delhi', 'India (any city)': 'India' }[s.location] ?? s.location
  const codes = [...new Set(s.levels.flatMap((l) => (LINKEDIN_LEVEL[opts.levels.indexOf(l)] || '').split(',')).filter(Boolean))].join(',')
  const slug = (t) => t.toLowerCase().trim().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
  return [
    ['LinkedIn', `https://www.linkedin.com/jobs/search/?keywords=${e(q)}${loc ? `&location=${e(loc)}` : ''}${codes ? `&f_E=${e(codes)}` : ''}`],
    ['Naukri', `https://www.naukri.com/${slug(q)}-jobs${loc && loc !== 'Remote' ? `-in-${slug(loc)}` : ''}`],
    ['Indeed', `https://in.indeed.com/jobs?q=${e(q)}${loc ? `&l=${e(loc)}` : ''}`],
    ['Glassdoor', `https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword=${e(q)}${loc ? `&locKeyword=${e(loc)}` : ''}`],
    ['Foundit', `https://www.foundit.in/srp/results?query=${e(q)}${loc ? `&locations=${e(loc)}` : ''}`],
    ['Google Jobs', `https://www.google.com/search?q=${e(`${q} jobs ${loc}`.trim())}&ibp=htl;jobs`],
  ]
}

export default function Jobs({ notify, status, go, connectAi }) {
  const [prepFor, setPrepFor] = useState(null)
  const [sourcesOpen, setSourcesOpen] = useState(false)
  const [customTitle, setCustomTitle] = useState('')
  const [opts, setOpts] = useState(null)
  const [settings, setSettings] = useState(null)
  const [jobs, setJobs] = useState([])
  const [busy, setBusy] = useState('')
  const [minScore, setMinScore] = useState(0)
  const [manual, setManual] = useState(null)
  const [dirty, setDirty] = useState(false)

  const loadJobs = useCallback(() => api(`/jobs?min_score=${minScore}`).then(setJobs), [minScore])
  useEffect(() => { api('/options').then(setOpts); api('/settings').then((s) => { setSettings(s); setCustomTitle(s.custom_title || '') }) }, [])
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
    const sourceCount = Object.keys(r.by_source || {}).length
    notify(`Fetched ${r.fetched.toLocaleString()} postings from ${sourceCount} sources, ${r.found} match your filters` + (failed ? `. ${failed} source(s) failed: ${r.errors[0]}` : ''), failed > 0 && r.fetched === 0)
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
  const trackApplied = (job) => run(`t${job.id}`, async () => {
    if (!window.confirm(`Record that you already applied to ${job.title} at ${job.company} on their site? It will appear in your Applications as Applied.`)) return
    await api(`/applications/track/${job.id}`, { method: 'POST', body: {} })
    notify('Tracked in Applications. Watch your email for a confirmation.')
    await loadJobs()
  })
  const addManual = () => run('manual', async () => {
    await api('/jobs/manual', { method: 'POST', body: manual })
    setManual(null)
    await loadJobs()
  })
  const fetchLink = () => run('link', async () => {
    const r = await api('/jobs/from-link', { method: 'POST', body: { url: manual.url } })
    setManual({ company: r.company || manual.company, title: r.title || manual.title, url: r.url || manual.url, location: r.location || manual.location, description: r.description || manual.description })
    notify(r.complete ? 'Details filled in. Check them, then click Add.' : "Found only the page title. Check the fields and paste the job description yourself.", !r.complete)
  })

  if (!opts || !settings) return <p>Loading…</p>

  return (
    <>
      <section className="panel filters">
        <Select label="Role" value={settings.role} options={opts.roles} onChange={(v) => update({ role: v })} />
        <label className="field"><span>Or job title keywords <em className="sub">(overrides role)</em></span>
          <input value={customTitle} placeholder="e.g. SRE, solutions architect" onChange={(e) => setCustomTitle(e.target.value)}
            onBlur={() => customTitle !== (settings.custom_title || '') && update({ custom_title: customTitle })}
            onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()} />
        </label>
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
        <button className={dirty ? 'pulse' : ''} onClick={search} disabled={!!busy}>{busy === 'search' ? 'Searching… (up to a minute)' : 'Search jobs'}</button>
        <button className="secondary" onClick={() => setSourcesOpen(true)}>Companies</button>
        {dirty && <span className="muted hint">Filters changed. Search again to fetch matching postings.</span>}
      </section>

      <section className="panel other-sites">
        <span className="muted small">Also search the big job sites (opens in a new tab). Every job in the table below has an <b>Apply on site ↗</b> button too, and <b>I applied there</b> adds a job you applied to yourself to your tracker. Add a job you found on these sites with “+ Add job manually”:</span>
        <div className="row gap wrap">
          {siteLinks(opts, settings).map(([name, url]) => <a key={name} className="button secondary" href={url} target="_blank" rel="noreferrer noopener">{name} ↗</a>)}
        </div>
        <span className="muted small">These sites have no public API and don't allow automated scraping, so they are opened for you rather than searched here.</span>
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
          <thead><tr><th>Match</th><th>Company</th><th>Role</th><th>Location</th><th>Salary</th><th>Source</th><th>Skills</th><th /></tr></thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td><Score value={j.match_score} /></td>
                <td>{j.company}</td>
                <td><a href={j.url} target="_blank" rel="noreferrer">{j.title}</a></td>
                <td>{j.location}</td>
                <td className="nowrap"><Salary salary={j.salary} /></td>
                <td>{j.source}{j.via && <div className="muted small">via {j.via}</div>}</td>
                <td className="skills">
                  {j.matched.slice(0, 5).map((s) => <span key={s} className="tag ok">{s}</span>)}
                  {j.missing.slice(0, 3).map((s) => <span key={s} className="tag miss">{s}</span>)}
                </td>
                <td className="actions">
                  <div className="action-stack">
                    {j.application_id
                      ? <button className="secondary" onClick={() => go('Applications')}>View application</button>
                      : <button disabled={!!busy || !status?.has_resume} onClick={() => prepare(j.id)}>{busy === `p${j.id}` ? 'Tailoring…' : 'Tailor & draft'}</button>}
                    <a className="button secondary" href={j.url} target="_blank" rel="noreferrer noopener" title="Opens the original posting so you can apply there yourself">Apply on site ↗</a>
                    <button className="secondary" onClick={() => setPrepFor(j.id)}>Interview prep</button>
                    {!j.application_id && <button className="link" title="Applied on the original site yourself? Track it here" onClick={() => trackApplied(j)}>I applied there</button>}
                    {!j.application_id && <button className="link" onClick={() => dismiss(j.id)}>Hide</button>}
                  </div>
                </td>
              </tr>
            ))}
            {!jobs.length && <tr><td colSpan="8" className="muted">No jobs yet. Pick your filters and click “Search jobs”.</td></tr>}
          </tbody>
        </table>
      </section>

      {prepFor && <PrepDialog jobId={prepFor} notify={notify} connectAi={connectAi} onClose={() => setPrepFor(null)} />}
      {sourcesOpen && <SourcesDialog notify={notify} onChanged={() => setDirty(true)} onClose={() => setSourcesOpen(false)} />}
      <p className="muted small attribution">
        Job data from {Object.entries(opts.source_links).map(([name, url], i) => <span key={name}>{i ? ', ' : ''}<a href={url} target="_blank" rel="noreferrer">{name}</a></span>)}.
        Every job links to its original posting.
      </p>
      {manual && (
        <div className="modal" onClick={() => setManual(null)}>
          <div className="dialog" onClick={(e) => e.stopPropagation()}>
            <h2>Add a job</h2>
            <p className="muted small">Found a job on LinkedIn, Naukri, Indeed or a company site? Add it here to get the match score, a tailored resume, interview prep and tracking. For a company's own page you can paste the link and click Fetch; for the big job sites (which don't allow automated reading), copy the job description in by hand.</p>
            <div className="row gap">
              <label className="field" style={{ flex: 1 }}><span>Job link</span>
                <input value={manual.url} placeholder="https://..." onChange={(e) => setManual({ ...manual, url: e.target.value })} />
              </label>
              <button className="secondary" disabled={!manual.url || !!busy} onClick={fetchLink}>{busy === 'link' ? 'Reading…' : 'Fetch details'}</button>
            </div>
            {['company', 'title', 'location'].map((k) => (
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
