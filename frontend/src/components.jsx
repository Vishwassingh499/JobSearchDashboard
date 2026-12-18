import React from 'react'

export const STATUS_LABEL = {
  draft: 'Not submitted yet', applied: 'Applied (you confirmed)', acknowledged: 'Replied - received',
  assessment: 'Assessment', interview: 'Interview', offer: 'Offer', rejected: 'Rejected', withdrawn: 'Withdrawn',
}

export const StatusPill = ({ status }) => <span className={`pill s-${status}`}>{STATUS_LABEL[status] || status}</span>

export const Score = ({ value }) => (
  <span className={`score ${value >= 70 ? 'hi' : value >= 40 ? 'mid' : 'lo'}`}>{value}%</span>
)

export const Select = ({ label, value, options, onChange }) => (
  <label className="field">
    <span>{label}</span>
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      {options.map((o) => <option key={o}>{o}</option>)}
    </select>
  </label>
)

export const fmtDate = (s) => (s ? new Date(s).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '-')

// Triggers a file download without leaving the page or opening a popup.
export const downloadFile = (url) => {
  const el = document.createElement('a')
  el.href = url
  el.download = ''
  document.body.appendChild(el)
  el.click()
  el.remove()
}

const SYMBOL = { INR: '₹', USD: '$', EUR: '€', GBP: '£', CAD: 'C$', AUD: 'A$' }
const trim = (n) => String(Math.round(n * 10) / 10)

export function fmtMoney(s) {
  const c = SYMBOL[s.currency] || `${s.currency} `
  if (s.currency === 'INR' && s.period === 'year') return `${c}${trim(s.min / 1e5)}–${trim(s.max / 1e5)} LPA`
  if (s.period === 'hour') return `${c}${s.min}–${s.max}/hr`
  const k = (n) => (n >= 1000 ? `${trim(n / 1000)}k` : `${n}`)
  return `${c}${k(s.min)}–${k(s.max)}${s.period === 'month' ? '/mo' : ''}`
}

export const Salary = ({ salary }) => salary ? (
  <span className={`salary ${salary.source}`} title={salary.note || (salary.source === 'posted' ? 'Posted in the job listing' : '')}>
    {fmtMoney(salary)}<small>{salary.source === 'estimate' ? ' est.' : ' posted'}</small>
  </span>
) : null
