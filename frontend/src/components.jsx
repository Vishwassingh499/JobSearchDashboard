import React from 'react'

export const STATUS_LABEL = {
  draft: 'Draft (needs review)', applied: 'Applied', acknowledged: 'Replied - received',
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
