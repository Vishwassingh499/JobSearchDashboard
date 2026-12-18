import React, { useState } from 'react'
import { api } from '../api.js'

export default function GmailDialog({ status, onClose, onChanged, notify }) {
  const [email, setEmail] = useState('')
  const [pw, setPw] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const connected = status?.gmail_configured

  const connect = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await api('/gmail/connect', { method: 'POST', body: { email, app_password: pw } })
      notify(`Gmail connected as ${r.gmail_user}`)
      onChanged(); onClose()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  const disconnect = async () => {
    await api('/gmail', { method: 'DELETE' })
    notify('Gmail disconnected')
    onChanged(); onClose()
  }

  return (
    <div className="modal" onClick={onClose}>
      <form className="dialog" onClick={(e) => e.stopPropagation()} onSubmit={connect}>
        <div className="row">
          <h2>{connected ? 'Gmail connected' : 'Connect Gmail'}</h2>
          <button type="button" className="link" onClick={onClose}>Close ✕</button>
        </div>
        {connected && (
          <p>Connected as <b>{status.gmail_user}</b>. <button type="button" className="danger" onClick={disconnect}>Disconnect</button></p>
        )}
        <p className="muted">
          Lets the dashboard read your inbox to detect replies from companies (acknowledgements, assessments, interviews, rejections).
          It only reads mail; it never sends or deletes anything. Credentials are stored on this computer only.
        </p>
        <ol className="steps">
          <li>Turn on <b>2-Step Verification</b> for your Google account.</li>
          <li>Create an <b>App Password</b> at <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">myaccount.google.com/apppasswords</a>.</li>
          <li>Paste it below (your normal Gmail password will not work).</li>
        </ol>
        <label className="field"><span>Gmail address</span>
          <input type="email" required autoFocus value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@gmail.com" />
        </label>
        <label className="field"><span>App password</span>
          <input type="password" required value={pw} onChange={(e) => setPw(e.target.value)} placeholder="xxxx xxxx xxxx xxxx" autoComplete="off" />
        </label>
        {error && <p className="error-text">{error}</p>}
        <div className="row gap">
          <button type="submit" disabled={busy}>{busy ? 'Verifying…' : connected ? 'Replace account' : 'Connect'}</button>
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </div>
  )
}
