import { useState } from 'react'
import { get, post, patch, del } from './api.js'
import { Badge, Button, Form, Link, Loadable, Notice, Panel, Stat, Table, date, dateTime, label, money, navigate, useLoad, usePath } from './ui.jsx'

const NAV = [
  ['/console', 'Overview', 'console.view'], ['/console/orgs', 'Organizations', 'orgs.view'], ['/console/payments', 'Payments', 'payments.manage'],
  ['/console/cancellations', 'Cancellations', 'cancellations.manage'], ['/console/refunds', 'Refunds', 'refunds.manage'], ['/console/privacy', 'Privacy requests', 'privacy.manage'],
  ['/console/tickets', 'Tickets & incidents', 'tickets.manage'], ['/console/policies', 'Policies', 'console.view'], ['/console/retention', 'Retention & holds', 'console.view'],
  ['/console/audit', 'Audit log', 'audit.read'], ['/console/outbox', 'Email outbox', 'console.view'], ['/console/feedback', 'Feedback', 'console.view'],
  ['/console/settings', 'Reference data', 'console.view'], ['/console/staff', 'Staff', 'staff.manage'],
]

export default function ConsoleApp() {
  const path = usePath().split('?')[0]
  const me = useLoad(() => get('/api/auth/me'))
  if (me.loading) return <div className="app-loading">Loading…</div>
  if (!me.data?.user) { navigate('/login'); return null }
  if (!me.data.user.staff_role) return <div className="app-shell"><main className="app-main"><Notice tone="bad">The staff console is for Novu Labs staff. <a href="/app">Go to your workspace</a></Notice></main></div>
  const perms = me.data.staff_permissions
  const can = p => perms.includes(p)
  const [, , section, id] = path.split('/')
  return <div className="app-shell app-console">
    <aside className="app-side">
      <a className="brand" href="/console"><span className="brand-mark">N</span><span>Novu Labs<span className="brand-dot">.</span></span></a>
      <p className="app-org-name">Staff console<small>{label(me.data.user.staff_role)}</small></p>
      <nav>{NAV.filter(([, , p]) => can(p)).map(([to, text]) => <Link key={to} to={to} className={path === to || (to !== '/console' && path.startsWith(to)) ? 'is-active' : ''}>{text}</Link>)}</nav>
      <div className="app-side-foot"><span>{me.data.user.email}</span><button className="app-link" onClick={async () => { await post('/api/auth/logout'); window.location.href = '/login' }}>Sign out</button></div>
    </aside>
    <main className="app-main">{(() => {
      switch (section) {
        case undefined: case '': return <Overview can={can} />
        case 'orgs': return id ? <OrgDetail id={id} can={can} /> : <Orgs />
        case 'payments': return <Payments />
        case 'cancellations': return <Cancellations />
        case 'refunds': return id ? <RefundCase id={id} /> : <Refunds />
        case 'privacy': return <Privacy />
        case 'tickets': return id ? <Ticket id={id} can={can} /> : <Tickets />
        case 'policies': return <Policies can={can} />
        case 'retention': return <Retention can={can} />
        case 'audit': return <Audit />
        case 'outbox': return <Outbox />
        case 'feedback': return <Feedback />
        case 'settings': return <ReferenceData can={can} />
        case 'staff': return <Staff />
        default: return <Notice>Not found.</Notice>
      }
    })()}</main>
  </div>
}

const Title = ({ children, intro }) => <header className="app-title"><div><h1>{children}</h1>{intro && <p>{intro}</p>}</div></header>
const overdue = iso => iso && iso < new Date().toISOString()

function Overview({ can }) {
  const state = useLoad(() => get('/api/console/overview'))
  const [jobResult, setJobResult] = useState(null)
  return <><Title intro="Operational queues and service targets.">Overview</Title>
    <Loadable state={state}>{d => <>
      {d.payment_mode === 'sandbox_local' && <Notice tone="warn">Payments are in local sandbox mode. Configure Safepay credentials before accepting real payments.</Notice>}
      <div className="app-stats">
        <Stat label="Open refund cases" value={d.refunds_open} /><Stat label="Refund responses overdue" value={d.refunds_response_overdue} tone={d.refunds_response_overdue ? 'bad' : ''} />
        <Stat label="Refund initiations overdue" value={d.refunds_initiation_overdue} tone={d.refunds_initiation_overdue ? 'bad' : ''} /><Stat label="Cancellations to process" value={d.cancellations_pending} tone={d.cancellations_pending ? 'warn' : ''} />
        <Stat label="Bank transfers to reconcile" value={d.payments_to_reconcile} tone={d.payments_to_reconcile ? 'warn' : ''} /><Stat label="Open privacy requests" value={d.privacy_open} />
        <Stat label="Open tickets" value={d.tickets_open} /><Stat label="Open security incidents" value={d.security_open} tone={d.security_open ? 'bad' : ''} />
        <Stat label="Restricted organizations" value={d.orgs_restricted} /><Stat label="Active subscriptions" value={d.active_subscriptions} />
        <Stat label="Unconfirmed retention schedules" value={d.unconfirmed_retention} />
      </div>
      {can('jobs.run') && <Panel title="Scheduled jobs" actions={<><Button variant="secondary" onClick={async () => setJobResult(await post('/api/console/jobs/renewals'))}>Run renewals now</Button><Button variant="secondary" onClick={async () => setJobResult(await post('/api/console/jobs/retention'))}>Run retention now</Button></>}>
        <p className="ui-muted">Both jobs also run hourly on the server.</p>{jobResult && <pre className="app-pre">{JSON.stringify(jobResult, null, 2)}</pre>}</Panel>}
    </>}</Loadable></>
}

function Orgs() {
  const [q, setQ] = useState('')
  const state = useLoad(() => get(`/api/console/orgs?q=${encodeURIComponent(q)}`), [q])
  return <><Title>Organizations</Title><Panel actions={<input className="app-search" placeholder="Name or member email" value={q} onChange={e => setQ(e.target.value)} />}>
    <Loadable state={state}>{rows => <Table rows={rows} onRow={o => navigate(`/console/orgs/${o.id}`)} columns={[{ label: 'Organization', key: 'legal_name' }, { label: 'Type', render: o => label(o.org_type) }, { label: 'Subscriptions', key: 'subscriptions' }, { label: 'Created', render: o => date(o.created_at) }, { label: 'Status', render: o => <Badge value={o.status} /> }]} />}</Loadable></Panel></>
}

function OrgDetail({ id, can }) {
  const state = useLoad(() => get(`/api/console/orgs/${id}`), [id])
  const [view, setView] = useState(null)
  return <Loadable state={state}>{d => {
    const o = d.organization
    return <>
      <Title intro={`${label(o.org_type)} · created ${date(o.created_at)} · ${o.id}`}>{o.legal_name} <Badge value={o.status} /></Title>
      {o.status === 'restricted' && <Notice tone="bad">Restricted ({label(o.restriction_level)}): {o.restricted_reason}</Notice>}
      <div className="app-grid">
        <Panel title="Members & contacts"><Table rows={d.members} columns={[{ label: 'Name', key: 'name' }, { label: 'Email', key: 'email' }, { label: 'Role', key: 'role_name' }, { label: 'Status', render: m => <Badge value={m.status} /> }]} />
          <Table rows={d.contacts} empty="No extra contacts." columns={[{ label: 'Contact', render: c => label(c.kind) }, { label: 'Email', key: 'email' }]} /></Panel>
        <Panel title="Subscriptions">{d.subscriptions.length ? <Table rows={d.subscriptions} columns={[{ label: 'Product', key: 'product_name' }, { label: 'Period end', render: s => date(s.current_period_end) }, { label: 'Auto-renew', render: s => s.auto_renew ? 'Yes' : 'No' }, { label: 'Basis', key: 'activation_basis' }, { label: 'Status', render: s => <Badge value={s.status} /> },
          ...(can('jobs.run') ? [{ label: 'Test', render: s => ['active', 'cancel_scheduled', 'past_due'].includes(s.status) && <Button variant="link" onClick={async () => { await post(`/api/console/subscriptions/${s.id}/shift-period`, { days_from_now: 3 }); state.reload() }}>End in 3 days</Button> }] : [])]} /> : <p className="ui-muted">None.</p>}</Panel>
      </div>
      <Panel title="Orders">
        {d.orders.map(ord => <div key={ord.id} className="app-row"><div><b>{ord.product_name}</b> · {label(ord.source)} · {money(ord.total, ord.currency)} · <Badge value={ord.status} />{ord.contract_ref && ` · Contract ${ord.contract_ref}`}
          <Table rows={ord.lines} columns={[{ label: 'Line', render: l => `${label(l.kind)}: ${l.description}` }, { label: 'Amount', render: l => money(l.amount, ord.currency) },
            { label: 'Delivery', render: l => can('orders.manage') && l.kind !== 'subscription' ? <select value={l.delivery_status} onChange={async e => { await patch(`/api/console/order-lines/${l.id}`, { delivery_status: e.target.value }); state.reload() }}>{['not_started', 'in_progress', 'delivered'].map(s => <option key={s} value={s}>{label(s)}</option>)}</select> : label(l.delivery_status) }]} /></div>
          {can('orders.manage') && ord.status === 'pending_payment' && <Form submitLabel="Activate on approved arrangement" fields={[{ key: 'note', label: 'Arrangement (e.g. PO, credit terms)', required: true }]} onSubmit={async v => { await post(`/api/console/orders/${ord.id}/approve-arrangement`, v); state.reload() }} />}
        </div>)}
        {can('orders.manage') && <details className="app-details"><summary>Create a custom order (enterprise, setup, training, white-label)</summary><StaffOrderForm orgId={id} products={d.products} onDone={state.reload} /></details>}
      </Panel>
      <Panel title="Invoices"><Table rows={d.invoices} columns={[{ label: 'Number', key: 'number' }, { label: 'Type', render: i => label(i.kind) }, { label: 'Total', render: i => money(i.total, i.currency) }, { label: 'Refunded', render: i => money(i.refunded, i.currency) }, { label: 'Issued', render: i => date(i.issued_at) }, { label: 'Status', render: i => <Badge value={i.status} /> }]} /></Panel>
      <div className="app-grid">
        <Panel title="Customer content access">
          <p className="app-fineprint">Customer records are hidden from staff. Request a time-limited grant tied to a reason (and ticket, if any). Every read is logged in the customer’s activity log.</p>
          {d.my_grant ? <><Notice tone="warn">Your access expires {dateTime(d.my_grant.expires_at)}. Reason: {d.my_grant.reason} <Button variant="link" onClick={async () => { await post(`/api/console/grants/${d.my_grant.id}/revoke`); state.reload() }}>End now</Button></Notice>
            <div className="app-tabs">{Object.entries(d.products).flatMap(([code, p]) => p.types.map(t => <button key={code + t} className={view?.code === code && view?.type === t ? 'is-active' : ''} onClick={() => setView({ code, type: t })}>{p.name}: {label(t)} ({d.record_counts.find(c => c.product_code === code && c.type === t)?.n || 0})</button>))}</div>
            {view && <GrantedRecords orgId={id} view={view} />}</>
            : can('grants.request') && <Form submitLabel="Request access" fields={[{ key: 'reason', label: 'Reason', type: 'textarea', required: true }, { key: 'ticket_number', label: 'Ticket number (optional)', placeholder: 'T-00012' }, { key: 'hours', label: 'Hours (max 8)', type: 'int' }]} onSubmit={async v => { await post(`/api/console/orgs/${id}/grants`, v); state.reload() }} />}
          <h3>Recent grants</h3><Table rows={d.grants} columns={[{ label: 'Staff', key: 'staff_name' }, { label: 'Reason', key: 'reason' }, { label: 'Created', render: g => dateTime(g.created_at) }, { label: 'Ends', render: g => dateTime(g.revoked_at || g.expires_at) }]} />
        </Panel>
        <Panel title="Security & abuse">
          {can('abuse.manage') && (o.status === 'restricted'
            ? <Form submitLabel="Lift restriction" fields={[{ key: 'reason', label: 'Reason', type: 'textarea', required: true }]} onSubmit={async v => { await post(`/api/console/orgs/${id}/unrestrict`, v); state.reload() }} />
            : <Form submitLabel="Restrict account" initial={{ notify: true, level: 'read_only' }} fields={[{ key: 'level', label: 'Level', type: 'select', options: [['read_only', 'Read-only'], ['blocked', 'Blocked (support and export still available)']] }, { key: 'reason', label: 'Reason (sent to the customer)', type: 'textarea', required: true }, { key: 'notify', label: 'Notify organization admins now', type: 'checkbox' }, { key: 'notice_withheld_reason', label: 'If not notifying: why notice is not practicable', type: 'textarea' }]} onSubmit={async v => { await post(`/api/console/orgs/${id}/restrict`, v); state.reload() }} />)}
          {can('sessions.revoke') && <details className="app-details"><summary>Sign out all members (suspected compromise)</summary><Form submitLabel="Revoke sessions" fields={[{ key: 'reason', label: 'Reason', type: 'textarea', required: true }]} success={r => `${r.revoked} session(s) revoked.`} onSubmit={v => post(`/api/console/orgs/${id}/revoke-sessions`, v)} /></details>}
          <h3>Legal holds</h3><Table rows={d.holds} empty="No legal holds." columns={[{ label: 'Scope', key: 'scope' }, { label: 'Reason', key: 'reason' }, { label: 'Placed', render: h => date(h.created_at) }, { label: 'Released', render: h => date(h.released_at) }]} />
          <Link to={`/console/audit?org=${id}`}>View audit trail →</Link>
        </Panel>
      </div>
    </>
  }}</Loadable>
}

function GrantedRecords({ orgId, view }) {
  const state = useLoad(() => get(`/api/console/orgs/${orgId}/records/${view.code}/${view.type}`), [orgId, view.code, view.type])
  return <Loadable state={state}>{rows => <Table rows={rows} columns={Object.keys(rows[0] || { id: 1 }).filter(k => k !== 'id').slice(0, 6).map(k => ({ key: k, label: label(k), render: r => String(r[k] ?? '—') }))} />}</Loadable>
}

function StaffOrderForm({ orgId, products, onDone }) {
  const [lines, setLines] = useState([{ kind: 'subscription', description: '', amount: '' }])
  const setLine = (i, k, v) => setLines(lines.map((l, j) => j === i ? { ...l, [k]: v } : l))
  return <Form submitLabel="Create order for customer acceptance" initial={{ product_code: 'digital_school', term_months: 12, tax_rate_bp: 1600, currency: 'PKR' }} success="Order created. The customer will review and accept it in the portal."
    fields={[{ key: 'product_code', label: 'Product', type: 'select', options: Object.entries(products).map(([k, p]) => [k, p.name]) }, { key: 'term_months', label: 'Term (months)', type: 'int', required: true },
      { key: 'seats', label: 'Authorized users', type: 'int' }, { key: 'record_limit', label: 'Record limit', type: 'int' }, { key: 'tax_rate_bp', label: 'Tax rate (basis points, 1600 = 16%)', type: 'int' },
      { key: 'auto_renew', label: 'Offer automatic renewal (customer must confirm at acceptance)', type: 'checkbox' }, { key: 'renewal_period_months', label: 'Renewal period (months)', type: 'int' }, { key: 'renewal_amount', label: 'Renewal amount incl. tax (PKR)', type: 'money' },
      { key: 'support_commitment', label: 'Support commitment', type: 'textarea', rows: 2 }, { key: 'contract_ref', label: 'Signed agreement reference' }, { key: 'supersedes_public_terms', label: 'Signed agreement takes precedence over public terms', type: 'checkbox' },
      { key: 'sla_schedule_ref', label: 'Signed SLA schedule reference (leave blank if none)' }, { key: 'liability_terms', label: 'Liability terms from the signed agreement (leave blank if none)', type: 'textarea', rows: 2 }]}
    onSubmit={async v => { await post(`/api/console/orgs/${orgId}/orders`, { ...v, lines: lines.map(l => ({ ...l, amount: Math.round(Number(l.amount) * 100) })) }); setLines([{ kind: 'subscription', description: '', amount: '' }]); onDone() }}>
    {() => <fieldset className="app-lines"><legend>Order lines (amounts before tax, PKR)</legend>{lines.map((l, i) => <div key={i} className="app-line">
      <select value={l.kind} onChange={e => setLine(i, 'kind', e.target.value)} aria-label="Line type">{['subscription', 'setup', 'implementation', 'customization', 'training', 'white_label', 'upgrade'].map(k => <option key={k} value={k}>{label(k)}</option>)}</select>
      <input placeholder="Description" value={l.description} onChange={e => setLine(i, 'description', e.target.value)} aria-label="Description" />
      <input type="number" step="0.01" placeholder="Amount" value={l.amount} onChange={e => setLine(i, 'amount', e.target.value)} aria-label="Amount" />
    </div>)}<button type="button" className="app-link" onClick={() => setLines([...lines, { kind: 'setup', description: '', amount: '' }])}>+ Add line</button></fieldset>}
  </Form>
}

function Payments() {
  const [status, setStatus] = useState('awaiting_reconciliation')
  const state = useLoad(() => get(`/api/console/payments${status ? `?status=${status}` : ''}`), [status])
  return <><Title intro="Reconcile bank transfers against the bank statement before activating access.">Payments</Title>
    <Panel actions={<select value={status} onChange={e => setStatus(e.target.value)} aria-label="Status filter"><option value="">All</option>{['awaiting_reconciliation', 'pending', 'paid', 'failed', 'refunded', 'partially_refunded'].map(s => <option key={s} value={s}>{label(s)}</option>)}</select>}>
      <Loadable state={state}>{rows => <Table rows={rows} columns={[{ label: 'Reference', key: 'reference' }, { label: 'Organization', key: 'legal_name' }, { label: 'Invoice', render: p => `${p.invoice_number} (${p.invoice_kind})` }, { label: 'Method', render: p => label(p.method) }, { label: 'Amount', render: p => money(p.amount, p.currency) },
        { label: 'Customer ref', render: p => p.bank_reference || p.gateway_ref || '—' }, { label: 'Status', render: p => <Badge value={p.status} /> },
        { label: '', render: p => p.status === 'awaiting_reconciliation' && <span className="ui-actions"><Button onClick={async () => { await post(`/api/console/payments/${p.id}/reconcile`, { bank_reference: p.bank_reference }); state.reload() }}>Confirm received</Button>
          <Button variant="link" onClick={async () => { const note = window.prompt('Why could this not be matched?'); if (note) { await post(`/api/console/payments/${p.id}/reject`, { note }); state.reload() } }}>Not found</Button></span> }]} />}</Loadable></Panel></>
}

function Cancellations() {
  const state = useLoad(() => get('/api/console/cancellations'))
  return <><Title intro="Portal cancellations are confirmed automatically. Verify support-form requests, then confirm the effective date.">Cancellations</Title>
    <Panel><Loadable state={state}>{rows => <Table rows={rows} columns={[{ label: 'Submitted', render: c => dateTime(c.submitted_at) }, { label: 'Organization', render: c => c.legal_name || `${c.organization_name} (unmatched)` }, { label: 'Email', key: 'account_email' }, { label: 'Ref', key: 'invoice_ref' }, { label: 'Channel', render: c => label(c.channel) },
      { label: 'Period end', render: c => date(c.current_period_end) }, { label: 'Effective', render: c => date(c.effective_date) }, { label: 'Status', render: c => <Badge value={c.status} /> },
      { label: '', render: c => c.status === 'submitted' && <span className="ui-actions">{c.subscription_id ? <Button onClick={async () => { await post(`/api/console/cancellations/${c.id}/confirm`, {}); state.reload() }}>Confirm</Button> : <Button onClick={async () => { const sub = window.prompt('Subscription ID to link (from the organization page):'); if (sub) { await post(`/api/console/cancellations/${c.id}/confirm`, { subscription_id: sub }); state.reload() } }}>Link & confirm</Button>}
        <Button variant="link" onClick={async () => { const note = window.prompt('What information is missing?'); if (note) { await post(`/api/console/cancellations/${c.id}/reject`, { note }); state.reload() } }}>Can’t verify</Button></span> }]} />}</Loadable></Panel></>
}

function Refunds() {
  const state = useLoad(() => get('/api/console/refunds'))
  return <><Title intro="Target: respond to complete requests within 7 working days; initiate approved refunds within 14 working days.">Refunds</Title>
    <Panel><Loadable state={state}>{d => <Table rows={d.cases} onRow={c => navigate(`/console/refunds/${c.id}`)} columns={[{ label: 'Case', key: 'number' }, { label: 'Organization', render: c => c.legal_name || 'Unmatched' }, { label: 'Kind', render: c => label(c.kind) }, { label: 'Reason', render: c => d.reasons[c.reason_code] },
      { label: 'Voluntary window', render: c => c.within_voluntary_window === null ? 'n/a' : c.within_voluntary_window ? 'Within' : 'Outside — check statutory rights' },
      { label: 'Due', render: c => { const due = c.status === 'approved' ? c.initiation_due : ['submitted', 'under_review'].includes(c.status) ? c.response_due : null; return due ? <span className={overdue(due) ? 'app-overdue' : ''}>{date(due)}</span> : '—' } }, { label: 'Status', render: c => <Badge value={c.status} /> }]} />}</Loadable></Panel></>
}

function RefundCase({ id }) {
  const state = useLoad(() => get(`/api/console/refunds/${id}`), [id])
  return <Loadable state={state}>{c => {
    const act = (path, body) => post(`/api/console/refunds/${id}/${path}`, body).then(state.reload)
    return <>
      <Title intro={`${c.legal_name || 'Unmatched organization'} · ${c.account_email} · requested ${dateTime(c.requested_at)}`}>{c.number} <Badge value={c.status} /></Title>
      {c.within_voluntary_window === false && <Notice tone="warn">Outside the 7-day voluntary window. Check mandatory statutory remedies before declining — the window must not reduce longer legal periods.</Notice>}
      <Notice>“Did not use the service” alone does not qualify for a refund — but lawful remedies must never be refused just because access started or the software was used.</Notice>
      <div className="app-grid">
        <Panel title="Case">
          <dl className="app-terms"><dt>Kind</dt><dd>{label(c.kind)}</dd><dt>Reason</dt><dd>{c.reasons[c.reason_code]}</dd><dt>Transaction</dt><dd>{c.transaction_ref} · {date(c.transaction_date)}</dd>
            {c.payment && <><dt>Payment</dt><dd>{c.payment.reference} · {money(c.payment.amount, c.payment.currency)} · {label(c.payment.method)} · <Badge value={c.payment.status} /></dd></>}
            <dt>Respond by</dt><dd className={overdue(c.response_due) ? 'app-overdue' : ''}>{date(c.response_due)}</dd>
            {c.decision && <><dt>Decision</dt><dd>{label(c.decision)} — {c.decision_rationale}</dd><dt>Initiate by</dt><dd className={overdue(c.initiation_due) && !c.initiated_at ? 'app-overdue' : ''}>{date(c.initiation_due)}</dd></>}
            {c.provider_ref && <><dt>Provider ref</dt><dd>{c.provider_ref} ({label(c.refund_method)})</dd></>}</dl>
          {!c.payment && <Form submitLabel="Link payment" fields={[{ key: 'reference', label: 'Payment, invoice or gateway reference', required: true }]} onSubmit={v => act('link-payment', v)} />}
          <h3>Messages</h3>{c.messages.map((m, i) => <div key={i} className={`app-msg app-msg-${m.author_type}`}><small>{label(m.author_type)} · {dateTime(m.created_at)}</small><p>{m.body}</p></div>)}
          {['submitted', 'under_review'].includes(c.status) && <details className="app-details"><summary>Request verification or diagnostic information</summary><Form submitLabel="Send request" fields={[{ key: 'message', label: 'What do you need?', type: 'textarea', required: true }]} onSubmit={v => act('request-info', v)} /></details>}
        </Panel>
        <Panel title="Decision & execution">
          {c.proposal?.lines?.length > 0 && <><h3>Refund calculator</h3><Table rows={c.proposal.lines} columns={[{ label: 'Line', key: 'description' }, { label: 'Status', render: l => l.basis }, { label: 'Refundable (incl. tax)', render: l => money(l.refundable) }]} /><p>Proposed: <b>{money(c.proposal.proposed)}</b> of {money(c.proposal.refundable)} refundable.</p></>}
          {['submitted', 'under_review'].includes(c.status) && <Form submitLabel="Record decision" initial={{ decision: 'approved', amount: c.proposal?.proposed ? c.proposal.proposed / 100 : '' }}
            fields={[{ key: 'decision', label: 'Decision', type: 'select', options: ['approved', 'partially_approved', 'declined'] },
              { key: 'basis', label: 'Basis', type: 'select', required: true, options: [...Object.entries(c.reasons).map(([k, v]) => [k, `Approve: ${v}`]), ...Object.entries(c.decline_bases).map(([k, v]) => [k, `Decline: ${v}`])] },
              { key: 'amount', label: 'Approved amount (PKR, incl. tax)', type: 'money' }, { key: 'rationale', label: 'Rationale (sent to the customer)', type: 'textarea', required: true },
              { key: 'terminate_subscription', label: 'End the subscription when the refund settles', type: 'checkbox' },
              { key: 'statutory_rights_checked', label: 'I considered mandatory statutory remedies (required to decline)', type: 'checkbox' }]}
            onSubmit={v => act('decide', v)} />}
          {['approved', 'failed'].includes(c.status) && <Form submitLabel="Mark refund initiated" initial={{ method: 'original' }} fields={[{ key: 'method', label: 'Refund to', type: 'select', options: [['original', 'Original payment method'], ['verified_alternative', 'Verified lawful alternative']] }, { key: 'provider_ref', label: 'Payment provider / bank reference', required: true }]} onSubmit={v => act('initiate', v)} />}
          {c.status === 'initiated' && <div className="ui-actions"><Button onClick={() => act('settle', { outcome: 'settled' })}>Mark settled</Button><Button variant="secondary" onClick={() => act('settle', { outcome: 'failed' })}>Mark failed</Button></div>}
        </Panel>
      </div></>
  }}</Loadable>
}

function Privacy() {
  const state = useLoad(() => get('/api/console/privacy'))
  const orgs = useLoad(() => get('/api/console/orgs'))
  return <><Title intro="Verify identity, decide who controls the records, route or answer, and record the response.">Privacy requests</Title>
    <Loadable state={state}>{rows => rows.length ? rows.map(p => <Panel key={p.id} title={`${p.number} · ${label(p.type)} request`} actions={<Badge value={p.status} />}>
      <p><b>{p.requester_name}</b> ({p.requester_email}) · submitted {dateTime(p.created_at)} · identity {p.verification_status}{p.organization_name && ` · says: ${p.organization_name}`}</p><p>{p.description}</p>
      {p.controller && <p className="ui-muted">Controller: {label(p.controller)}{p.routed_to && ` → routed to ${p.routed_to} on ${date(p.routed_at)}`}</p>}
      {p.customer_response && <Notice>Customer response: {p.customer_response}</Notice>}
      {p.response_summary && <Notice tone="good">{p.response_summary}</Notice>}
      {p.verification_status === 'verified' && !p.controller && <Loadable state={orgs}>{list => <Form submitLabel="Set controller" fields={[{ key: 'controller', label: 'Who controls these records?', type: 'select', required: true, options: [['novu_labs', 'Novu Labs (account, billing, marketing data)'], ['customer', 'A customer organization'], ['mixed', 'Both']] }, { key: 'organization_id', label: 'Customer organization', type: 'select', options: list.map(o => [o.id, o.legal_name]) }]} onSubmit={async v => { await post(`/api/console/privacy/${p.id}/controller`, v); state.reload() }} />}</Loadable>}
      {p.controller && p.status !== 'closed' && <Form submitLabel="Close with response" fields={[{ key: 'outcome', label: 'Outcome', type: 'select', required: true, options: ['completed', 'partially_completed', 'refused'] }, { key: 'response_summary', label: 'Response to the requester (include any legal basis for keeping data)', type: 'textarea', required: true }]} onSubmit={async v => { await post(`/api/console/privacy/${p.id}/close`, v); state.reload() }} />}
    </Panel>) : <Notice>No privacy requests.</Notice>}</Loadable></>
}

function Tickets() {
  const [kind, setKind] = useState('')
  const state = useLoad(() => get(`/api/console/tickets${kind ? `?kind=${kind}` : ''}`), [kind])
  return <><Title intro="Support requests, service faults and security incidents.">Tickets & incidents</Title>
    <Panel actions={<select value={kind} onChange={e => setKind(e.target.value)} aria-label="Type filter"><option value="">All types</option>{['support', 'service_fault', 'billing', 'security', 'incident', 'abuse_report'].map(k => <option key={k} value={k}>{label(k)}</option>)}</select>}>
      <Loadable state={state}>{rows => <Table rows={rows} onRow={t => navigate(`/console/tickets/${t.id}`)} columns={[{ label: 'Ref', key: 'number' }, { label: 'Organization', render: t => t.legal_name || '—' }, { label: 'Subject', key: 'subject' }, { label: 'Type', render: t => label(t.kind) }, { label: 'Severity', render: t => <Badge value={t.severity} /> }, { label: 'Updated', render: t => dateTime(t.updated_at) }, { label: 'Status', render: t => <Badge value={t.status} /> }]} />}</Loadable>
      <details className="app-details"><summary>Log an incident detected internally</summary><Form submitLabel="Log incident" initial={{ kind: 'incident', severity: 'high' }} fields={[{ key: 'kind', label: 'Type', type: 'select', options: ['incident', 'security', 'service_fault', 'abuse_report'] }, { key: 'severity', label: 'Severity', type: 'select', options: ['low', 'normal', 'high', 'urgent'] }, { key: 'organization_id', label: 'Organization ID (if one is affected)' }, { key: 'subject', label: 'Summary', required: true }, { key: 'body', label: 'What was detected (internal)', type: 'textarea', required: true }]} onSubmit={async v => { await post('/api/console/tickets', { ...v, organization_id: v.organization_id || undefined }); state.reload() }} /></details>
    </Panel></>
}

function Ticket({ id, can }) {
  const state = useLoad(() => get(`/api/console/tickets/${id}`), [id])
  return <Loadable state={state}>{t => <>
    <Title intro={`${t.legal_name || 'No organization'} · ${label(t.kind)} · opened ${dateTime(t.created_at)}`}>{t.number}: {t.subject}</Title>
    <div className="app-grid">
      <Panel title="Conversation">{t.messages.map(m => <div key={m.id} className={`app-msg app-msg-${m.author_type} ${m.internal ? 'app-msg-internal' : ''}`}><small>{m.author_name || label(m.author_type)} · {dateTime(m.created_at)}{m.internal ? ' · internal note' : ''}</small><p>{m.body}</p></div>)}
        <Form submitLabel="Add" resetOnSuccess fields={[{ key: 'body', label: 'Message', type: 'textarea', required: true }, { key: 'internal', label: 'Internal note (not sent to customer)', type: 'checkbox' }]} onSubmit={async v => { await post(`/api/console/tickets/${id}/messages`, v); state.reload() }} /></Panel>
      <Panel title="Triage">
        <Form submitLabel="Update" initial={{ status: t.status, severity: t.severity }} success="Updated." fields={[{ key: 'status', label: 'Status', type: 'select', options: ['open', 'triaged', 'investigating', 'waiting_on_customer', 'resolved', 'closed'] }, { key: 'severity', label: 'Severity', type: 'select', options: ['low', 'normal', 'high', 'urgent'] }]} onSubmit={async v => { await patch(`/api/console/tickets/${id}`, v); state.reload() }} />
        {t.organization_id && <><p className="app-fineprint">Protective actions (restrict account, revoke sessions, content access for investigation) are on the organization page.</p><Link to={`/console/orgs/${t.organization_id}`}>Open organization →</Link><br />{can('audit.read') && <Link to={`/console/audit?org=${t.organization_id}`}>Investigate audit trail →</Link>}</>}
      </Panel>
    </div></>}</Loadable>
}

function Policies({ can }) {
  const state = useLoad(() => get('/api/console/policies'))
  return <><Title intro="Draft a new version, then publish it with an effective date. Material changes notify active customers and prompt re-acceptance.">Policies</Title>
    <Panel><Loadable state={state}>{rows => <Table rows={rows} columns={[{ label: 'Policy', render: p => <a href={`/policies/${p.type}?version=${p.version}`} target="_blank">{p.title}</a> }, { label: 'Version', key: 'version' }, { label: 'Effective', render: p => date(p.effective_date) }, { label: 'Material', render: p => p.material_change ? 'Yes' : 'No' }, { label: 'Status', render: p => <Badge value={p.status} /> },
      { label: '', render: p => can('policies.manage') && p.status === 'draft' && <Button onClick={async () => { const d = window.prompt('Effective date (YYYY-MM-DD):', new Date().toISOString().slice(0, 10)); if (d) { await post(`/api/console/policies/${p.id}/publish`, { effective_date: d }); state.reload() } }}>Publish</Button> }]} />}</Loadable></Panel>
    {can('policies.manage') && <Panel title="New version"><Form submitLabel="Save draft" resetOnSuccess success="Draft saved." fields={[{ key: 'type', label: 'Policy', type: 'select', required: true, options: [['terms', 'Terms and Conditions'], ['privacy', 'Privacy Policy'], ['refund', 'Cancellation and Refund Policy'], ['ai_notice', 'AI Features Notice'], ['dpa', 'Data Processing Schedule']] }, { key: 'version', label: 'Version', required: true, placeholder: '1.1' }, { key: 'title', label: 'Title', required: true }, { key: 'body', label: 'Text', type: 'textarea', rows: 12, required: true }, { key: 'material_change', label: 'Material change (notify customers and ask for re-acceptance)', type: 'checkbox' }, { key: 'summary_of_changes', label: 'Summary of changes', type: 'textarea' }]} onSubmit={async v => { await post('/api/console/policies', v); state.reload() }} /></Panel>}
  </>
}

function Retention({ can }) {
  const state = useLoad(() => get('/api/console/retention'))
  return <><Title intro="Nothing is deleted automatically until a schedule is confirmed. Legal holds block deletion. Billing, tax, acceptance, audit and security records are never deleted by this job.">Retention & legal holds</Title>
    <Loadable state={state}>{d => <>
      <Panel title="Schedules"><Table rows={d.schedules} empty="No schedules. Customer content is kept until one is confirmed." columns={[{ label: 'Product', render: s => label(s.product_code) }, { label: 'Organization', render: s => s.legal_name || 'All (product default)' }, { label: 'Record class', render: s => label(s.record_class) }, { label: 'Retain', render: s => s.action === 'retain' ? 'Keep' : `${s.retain_days} days after subscription ends` }, { label: 'Note', key: 'note' }, { label: 'Status', render: s => s.confirmed ? <Badge value="confirmed" /> : <Badge value="draft" /> },
        { label: '', render: s => can('retention.manage') && <span className="ui-actions">{!s.confirmed && <Button onClick={async () => { const note = window.prompt('Confirmation note (who approved, reference):'); if (note) { await post(`/api/console/retention/${s.id}/confirm`, { confirmation_note: note }); state.reload() } }}>Confirm</Button>}<Button variant="link" confirm="Remove this schedule?" onClick={async () => { await del(`/api/console/retention/${s.id}`); state.reload() }}>Remove</Button></span> }]} />
        {can('retention.manage') && <details className="app-details"><summary>Add a schedule</summary><Form submitLabel="Save as draft" resetOnSuccess initial={{ action: 'delete' }} fields={[{ key: 'product_code', label: 'Product', type: 'select', required: true, options: Object.keys(d.classes).map(k => [k, label(k)]) }, { key: 'record_class', label: 'Record class', type: 'select', required: true, options: [...new Set(Object.values(d.classes).flat())] }, { key: 'organization_id', label: 'Organization ID (blank = product default)' }, { key: 'action', label: 'Action', type: 'select', options: ['delete', 'retain'] }, { key: 'retain_days', label: 'Days after subscription ends', type: 'int' }, { key: 'note', label: 'Source (order, schedule, counsel advice)', type: 'textarea' }]} onSubmit={async v => { await post('/api/console/retention', { ...v, organization_id: v.organization_id || undefined }); state.reload() }} /></details>}
      </Panel>
      <Panel title="Legal holds"><Table rows={d.holds} empty="No holds." columns={[{ label: 'Organization', key: 'legal_name' }, { label: 'Scope', key: 'scope' }, { label: 'Reason', key: 'reason' }, { label: 'Placed', render: h => date(h.created_at) }, { label: 'Released', render: h => date(h.released_at) }, { label: '', render: h => can('retention.manage') && !h.released_at && <Button variant="link" onClick={async () => { await post(`/api/console/holds/${h.id}/release`); state.reload() }}>Release</Button> }]} />
        {can('retention.manage') && <details className="app-details"><summary>Place a hold</summary><Form submitLabel="Place hold" resetOnSuccess initial={{ scope: 'all' }} fields={[{ key: 'organization_id', label: 'Organization ID', required: true }, { key: 'scope', label: 'Scope (all, or a record class)', required: true }, { key: 'reason', label: 'Reason', type: 'textarea', required: true }]} onSubmit={async v => { await post('/api/console/holds', v); state.reload() }} /></details>}
      </Panel>
      <Panel title="Deletion runs"><Table rows={d.runs} empty="No deletions have run." columns={[{ label: 'When', render: r => dateTime(r.ran_at) }, { label: 'Organization', render: r => r.legal_name || r.organization_id }, { label: 'Class', render: r => label(r.record_class) }, { label: 'Deleted', key: 'deleted_count' }]} /><p className="app-fineprint">Residual copies remain in backups until the backup rotation cycle overwrites them.</p></Panel>
    </>}</Loadable></>
}

function Audit() {
  const params = new URLSearchParams(window.location.search)
  const [filters, setFilters] = useState({ org: params.get('org') || '', event: '', actor: '', from: '', to: '' })
  const qs = new URLSearchParams(Object.entries(filters).filter(([, v]) => v)).toString()
  const state = useLoad(() => get(`/api/console/audit?${qs}`), [qs])
  const [verify, setVerify] = useState(null)
  return <><Title intro="Append-only, hash-chained record of billing, cancellation, refund, privacy, policy, access and security events. Searches are themselves logged.">Audit log</Title>
    <Panel actions={<Button variant="secondary" onClick={async () => setVerify(await get('/api/console/audit/verify'))}>Verify integrity</Button>}>
      {verify && <Notice tone={verify.valid ? 'good' : 'bad'}>{verify.valid ? `Chain intact across ${verify.count} events.` : `Chain broken at event ${verify.brokenAt}.`}</Notice>}
      <div className="app-filters">{[['org', 'Organization ID'], ['event', 'Event prefix, e.g. refund.'], ['actor', 'Actor email'], ['from', 'From (YYYY-MM-DD)'], ['to', 'To (YYYY-MM-DD)']].map(([k, ph]) => <input key={k} placeholder={ph} value={filters[k]} onChange={e => setFilters({ ...filters, [k]: e.target.value })} aria-label={ph} />)}</div>
      <Loadable state={state}>{rows => <Table rows={rows} columns={[{ label: '#', key: 'seq' }, { label: 'When', render: a => dateTime(a.at) }, { label: 'Actor', render: a => a.actor_email || label(a.actor_type) }, { label: 'Organization', render: a => a.legal_name || '—' }, { label: 'Event', key: 'event' }, { label: 'Target', render: a => a.target_type ? `${a.target_type}` : '—' }, { label: 'Context', render: a => a.context ? <code className="app-code">{JSON.stringify(a.context)}</code> : '—' }]} />}</Loadable>
    </Panel></>
}

function Outbox() {
  const state = useLoad(() => get('/api/console/outbox'))
  return <><Title intro="Every customer notification is queued here. Connect an email provider to deliver them.">Email outbox</Title>
    <Loadable state={state}>{rows => rows.map(m => <details key={m.id} className="app-details app-mail"><summary><b>{m.subject}</b> → {m.to_email} · {dateTime(m.created_at)}</summary><pre className="app-pre">{m.body}</pre></details>)}</Loadable></>
}

function Feedback() {
  const state = useLoad(() => get('/api/console/feedback'))
  return <><Title intro="Product suggestions. Kept separate from customer content.">Feedback</Title><Panel><Loadable state={state}>{rows => <Table rows={rows} columns={[{ label: 'When', render: f => date(f.created_at) }, { label: 'Organization', key: 'legal_name' }, { label: 'Type', render: f => label(f.category) }, { label: 'Suggestion', key: 'body' }]} />}</Loadable></Panel></>
}

function ReferenceData({ can }) {
  const holidays = useLoad(() => get('/api/console/holidays'))
  const integrations = useLoad(() => get('/api/console/integrations'))
  return <><Title intro="Public holidays drive working-day refund targets. Integrations appear on the public integrations page.">Reference data</Title>
    <div className="app-grid">
      <Panel title="Public holidays"><Loadable state={holidays}>{rows => <Table rows={rows} columns={[{ label: 'Date', key: 'date' }, { label: 'Holiday', key: 'name' }, { label: '', render: h => can('retention.manage') && <Button variant="link" onClick={async () => { await del(`/api/console/holidays/${h.date}`); holidays.reload() }}>Remove</Button> }]} />}</Loadable>
        {can('retention.manage') && <Form submitLabel="Save holiday" resetOnSuccess fields={[{ key: 'date', label: 'Date', type: 'date', required: true }, { key: 'name', label: 'Name', required: true }]} onSubmit={async v => { await post('/api/console/holidays', v); holidays.reload() }} />}</Panel>
      <Panel title="Integrations"><Loadable state={integrations}>{rows => <Table rows={rows} columns={[{ label: 'Name', key: 'name' }, { label: 'Category', render: i => label(i.category) }, { label: 'Provider', key: 'provider' }, { label: 'Availability', key: 'availability' }, { label: 'Enabled orgs', key: 'enabled_orgs' },
        { label: '', render: i => can('policies.manage') && <Button variant="link" onClick={async () => { const availability = window.prompt('Availability text:', i.availability); if (availability) { await patch(`/api/console/integrations/${i.code}`, { availability }); integrations.reload() } }}>Edit</Button> }]} />}</Loadable></Panel>
    </div></>
}

function Staff() {
  const state = useLoad(() => get('/api/console/staff'))
  return <><Title intro="Least privilege: give each person only the role they need. No role reads customer content without a grant.">Staff</Title>
    <Loadable state={state}>{d => <>
      <Panel><Table rows={d.staff} columns={[{ label: 'Name', key: 'name' }, { label: 'Email', key: 'email' },
        { label: 'Role', render: s => <select value={s.staff_role} aria-label="Role" onChange={async e => { try { await patch(`/api/console/staff/${s.id}`, { staff_role: e.target.value }); state.reload() } catch (err) { alert(err.message) } }}>{Object.keys(d.roles).map(r => <option key={r} value={r}>{label(r)}</option>)}</select> },
        { label: 'Status', render: s => <Badge value={s.status} /> },
        { label: '', render: s => <Button variant="link" onClick={async () => { await patch(`/api/console/staff/${s.id}`, { status: s.status === 'active' ? 'disabled' : 'active' }); state.reload() }}>{s.status === 'active' ? 'Disable' : 'Enable'}</Button> }]} /></Panel>
      <Panel title="Add staff member"><Form submitLabel="Add" resetOnSuccess success="Staff member added." fields={[{ key: 'name', label: 'Name', required: true }, { key: 'email', label: 'Email', type: 'email', required: true }, { key: 'staff_role', label: 'Role', type: 'select', required: true, options: Object.keys(d.roles).map(r => [r, label(r)]) }, { key: 'password', label: 'Initial password', type: 'password', required: true }]} onSubmit={async v => { await post('/api/console/staff', v); state.reload() }} /></Panel>
      <Panel title="Role permissions"><Table rows={Object.entries(d.roles).map(([role, perms]) => ({ id: role, role, perms }))} columns={[{ label: 'Role', render: r => label(r.role) }, { label: 'Permissions', render: r => r.perms.join(', ') }]} /></Panel>
    </>}</Loadable></>
}
