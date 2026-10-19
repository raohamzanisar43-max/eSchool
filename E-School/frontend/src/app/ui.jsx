import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { ApiError } from './api.js'

// ---------- Client-side navigation ----------
const listeners = new Set()
const subscribe = fn => { listeners.add(fn); window.addEventListener('popstate', fn); return () => { listeners.delete(fn); window.removeEventListener('popstate', fn) } }
export function navigate(to) {
  window.history.pushState({}, '', to)
  window.scrollTo(0, 0)
  listeners.forEach(fn => fn())
}
export const usePath = () => useSyncExternalStore(subscribe, () => window.location.pathname + window.location.search)

export function Link({ to, children, className, ...rest }) {
  return <a href={to} className={className} onClick={e => { if (e.metaKey || e.ctrlKey || e.button !== 0) return; e.preventDefault(); navigate(to) }} {...rest}>{children}</a>
}

// ---------- Data loading ----------
export function useLoad(loader, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const [tick, setTick] = useState(0)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(loader, deps)
  useEffect(() => {
    let live = true
    load().then(data => live && setState({ data, error: null, loading: false }), error => live && setState({ data: null, error, loading: false }))
    return () => { live = false }
  }, [load, tick])
  return { ...state, reload: () => setTick(t => t + 1) }
}

export function Loadable({ state, children }) {
  if (state.loading) return <p className="ui-muted">Loading…</p>
  if (state.error) return <ErrorNote error={state.error} />
  return children(state.data)
}

// ---------- Formatting ----------
export const money = (minor, currency = 'PKR') => minor === null || minor === undefined ? '—' : `${currency} ${(minor / 100).toLocaleString('en-PK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
export const date = iso => iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '—'
export const dateTime = iso => iso ? new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—'
export const label = s => String(s ?? '').replace(/_/g, ' ').replace(/^\w/, c => c.toUpperCase())

const TONES = {
  good: ['active', 'paid', 'settled', 'confirmed', 'verified', 'approved', 'partially_approved', 'completed', 'resolved', 'closed', 'published', 'ready', 'delivered'],
  warn: ['pending', 'pending_payment', 'pending_acceptance', 'submitted', 'awaiting_reconciliation', 'info_requested', 'under_review', 'cancel_scheduled', 'past_due', 'open', 'triaged', 'investigating', 'waiting_on_customer', 'routed_to_customer', 'customer_responded', 'received', 'in_progress', 'initiated', 'draft', 'awaiting_verification', 'partially_refunded', 'read_only'],
  bad: ['expired', 'terminated', 'declined', 'failed', 'void', 'refunded', 'restricted', 'blocked', 'unverified', 'cancelled', 'disabled', 'retired', 'urgent', 'high'],
}
export function Badge({ value }) {
  const tone = Object.entries(TONES).find(([, list]) => list.includes(value))?.[0] || 'neutral'
  return <span className={`ui-badge ui-badge-${tone}`}>{label(value)}</span>
}

// ---------- Layout pieces ----------
export function Panel({ title, actions, children, className = '' }) {
  return <section className={`ui-panel ${className}`}>{(title || actions) && <header className="ui-panel-head"><h2>{title}</h2><div className="ui-actions">{actions}</div></header>}{children}</section>
}

export function ErrorNote({ error }) {
  if (!error) return null
  return <p className="ui-note ui-note-bad" role="alert">{error instanceof ApiError || error?.message ? error.message : String(error)}</p>
}

export const Notice = ({ tone = 'info', children }) => <div className={`ui-note ui-note-${tone}`}>{children}</div>

export function Table({ columns, rows, empty = 'Nothing here yet.', onRow }) {
  if (!rows?.length) return <p className="ui-muted ui-empty">{empty}</p>
  return <div className="ui-table-wrap"><table className="ui-table">
    <thead><tr>{columns.map(c => <th key={c.key || c.label}>{c.label}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={row.id || i} className={onRow ? 'ui-clickable' : ''} onClick={onRow ? () => onRow(row) : undefined}>
      {columns.map(c => <td key={c.key || c.label}>{c.render ? c.render(row) : row[c.key] ?? '—'}</td>)}
    </tr>)}</tbody>
  </table></div>
}

export function Stat({ label: text, value, tone }) {
  return <div className={`ui-stat ${tone ? `ui-stat-${tone}` : ''}`}><small>{text}</small><b>{value}</b></div>
}

// ---------- Actions and forms ----------
export function Button({ onClick, children, variant = 'primary', confirm, disabled, type = 'button' }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const run = async () => {
    if (confirm && !window.confirm(confirm)) return
    setBusy(true); setError(null)
    try { await onClick?.() } catch (e) { setError(e) } finally { setBusy(false) }
  }
  return <span className="ui-button-wrap"><button type={type} className={`ui-button ui-button-${variant}`} disabled={busy || disabled} onClick={type === 'submit' ? undefined : run}>{busy ? 'Working…' : children}</button>{error && <small className="ui-error">{error.message}</small>}</span>
}

// fields: [{ key, label, type: text|email|password|number|money|date|textarea|select|checkbox, options, required, help, placeholder }]
export function Form({ fields, initial = {}, onSubmit, submitLabel = 'Save', success, children, resetOnSuccess = false }) {
  const [values, setValues] = useState(initial)
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const [done, setDone] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (key, value) => setValues(v => ({ ...v, [key]: value }))
  const submit = async e => {
    e.preventDefault()
    setBusy(true); setErrors({}); setError(null); setDone(null)
    try {
      const out = {}
      for (const f of fields) {
        const v = values[f.key]
        out[f.key] = f.type === 'money' ? (v === '' || v === undefined ? undefined : Math.round(Number(v) * 100)) : f.type === 'number' || f.type === 'int' ? (v === '' || v === undefined ? undefined : Number(v)) : v
      }
      const result = await onSubmit(out)
      setDone(typeof success === 'function' ? success(result) : success)
      if (resetOnSuccess) setValues(initial)
    } catch (err) {
      setError(err)
      setErrors(err.fields || {})
    } finally { setBusy(false) }
  }
  return <form className="ui-form" onSubmit={submit} noValidate>
    {fields.map(f => <Field key={f.key} field={f} value={values[f.key]} error={errors[f.key]} onChange={v => set(f.key, v)} />)}
    {children?.(values, set)}
    <ErrorNote error={error} />
    {done && <p className="ui-note ui-note-good" role="status">{done}</p>}
    <div><button className="ui-button ui-button-primary" type="submit" disabled={busy}>{busy ? 'Working…' : submitLabel}</button></div>
  </form>
}

export function Field({ field: f, value, error, onChange }) {
  const common = { id: `f-${f.key}`, required: f.required, placeholder: f.placeholder, 'aria-invalid': !!error }
  let input
  if (f.type === 'textarea') input = <textarea {...common} rows={f.rows || 4} value={value ?? ''} onChange={e => onChange(e.target.value)} />
  else if (f.type === 'select') input = <select {...common} value={value ?? ''} onChange={e => onChange(e.target.value)}><option value="">{f.placeholder || 'Choose…'}</option>{(f.options || []).map(o => Array.isArray(o) ? <option key={o[0]} value={o[0]}>{o[1]}</option> : <option key={o} value={o}>{label(o)}</option>)}</select>
  else if (f.type === 'checkbox') return <label className="ui-check"><input type="checkbox" checked={!!value} onChange={e => onChange(e.target.checked)} /><span>{f.label}{f.help && <small>{f.help}</small>}</span>{error && <small className="ui-error">{error}</small>}</label>
  else input = <input {...common} type={f.type === 'money' || f.type === 'int' ? 'number' : f.type || 'text'} step={f.type === 'money' ? '0.01' : undefined} value={value ?? ''} onChange={e => onChange(e.target.value)} />
  return <label className="ui-field" htmlFor={common.id}><span>{f.label}{f.required && <i aria-hidden> *</i>}</span>{input}{f.help && <small>{f.help}</small>}{error && <small className="ui-error">{error}</small>}</label>
}
