import { useState } from 'react'
import { get, post, setActiveOrg } from './api.js'
import { Form, Loadable, Notice, Table, money, date, label, useLoad, navigate, Link, ErrorNote } from './ui.jsx'
import { Layout } from '../Pages.jsx'

const PRODUCT_OPTIONS = [['digital_school', 'Digital School'], ['legal', 'Legal Management System'], ['finance', 'Finance Management System']]
const interval = m => m === 1 ? 'month' : m === 12 ? 'year' : `${m} months`

function Heading({ eyebrow, title, intro }) {
  return <section className="local-page-heading"><span className="local-eyebrow">{eyebrow}</span><h1>{title}</h1>{intro && <p>{intro}</p>}</section>
}

// FR-06 / FR-07: plan fees, intervals, setup charges, tax and renewal terms are shown before signup.
export function PricingPage() {
  const state = useLoad(() => get('/api/public/catalog'))
  const [product, setProduct] = useState('digital_school')
  return <Layout><Heading eyebrow="PLANS" title="Clear pricing, no surprises." intro="Every price below shows what you pay today, what renews and when. Automatic renewal is always your choice at checkout." />
    <section className="local-content"><Loadable state={state}>{data => <>
      <div className="app-tabs" role="tablist">{data.products.map(p => <button key={p.code} role="tab" aria-selected={product === p.code} className={product === p.code ? 'is-active' : ''} onClick={() => setProduct(p.code)}>{p.name}</button>)}</div>
      <div className="local-card-grid">{data.products.find(p => p.code === product)?.plans.map(plan => <article className="local-card pricing-card app-price-card" key={plan.id}>
        <span className="local-eyebrow">{interval(plan.interval_months).toUpperCase()}LY BILLING</span>
        <h2>{plan.name}</h2><p>{plan.description}</p>
        <p className="app-price">{money(plan.amount, plan.currency)} <small>/ {interval(plan.interval_months)} + tax</small></p>
        <dl className="app-terms">
          {plan.setup_fee > 0 && <><dt>One-time setup</dt><dd>{money(plan.setup_fee, plan.currency)}</dd></>}
          <dt>Tax</dt><dd>{plan.tax_rate_bp / 100}% — {plan.tax_label}</dd>
          <dt>First charge</dt><dd>{money(plan.first_charge, plan.currency)} incl. tax</dd>
          <dt>If you turn on auto-renew</dt><dd>{money(plan.renewal_amount, plan.currency)} every {interval(plan.interval_months)} until you cancel</dd>
          <dt>Users / records</dt><dd>{plan.user_limit} users · {plan.record_limit.toLocaleString()} records</dd>
          <dt>Support</dt><dd>{plan.support_commitment}</dd>
        </dl>
        <ul>{plan.features.map(f => <li key={f}>{f}</li>)}</ul>
        <Link className="local-button" to={`/signup?plan=${plan.id}`}>Choose {plan.name} →</Link>
      </article>)}</div>
      <p className="app-fineprint">Prices are in Pakistani rupees. Cancel any time before renewal to stop the next charge; access continues through the paid period. See the <Link to="/refund-policy">Cancellation and Refund Policy</Link> and <Link to="/terms">Terms</Link>. Enterprise, setup, training and white-label services are quoted in a written order.</p>
    </>}</Loadable></section></Layout>
}

// FR-29: policies are versioned with effective dates; older versions remain readable.
export function PolicyPage({ type }) {
  const [version, setVersion] = useState('')
  const state = useLoad(() => get(`/api/public/policies/${type}${version ? `?version=${encodeURIComponent(version)}` : ''}`), [type, version])
  return <Layout><Loadable state={state}>{doc => <article className="article-page app-policy">
    <span className="local-eyebrow">NOVU LABS · {label(doc.type).toUpperCase()}</span>
    <h1>{doc.title}</h1>
    <p className="article-lead">Version {doc.version} · Effective {date(doc.effective_date)}{doc.status === 'retired' && ' · Superseded'}</p>
    {doc.versions.length > 1 && <label className="app-inline-select">Version <select value={version || doc.version} onChange={e => setVersion(e.target.value)}>{doc.versions.map(v => <option key={v.version} value={v.version}>{v.version} — effective {date(v.effective_date)}{v.status === 'retired' ? ' (superseded)' : ''}</option>)}</select></label>}
    {doc.material_change && doc.summary_of_changes && <Notice>What changed: {doc.summary_of_changes}</Notice>}
    <div className="app-policy-body">{doc.body.split(/\n\n+/).map((para, i) => <p key={i}>{para}</p>)}</div>
    <p className="app-fineprint">{doc.operator.legalName} · {doc.operator.address} · Support: {doc.operator.supportEmail} · Privacy: {doc.operator.privacyEmail}</p>
  </article>}</Loadable></Layout>
}

export function AuthPage({ mode }) {
  const policies = useLoad(() => get('/api/public/policies'))
  const planId = new URLSearchParams(window.location.search).get('plan')
  const after = res => {
    if (res?.organization_id) setActiveOrg(res.organization_id)
    navigate(res?.staff ? '/console' : planId ? `/app/plans?price=${planId}` : '/app')
  }
  if (mode === 'login') {
    return <Layout><section className="form-page"><div><span className="local-eyebrow">YOUR WORKSPACE</span><h1>Welcome back</h1><p>Choose the role your school assigned to your account.</p></div>
      <Form submitLabel="Sign in" initial={{ portal_role: 'admin' }} fields={[{ key: 'portal_role', label: 'Sign in as', type: 'select', required: true, options: [['admin', 'Admin'], ['employee', 'Employee / Teacher'], ['student', 'Student'], ['guardian', 'Guardian']] }, { key: 'email', label: 'Email', type: 'email', required: true }, { key: 'password', label: 'Password', type: 'password', required: true }]}
        onSubmit={async v => { setActiveOrg(null); after(await post('/api/auth/login', v)) }}>
        {() => <p className="app-fineprint">New here? <Link to="/signup">Create an account</Link></p>}
      </Form></section></Layout>
  }
  return <Layout><section className="form-page"><div><span className="local-eyebrow">GET STARTED</span><h1>Create your organization’s account</h1><p>You’ll be the owner. You can choose a plan and invite your team next.</p></div>
    <Loadable state={policies}>{list => {
      const terms = list.find(p => p.type === 'terms' && p.status === 'published')
      const privacy = list.find(p => p.type === 'privacy' && p.status === 'published')
      return <Form submitLabel="Create account" initial={{ org_type: 'school' }}
        fields={[
          { key: 'organization_name', label: 'Organization name', required: true, placeholder: 'Green Valley School' },
          { key: 'org_type', label: 'Organization type', type: 'select', options: [['school', 'School or academy'], ['law_firm', 'Law firm'], ['business', 'Business'], ['other', 'Other']] },
          { key: 'name', label: 'Your name', required: true },
          { key: 'email', label: 'Work email', type: 'email', required: true },
          { key: 'password', label: 'Password', type: 'password', required: true, help: 'At least 10 characters.' },
          { key: 'accept', label: `I am authorized to act for this organization and accept the Terms (v${terms?.version}) and acknowledge the Privacy Policy (v${privacy?.version}).`, type: 'checkbox' },
        ]}
        onSubmit={async v => after(await post('/api/auth/signup', { ...v, accepted_policy_ids: v.accept ? [terms.id, privacy.id] : [] }))}>
        {() => <p className="app-fineprint">Read the <a href="/terms" target="_blank">Terms</a> and <a href="/privacy" target="_blank">Privacy Policy</a>. Already have an account? <Link to="/login">Sign in</Link></p>}
      </Form>
    }}</Loadable></section></Layout>
}

// FR-08: support-request cancellation for customers who cannot use the account control.
export function CancelPage() {
  return <Layout><section className="form-page"><div><span className="local-eyebrow">CANCEL A SUBSCRIPTION</span><h1>Cancel your subscription</h1>
    <p>Owners can cancel instantly from <Link to="/app/billing">Billing</Link> in the portal. If you can’t sign in, use this form. We’ll acknowledge it by email and confirm the effective date.</p>
    <p className="app-fineprint">Requests received before your renewal date stop the next renewal charge. Access continues through the period you’ve paid for. You don’t need to give a reason.</p></div>
    <Form submitLabel="Submit cancellation request" resetOnSuccess
      success={r => `Received on ${date(r.submitted_at)}. We've emailed an acknowledgement and will confirm the effective date.`}
      fields={[
        { key: 'organization_name', label: 'Organization', required: true },
        { key: 'product_code', label: 'Product', type: 'select', options: PRODUCT_OPTIONS, required: true },
        { key: 'account_email', label: 'Account email', type: 'email', required: true },
        { key: 'invoice_ref', label: 'Invoice or transaction reference', required: true, placeholder: 'INV-00012 or PAY-00034' },
        { key: 'reason', label: 'Reason (optional)', type: 'textarea', help: 'Optional — it helps us improve.' },
      ]}
      onSubmit={v => post('/api/public/cancellations', v)} /></section></Layout>
}

export function RefundRequestPage() {
  const reasons = useLoad(() => get('/api/public/refund-reasons'))
  return <Layout><section className="form-page"><div><span className="local-eyebrow">REFUND REQUEST</span><h1>Request a refund</h1>
    <p>For your first subscription payment, please ask within 7 calendar days of paying. We also review renewal charges after a timely cancellation, billing errors and service failures.</p>
    <p className="app-fineprint">This voluntary window does not reduce any right or longer period you have under applicable law. We aim to respond to complete requests within 7 working days and to initiate approved refunds within 14 working days. <strong>Never send your full card number or CVV.</strong></p></div>
    <Loadable state={reasons}>{list => <Form submitLabel="Submit refund request" resetOnSuccess
      success={r => `Request ${r.number} received. We aim to respond by ${date(r.response_due)}.`}
      fields={[
        { key: 'transaction_ref', label: 'Transaction or invoice reference', required: true, placeholder: 'PAY-00034' },
        { key: 'transaction_date', label: 'Payment date', type: 'date', required: true },
        { key: 'product_code', label: 'Product', type: 'select', options: PRODUCT_OPTIONS },
        { key: 'account_email', label: 'Account email', type: 'email', required: true },
        { key: 'reason_code', label: 'Reason', type: 'select', required: true, options: Object.entries(list) },
        { key: 'description', label: 'What happened?', type: 'textarea', required: true },
      ]}
      onSubmit={v => post('/api/public/refunds', v)} />}</Loadable></section></Layout>
}

// FR-21: access, correction and deletion requests with email verification.
export function PrivacyRequestPage() {
  const [pending, setPending] = useState(null)
  const [verified, setVerified] = useState(null)
  return <Layout><section className="form-page"><div><span className="local-eyebrow">PRIVACY REQUEST</span><h1>Access, correct or delete your information</h1>
    <p>We verify every request by email. If a school, law firm or business that uses our service controls your records, we’ll pass your request to them and tell you.</p>
    <p className="app-fineprint">Some records must be kept by law (for example tax and billing records), and deleted data can remain in backups until they rotate.</p></div>
    {verified ? <Notice tone="good">Request {verified} is verified. We’ll be in touch by email.</Notice>
      : pending ? <Form submitLabel="Verify" fields={[{ key: 'code', label: `Enter the 6-digit code we emailed for ${pending.number}`, required: true }]}
        onSubmit={async v => setVerified((await post(`/api/public/privacy-requests/${pending.id}/verify`, v)).number)} />
        : <Form submitLabel="Continue"
          fields={[
            { key: 'requester_name', label: 'Your name', required: true },
            { key: 'requester_email', label: 'Your email', type: 'email', required: true },
            { key: 'type', label: 'Request', type: 'select', required: true, options: [['access', 'Access my information'], ['correction', 'Correct my information'], ['deletion', 'Delete my information']] },
            { key: 'organization_name', label: 'Organization that holds your records (if known)', help: 'For example your child’s school.' },
            { key: 'description', label: 'Details', type: 'textarea', required: true },
          ]}
          onSubmit={async v => setPending(await post('/api/public/privacy-requests', v))} />}
  </section></Layout>
}

// FR-27: integrations and their separate terms/availability.
export function IntegrationsPage() {
  const state = useLoad(() => get('/api/public/integrations'))
  return <Layout><Heading eyebrow="INTEGRATIONS" title="Connected services" intro="Integrations are provided by third parties under their own terms. Availability depends on your plan and order." />
    <section className="local-content"><Loadable state={state}>{rows => <Table rows={rows} columns={[
      { label: 'Service', render: r => <><b>{r.name}</b><br /><small className="ui-muted">{r.description}</small></> },
      { label: 'Type', render: r => label(r.category) },
      { label: 'Provider', key: 'provider' },
      { label: 'Availability', key: 'availability' },
      { label: 'Shares your content', render: r => r.sends_customer_content ? 'Yes, when enabled' : 'No' },
      { label: 'Terms', render: r => r.terms_url ? <a href={r.terms_url} target="_blank" rel="noreferrer">Provider terms</a> : '—' },
    ]} />}</Loadable></section></Layout>
}

export function SandboxPayPage() {
  const id = new URLSearchParams(window.location.search).get('payment')
  const state = useLoad(() => get(`/api/payments/sandbox/${id}`), [id])
  const [error, setError] = useState(null)
  const complete = async outcome => {
    try { await post(`/api/payments/sandbox/${id}/complete`, { outcome }); navigate(`/app/billing?paid=${outcome === 'success' ? id : ''}`) } catch (e) { setError(e) }
  }
  return <Layout><section className="form-page"><div><span className="local-eyebrow">TEST CHECKOUT</span><h1>Payment sandbox</h1>
    <p>This page stands in for Safepay’s hosted checkout while the server runs in sandbox mode. No card details are collected here or anywhere in the platform.</p></div>
    <Loadable state={state}>{p => <div className="local-form">
      <p><b>{money(p.amount, p.currency)}</b> for invoice {p.invoice_number}<br /><small className="ui-muted">Payment reference {p.reference} · {label(p.status)}</small></p>
      <ErrorNote error={error} />
      <div className="ui-actions"><button className="ui-button ui-button-primary" onClick={() => complete('success')}>Simulate successful payment</button><button className="ui-button ui-button-secondary" onClick={() => complete('fail')}>Simulate failure</button></div>
    </div>}</Loadable></section></Layout>
}
