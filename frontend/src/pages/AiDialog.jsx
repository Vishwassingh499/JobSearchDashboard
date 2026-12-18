import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function AiDialog({ status, onClose, onChanged, notify }) {
  const [providers, setProviders] = useState(null)
  const [provider, setProvider] = useState('gemini')
  const [apiKey, setApiKey] = useState('')
  const [baseUrl, setBaseUrl] = useState('')
  const [model, setModel] = useState('')
  const [models, setModels] = useState([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const connected = status?.ai_enabled

  useEffect(() => { api('/ai/providers').then(setProviders) }, [])
  useEffect(() => { setModels([]); setModel(provider === 'anthropic' ? 'claude-sonnet-4-5' : ''); setBaseUrl(''); setError('') }, [provider])

  if (!providers) return null
  const spec = providers[provider]
  const body = { provider, api_key: apiKey, base_url: baseUrl, model }

  const loadModels = async () => {
    setBusy('models'); setError('')
    try {
      const r = await api('/ai/models', { method: 'POST', body })
      setModels(r.models)
      if (!model && r.suggested) setModel(r.suggested)
      if (!r.models.length) setError('No models were listed. Type a model name manually.')
    } catch (e) { setError(e.message) } finally { setBusy('') }
  }
  const connect = async (e) => {
    e.preventDefault()
    setBusy('connect'); setError('')
    try {
      const r = await api('/ai/connect', { method: 'POST', body })
      notify(`AI connected (${r.ai_model}${model && r.ai_model !== model ? `; “${model}” wasn't available, so this one was used` : ''}). Re-analyse your resume to use it.`)
      onChanged(); onClose()
    } catch (err) { setError(err.message) } finally { setBusy('') }
  }
  const disconnect = async () => {
    await api('/ai', { method: 'DELETE' })
    notify('AI disconnected (basic mode)')
    onChanged(); onClose()
  }

  return (
    <div className="modal" onClick={onClose}>
      <form className="dialog" onClick={(e) => e.stopPropagation()} onSubmit={connect}>
        <div className="row">
          <h2>{connected ? 'AI connected' : 'Connect AI'}</h2>
          <button type="button" className="link" onClick={onClose}>Close ✕</button>
        </div>
        {connected && (
          <p>Using <b>{providers[status.ai_provider]?.label || status.ai_provider}</b> / <code>{status.ai_model}</code>.
            <button type="button" className="danger" onClick={disconnect}>Disconnect</button></p>
        )}
        <p className="muted">
          Powers resume analysis and per-job tailoring. Your resume text is sent to the provider you choose. Without AI the dashboard still works in basic mode.
        </p>

        <label className="field"><span>Provider</span>
          <select value={provider} onChange={(e) => setProvider(e.target.value)}>
            {Object.entries(providers).map(([id, p]) => <option key={id} value={id}>{p.label}</option>)}
          </select>
        </label>
        <p className="muted small">{spec.note} {spec.key_url && <a href={spec.key_url} target="_blank" rel="noreferrer">{spec.needs_key ? 'Get a key ↗' : 'Download ↗'}</a>}</p>

        {(provider === 'custom' || provider === 'ollama') && (
          <label className="field"><span>API base URL</span>
            <input value={baseUrl} placeholder={spec.base_url || 'https://api.example.com/v1'} onChange={(e) => setBaseUrl(e.target.value)} />
          </label>
        )}
        {spec.needs_key && (
          <label className="field"><span>API key</span>
            <input type="password" required value={apiKey} onChange={(e) => setApiKey(e.target.value)} autoComplete="off" />
          </label>
        )}
        <label className="field"><span>Model</span>
          <div className="row gap">
            <input list="ai-models" required value={model} onChange={(e) => setModel(e.target.value)} placeholder="Click “Load models”" style={{ flex: 1 }} />
            {provider !== 'anthropic' && (
              <button type="button" className="secondary" disabled={!!busy || (spec.needs_key && !apiKey)} onClick={loadModels}>{busy === 'models' ? 'Loading…' : 'Load models'}</button>
            )}
          </div>
          <datalist id="ai-models">{models.map((m) => <option key={m} value={m} />)}</datalist>
        </label>
        {!!models.length && <p className="muted small">{models.length} models available. Pick one in the box above.</p>}

        {error && <p className="error-text">{error}</p>}
        {busy === 'connect' && <p className="muted small">Sending a test message to the provider. On a slow network this can take up to a minute; it stops with a message if nothing comes back.</p>}
        <div className="row gap">
          <button type="submit" disabled={!!busy}>{busy === 'connect' ? 'Testing…' : connected ? 'Replace' : 'Test & connect'}</button>
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </div>
  )
}
