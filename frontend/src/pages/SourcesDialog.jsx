import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

const GROUPS = [['greenhouse', 'Greenhouse'], ['lever', 'Lever'], ['ashby', 'Ashby']]

function KeyForm({ id, label, blurb, url, connected, notify, onChanged }) {
  const [key, setKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const connect = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await api(`/job-apis/key/${id}`, { method: 'POST', body: { api_key: key } })
      setKey('')
      notify(`${label} connected${r.searches_left != null ? ` (${r.searches_left} searches left on your plan)` : ''}. Search again to include its jobs.`)
      onChanged()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  const disconnect = async () => { await api(`/job-apis/key/${id}`, { method: 'DELETE' }); onChanged() }
  return (
    <div style={{ marginBottom: 10 }}>
      <b>{label}</b> <span className="muted small">{blurb} <a href={url} target="_blank" rel="noreferrer">Get a key ↗</a></span>
      {connected ? (
        <p>Connected. Choose “{id === 'serpapi' ? 'Google Jobs' : 'JSearch'}” in the Job source filter to search only it. <button type="button" className="danger" onClick={disconnect}>Disconnect</button></p>
      ) : (
        <form onSubmit={connect}>
          <div className="row gap wrap">
            <label className="field"><span>API key</span><input required type="password" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" /></label>
            <button type="submit" disabled={busy}>{busy ? 'Checking…' : 'Test & connect'}</button>
          </div>
          {error && <p className="error-text">{error}</p>}
        </form>
      )}
    </div>
  )
}

export default function SourcesDialog({ onClose, onChanged, notify }) {
  const [data, setData] = useState(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [apis, setApis] = useState(null)
  const [adz, setAdz] = useState({ app_id: '', app_key: '', country: 'in' })
  const [adzBusy, setAdzBusy] = useState(false)
  const [adzError, setAdzError] = useState('')

  useEffect(() => { api('/sources').then(setData); api('/job-apis').then(setApis) }, [])

  const connectAdzuna = async (e) => {
    e.preventDefault()
    setAdzBusy(true); setAdzError('')
    try {
      await api('/job-apis/adzuna', { method: 'POST', body: adz })
      setApis(await api('/job-apis'))
      setAdz({ app_id: '', app_key: '', country: adz.country })
      notify('Adzuna connected. Search again to include its jobs.')
      onChanged()
    } catch (err) { setAdzError(err.message) } finally { setAdzBusy(false) }
  }
  const disconnectAdzuna = async () => {
    await api('/job-apis/adzuna', { method: 'DELETE' })
    setApis(await api('/job-apis'))
    onChanged()
  }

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
        <h3>More of the market: Adzuna <span className="muted">(free key)</span></h3>
        <p className="muted small">
          LinkedIn, Naukri and Indeed don't allow automated searching, so they can't be searched here directly (see the services below). Adzuna is a licensed job search service that gathers listings from many job sites, including Indian ones,
          and every result opens its original posting for you to apply. We can't promise any particular site is included. Get a free App ID and App Key at{' '}
          <a href="https://developer.adzuna.com/signup" target="_blank" rel="noreferrer">developer.adzuna.com/signup</a>.
        </p>
        {apis?.adzuna.connected ? (
          <p>Adzuna is connected ({apis.countries[apis.adzuna.country]}). Choose "Adzuna" in the Job source filter to search only it.
            <button type="button" className="danger" onClick={disconnectAdzuna}>Disconnect</button></p>
        ) : apis && (
          <form onSubmit={connectAdzuna}>
            <div className="row gap wrap">
              <label className="field"><span>App ID</span><input required value={adz.app_id} onChange={(e) => setAdz({ ...adz, app_id: e.target.value })} autoComplete="off" /></label>
              <label className="field"><span>App Key</span><input required type="password" value={adz.app_key} onChange={(e) => setAdz({ ...adz, app_key: e.target.value })} autoComplete="off" /></label>
              <label className="field"><span>Country</span>
                <select value={adz.country} onChange={(e) => setAdz({ ...adz, country: e.target.value })}>
                  {Object.entries(apis.countries).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                </select>
              </label>
              <button type="submit" disabled={adzBusy}>{adzBusy ? 'Checking…' : 'Test & connect'}</button>
            </div>
            {adzError && <p className="error-text">{adzError}</p>}
          </form>
        )}

        <h3>LinkedIn, Indeed, Glassdoor, Naukri, Google Jobs…</h3>
        <p className="muted small">
          These sites forbid scraping and have no public search API, so this app never scrapes them. Two licensed services do the searching for you instead and return
          listings from those sites; each result opens the original posting to apply. Both are paid services with small free plans, and every search uses part of your plan.
          Which sites show up is up to the service, so some may be missing.
        </p>
        {[['serpapi', 'Google Jobs (SerpApi)', 'Google’s job listings, which gather LinkedIn, Indeed, Glassdoor and often Naukri/Foundit postings.', 'https://serpapi.com/users/sign_up'],
          ['jsearch', 'JSearch (OpenWeb Ninja)', 'Real-time postings from LinkedIn, Indeed, Glassdoor, ZipRecruiter and other sites.', 'https://app.openwebninja.com']].map(([id, label, blurb, url]) => (
          <KeyForm key={id} id={id} label={label} blurb={blurb} url={url} connected={apis?.[id]?.connected} notify={notify}
            onChanged={async () => { setApis(await api('/job-apis')); onChanged() }} />
        ))}

        <h3>Always-on remote job boards</h3>
        <p className="muted small">{data.feeds.join(', ')}. Pick one in the "Job source" filter to search only that board.</p>
      </div>
    </div>
  )
}
