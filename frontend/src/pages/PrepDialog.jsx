import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { Salary, fmtMoney } from '../components.jsx'

const PRIORITY_LABEL = { high: 'Gap', medium: 'On your resume', core: 'Core', low: 'Nice to have' }

function toMarkdown(p) {
  const list = (items) => items.map((i) => `- ${i}`).join('\n')
  const groups = {}
  p.resources.forEach((r) => { (groups[r.topic] ||= []).push(r) })
  return [
    `# Interview prep: ${p.job.title} at ${p.job.company}`,
    p.salary ? `**Salary (${p.salary.source}):** ${fmtMoney(p.salary)}` : '',
    `\n${p.summary}`,
    `\n## Interview process\n${p.process.map((s, i) => `${i + 1}. ${s}`).join('\n')}`,
    `\n## What to focus on\n${p.focus_areas.map((f) => `- **${f.topic}** (${PRIORITY_LABEL[f.priority] || f.priority}): ${f.why}`).join('\n')}`,
    p.talking_points.length ? `\n## Talking points from your resume\n${list(p.talking_points)}` : '',
    `\n## Technical questions\n${list(p.questions.technical)}`,
    `\n## Role-specific questions\n${list(p.questions.role_specific)}`,
    `\n## Behavioural questions\n${list(p.questions.behavioural)}`,
    `\n## Practice tasks\n${list(p.practice_tasks)}`,
    `\n## 14-day study plan\n${p.study_plan.map((s) => `### ${s.when}: ${s.focus}\n${list(s.tasks)}`).join('\n\n')}`,
    `\n## Learning resources\n${Object.entries(groups).map(([t, rs]) => `### ${t}\n${rs.map((r) => `- [${r.title}](${r.url})`).join('\n')}`).join('\n\n')}`,
    `\n## Research the company\n${p.company_research.map((r) => `- [${r.title}](${r.url})`).join('\n')}`,
    `\n## Questions to ask them\n${list(p.questions_to_ask)}`,
  ].filter(Boolean).join('\n')
}

const Links = ({ items }) => <ul>{items.map((r) => <li key={r.url}><a href={r.url} target="_blank" rel="noreferrer">{r.title} ↗</a></li>)}</ul>
const Bullets = ({ items }) => <ul>{items.map((q, i) => <li key={i}>{q}</li>)}</ul>

export default function PrepDialog({ jobId, onClose, notify, connectAi }) {
  const [prep, setPrep] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async (refresh = false) => {
    setBusy(true); setError('')
    try { setPrep(await api(`/jobs/${jobId}/prep?refresh=${refresh}`, { method: 'POST' })) }
    catch (e) { setError(e.message) } finally { setBusy(false) }
  }, [jobId])
  useEffect(() => { load() }, [load])

  const download = () => {
    const blob = new Blob([toMarkdown(prep)], { type: 'text/markdown' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `interview-prep-${prep.job.company}-${prep.job.title}`.replace(/[^\w-]+/g, '_') + '.md'
    a.click()
    URL.revokeObjectURL(a.href)
    notify('Downloaded')
  }

  const groups = {}
  prep?.resources.forEach((r) => { (groups[r.topic] ||= []).push(r) })

  return (
    <div className="modal" onClick={onClose}>
      <div className="dialog wide prep" onClick={(e) => e.stopPropagation()}>
        <div className="row">
          <h2>Interview prep {prep && <small className="muted">{prep.job.title} @ {prep.job.company}</small>}</h2>
          <button className="link" onClick={onClose}>Close ✕</button>
        </div>
        {!prep && !error && <p>{busy ? 'Building your prep guide… (with AI connected this can take up to a minute)' : ''}</p>}
        {error && <p className="error-text">{error}</p>}
        {prep && (
          <>
            <div className="row gap prep-bar">
              <div>
                <span className="pill s-applied">{prep.family}</span> <span className="pill s-acknowledged">{prep.level}</span>
                {prep.salary && <> &nbsp;Salary: <Salary salary={prep.salary} /></>}
              </div>
              <div className="row gap">
                {prep.job.url && <a className="button secondary" href={prep.job.url} target="_blank" rel="noreferrer noopener">Apply on site ↗</a>}
                <button className="secondary" onClick={download}>Download .md</button>
                <button className="secondary" disabled={busy} onClick={() => load(true)}>{busy ? 'Rebuilding…' : 'Rebuild'}</button>
              </div>
            </div>
            <p>{prep.summary}</p>
            {!prep.ai_used && (
              <p className="muted small">
                Built from our question bank{prep.resume_used ? ' and your resume' : ' (upload your resume for a personalised skill-gap analysis)'}.{' '}
                {connectAi && <a onClick={connectAi}>Connect an AI provider</a>} for a version tailored to this posting.
                {prep.ai_error && <span className="error-text"> ({prep.ai_error})</span>}
              </p>
            )}
            {prep.salary?.note && <p className="muted small">Salary note: {prep.salary.note}</p>}

            <details open><summary>How the interview process usually goes</summary><ol>{prep.process.map((s, i) => <li key={i}>{s}</li>)}</ol></details>
            <details open><summary>What to focus on</summary>
              <table><tbody>
                {prep.focus_areas.map((f, i) => (
                  <tr key={i}><td><b>{f.topic}</b></td><td><span className={`pill pr-${f.priority}`}>{PRIORITY_LABEL[f.priority] || f.priority}</span></td><td className="muted">{f.why}</td></tr>
                ))}
              </tbody></table>
              {!!prep.talking_points.length && <><h3>Talking points from your resume</h3><Bullets items={prep.talking_points} /></>}
            </details>
            <details open><summary>Questions to practise ({prep.questions.technical.length + prep.questions.role_specific.length + prep.questions.behavioural.length})</summary>
              <h3>Technical</h3><Bullets items={prep.questions.technical} />
              <h3>Role-specific</h3><Bullets items={prep.questions.role_specific} />
              <h3>Behavioural (answer with STAR: situation, task, action, result)</h3><Bullets items={prep.questions.behavioural} />
            </details>
            <details open><summary>Practice tasks</summary><Bullets items={prep.practice_tasks} /></details>
            <details open><summary>14-day study plan</summary>
              <ul className="timeline">{prep.study_plan.map((s, i) => (
                <li key={i}><b>{s.when}: {s.focus}</b><Bullets items={s.tasks} /></li>
              ))}</ul>
            </details>
            <details open><summary>Learning resources</summary>
              {Object.entries(groups).map(([topic, items]) => <div key={topic}><h3>{topic}</h3><Links items={items} /></div>)}
            </details>
            <details open><summary>Research the company</summary><Links items={prep.company_research} /></details>
            <details open><summary>Questions to ask them</summary><Bullets items={prep.questions_to_ask} /></details>
          </>
        )}
      </div>
    </div>
  )
}
