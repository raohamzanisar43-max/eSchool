import { useState } from 'react'
import { get, post } from './api.js'
import { Button, Link, Loadable, Notice, dateTime, label, useLoad } from './ui.jsx'

export const ICONS = {
  orgs: 'M4 21V7l6-3v17M10 21V10h10v11M7 10v.01M7 14v.01M14 14v.01M14 17v.01',
  payments: 'M3 6h18v12H3zM3 10h18',
  refunds: 'M4 12a8 8 0 108-8H7M7 1L4 4l3 3',
  privacy: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z',
}
export const Icon = ({ d }) => <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>

const greeting = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening' }
const initials = t => (t || '?').split(/[\s@._-]+/).filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase()

function Spark({ tone }) {
  const pts = tone === 'bad' ? '0,26 14,22 28,24 42,14 56,16 70,6' : '0,24 14,20 28,22 42,12 56,14 70,8'
  return <svg className={`cv-spark cv-${tone}`} viewBox="0 0 70 30" preserveAspectRatio="none"><polyline points={`${pts} 70,30 0,30`} stroke="none" /><polyline points={pts} fill="none" strokeWidth="2" /></svg>
}

function Kpi({ icon, label: text, value, sub, tone = 'good' }) {
  return <div className={`cv-kpi cv-${tone}`}><span className="cv-kpi-icon"><Icon d={icon} /></span><div><small>{text}</small><b>{value}</b><em>{sub}</em></div><Spark tone={tone} /></div>
}

function Pipeline({ title, to, steps }) {
  return <section className="cv-card"><header><h2>{title}</h2><Link to={to}>View all →</Link></header>
    <div className="cv-pipe">{steps.map(([name, n, tone]) => <div key={name} className={`cv-step cv-t-${tone}`}><small>{name}</small><b>{n}</b></div>)}</div></section>
}

function Donut({ parts }) {
  const total = parts.reduce((t, p) => t + p.n, 0)
  const R = 52, C = 2 * Math.PI * R
  let acc = 0
  return <div className="cv-donut-wrap"><svg viewBox="0 0 140 140" className="cv-donut"><circle cx="70" cy="70" r={R} fill="none" stroke="#efe6df" strokeWidth="22" />
    {total > 0 && parts.map(p => { const len = p.n / total * C, el = <circle key={p.name} cx="70" cy="70" r={R} fill="none" stroke={p.color} strokeWidth="22" strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-acc} transform="rotate(-90 70 70)" />; acc += len; return el })}
    <text x="70" y="66" textAnchor="middle" className="cv-d-s">Open items</text><text x="70" y="86" textAnchor="middle" className="cv-d-n">{total}</text></svg>
    <ul>{parts.map(p => <li key={p.name}><i style={{ background: p.color }} />{p.name}<b>{total ? Math.round(p.n / total * 100) : 0}%</b></li>)}</ul></div>
}

export default function Overview({ can, user }) {
  const state = useLoad(() => get('/api/console/overview'))
  const audit = useLoad(() => can('audit.read') ? get('/api/console/audit') : Promise.resolve([]))
  const [jobResult, setJobResult] = useState(null)
  const name = (user.name || user.email || '').split(/[\s@]/)[0]
  const now = new Date()
  return <div className="cv-over">
    <div className="cv-top"><input className="cv-search" placeholder="Search organizations, payments, users, requests…" />
      <div className="cv-user"><span className="cv-avatar">{initials(user.name || user.email)}</span><div><b>{user.name || user.email}</b><small>{label(user.staff_role)}</small></div></div></div>
    <div className="cv-hero"><div><small>{greeting()},</small><h1>{name} ☀️</h1><p>Here's what's happening with your platform today.</p>
      <span className="cv-date">{now.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })} · {now.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })}</span></div>
      <div className="cv-quick"><Link to="/console/orgs">Organizations</Link><Link to="/console/payments">Payments</Link><Link to="/console/refunds">Refunds</Link><Link to="/console/tickets">Tickets</Link></div></div>
    <Loadable state={state}>{d => {
      const overdue = d.refunds_response_overdue + d.refunds_initiation_overdue
      return <>
        {d.payment_mode === 'sandbox_local' && <Notice tone="warn">Payments are in local sandbox mode. Configure Safepay credentials before accepting real payments.</Notice>}
        <div className="cv-kpis">
          <Kpi icon={ICONS.orgs} label="Active subscriptions" value={d.active_subscriptions} sub={`${d.orgs_restricted} restricted organizations`} />
          <Kpi icon={ICONS.refunds} label="Open refund cases" value={d.refunds_open} sub={`${overdue} overdue`} tone={overdue ? 'bad' : 'good'} />
          <Kpi icon={ICONS.payments} label="Transfers to reconcile" value={d.payments_to_reconcile} sub={`${d.cancellations_pending} cancellations pending`} tone={d.payments_to_reconcile ? 'warn' : 'good'} />
          <Kpi icon={ICONS.privacy} label="Open security incidents" value={d.security_open} sub={`${d.privacy_open} privacy requests open`} tone={d.security_open ? 'bad' : 'good'} />
        </div>
        <div className="cv-row">
          <Pipeline title="Refund Pipeline" to="/console/refunds" steps={[['Open', d.refunds_open, 'amber'], ['Response overdue', d.refunds_response_overdue, 'red'], ['Initiation overdue', d.refunds_initiation_overdue, 'red'], ['Cancellations', d.cancellations_pending, 'blue']]} />
          <Pipeline title="Compliance Pipeline" to="/console/privacy" steps={[['Privacy', d.privacy_open, 'purple'], ['Tickets', d.tickets_open, 'blue'], ['Incidents', d.security_open, 'red'], ['Retention', d.unconfirmed_retention, 'green']]} />
          <section className="cv-card"><header><h2>Queue Distribution</h2><Link to="/console/tickets">View all →</Link></header>
            <Donut parts={[{ name: 'Refunds', n: d.refunds_open, color: '#5b2e1b' }, { name: 'Cancellations', n: d.cancellations_pending, color: '#a0522d' }, { name: 'Privacy', n: d.privacy_open, color: '#d4a24c' }, { name: 'Tickets', n: d.tickets_open, color: '#4f7a5a' }, { name: 'Incidents', n: d.security_open, color: '#b84a3a' }]} /></section>
        </div>
        <div className="cv-row cv-row-2">
          <section className="cv-card"><header><h2>Scheduled Jobs</h2></header>
            {can('jobs.run') ? <><p className="ui-muted">Both jobs also run hourly on the server.</p><div className="cv-jobs"><Button variant="secondary" onClick={async () => setJobResult(await post('/api/console/jobs/renewals'))}>Run renewals now</Button><Button variant="secondary" onClick={async () => setJobResult(await post('/api/console/jobs/retention'))}>Run retention now</Button></div>{jobResult && <pre className="app-pre">{JSON.stringify(jobResult, null, 2)}</pre>}</> : <p className="ui-muted">You don't have permission to run jobs.</p>}</section>
          <section className="cv-card"><header><h2>Recent Audit Trail</h2><Link to="/console/audit">View all →</Link></header>
            <Loadable state={audit}>{rows => rows.length ? <ul className="cv-audit">{rows.slice(0, 5).map(a => <li key={a.seq}><span className="cv-avatar sm">{initials(a.actor_email || a.actor_type)}</span><div><b>{a.event}</b><small>{a.actor_email || label(a.actor_type)}{a.legal_name ? ` · ${a.legal_name}` : ''}</small></div><time>{dateTime(a.at)}</time></li>)}</ul> : <p className="ui-muted">No recent events.</p>}</Loadable></section>
        </div>
      </>
    }}</Loadable></div>
}
