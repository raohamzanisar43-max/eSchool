import { useState } from 'react'
import { get, post, patch, put, del, download, getActiveOrg, setActiveOrg } from './api.js'
import { Badge, Button, ErrorNote, Field, Form, Link, Loadable, Notice, Panel, Stat, Table, date, dateTime, label, money, navigate, useLoad, usePath } from './ui.jsx'

const NAV = [
  ['/app/billing', 'Subscription billing', 'billing.view'],
  ['/app/plans', 'Plans', 'billing.manage'],
  ['/app/team', 'Team & roles', 'members.manage'],
  ['/app/data', 'Data & privacy', 'export.run'],
  ['/app/support', 'Support', 'tickets.create'],
]

const SCHOOL_PERMISSIONS = {
  student: ['students.read', 'students.manage'], guardian: ['students.read', 'students.manage'], staff: ['students.read', 'students.manage'],
  attendance: ['attendance.read', 'attendance.manage'], fee: ['fees.read', 'fees.manage'], fee_structure: ['fees.read', 'fees.manage'],
  fee_discount: ['fees.read', 'fees.manage'], fee_carry_forward: ['fees.read', 'fees.manage'], class: ['academics.read', 'academics.manage'],
  subject: ['academics.read', 'academics.manage'], timetable: ['academics.read', 'academics.manage'], homework: ['academics.read', 'academics.manage'],
  live_class: ['academics.read', 'academics.manage'], exam: ['exams.read', 'exams.manage'], class_test: ['exams.read', 'exams.manage'],
  question_paper: ['exams.read', 'exams.manage'], result: ['exams.read', 'results.manage'], account: ['finance.read', 'finance.manage'],
  store_item: ['finance.read', 'finance.manage'], salary: ['payroll.read', 'payroll.manage'], communication: ['communications.read', 'communications.manage'],
  message: ['communications.read', 'communications.manage'], event: ['communications.read', 'communications.manage'], report: ['reports.read', 'reports.read'],
  certificate: ['reports.read', 'reports.read'], behavior: ['students.read', 'students.manage'], sms_service: ['integrations.manage', 'integrations.manage'],
  school_branding: ['reports.read', 'org.manage'], academic_session: ['academics.read', 'academics.manage'],
}

const canReadSchoolType = (type, can) => can('records.read') || can(SCHOOL_PERMISSIONS[type]?.[0])
const canWriteSchoolType = (type, can) => SCHOOL_PERMISSIONS[type]
  ? can(SCHOOL_PERMISSIONS[type][1])
  : can('records.write')

const SCHOOL_MENU = [
  { label: 'Classes', type: 'class', icon: '▦', permission: 'academics.read' },
  { label: 'Academic sessions', type: 'academic_session', icon: '▦', permission: 'academics.read' },
  { label: 'Subjects', type: 'subject', icon: '▤', permission: 'academics.read' },
  { label: 'Students', type: 'student', icon: '♙', permission: 'students.read' },
  { label: 'Disabled Students', type: 'student', status: 'disabled', icon: '♙', permission: 'students.read', to: '/app/records?type=student&status=disabled' },
  { label: 'Promotion', icon: '↑', permission: 'students.manage', to: '/app/students/promotion' },
  { label: 'Employees', type: 'staff', icon: '♧', permission: 'students.read' },
  { label: 'Accounts', type: 'account', icon: '▤', permission: 'finance.read' },
  { label: 'Fees', type: 'fee', icon: '▣', permission: 'fees.read' },
  { label: 'Salary', type: 'salary', icon: '▱', permission: 'payroll.read' },
  { label: 'Attendance', type: 'attendance', icon: '◷', permission: 'attendance.read' },
  { label: 'Timetable', type: 'timetable', icon: '▦', permission: 'academics.read' },
  { label: 'Homework', type: 'homework', icon: '▧', permission: 'academics.read' },
  { label: 'Behaviour & Skills', type: 'behavior', icon: '◎', permission: 'students.read' },
  { label: 'Online Store & POS', type: 'store_item', icon: '▣', permission: 'finance.read' },
  { label: 'WhatsApp', to: '/app/settings', icon: '◉', permission: 'integrations.manage', locked: true },
  { label: 'Messaging', type: 'message', icon: '▱', permission: 'communications.read' },
  { label: 'SMS Services', type: 'sms_service', icon: '✉', permission: 'integrations.manage' },
  { label: 'Live Class', type: 'live_class', icon: '◉', permission: 'academics.read' },
  { label: 'Question Paper', type: 'question_paper', icon: '▤', permission: 'exams.read' },
  { label: 'Exams', type: 'exam', icon: '✎', permission: 'exams.read' },
  { label: 'Class Tests', type: 'class_test', icon: '✦', permission: 'exams.read' },
  { label: 'Reports', type: 'report', icon: '▱', permission: 'reports.read' },
  { label: 'Certificates', type: 'certificate', icon: '▣', permission: 'reports.read' },
  { label: 'School branding', type: 'school_branding', icon: '✧', permission: 'org.manage' },
]

export default function PortalApp() {
  const path = usePath().split('?')[0]
  const me = useLoad(() => get('/api/auth/me'))
  if (me.loading) return <div className="app-loading">Loading…</div>
  if (me.error || !me.data?.user) { navigate('/login'); return null }
  const { user, memberships } = me.data
  if (user.staff_role && !memberships.length) { navigate('/console'); return null }
  if (!memberships.length) return <Shell user={user}><Notice>Your account isn’t linked to an organization. Ask your administrator to add you.</Notice></Shell>
  const active = memberships.find(m => m.organization_id === getActiveOrg()) || memberships[0]
  if (getActiveOrg() !== active.organization_id) setActiveOrg(active.organization_id)
  const can = p => !p || active.permissions.includes(p)
  const switchOrg = id => { setActiveOrg(id); window.location.reload() }
  return <Shell user={user} membership={active} memberships={memberships} can={can} path={path} onSwitch={switchOrg}>
    {active.org_status === 'restricted' && <Notice tone="bad">This account is {active.restriction_level === 'blocked' ? 'suspended' : 'read-only'} by Novu Labs. You can still contact support, view billing and export your data.</Notice>}
    {active.pending_policies?.length > 0 && <PolicyBanner policies={active.pending_policies} onDone={me.reload} />}
    <Route path={path} can={can} user={user} portalRole={active.portal_role || 'admin'} membership={active} />
  </Shell>
}

function Shell({ user, membership, memberships = [], can = () => false, path, onSwitch, children }) {
  const [open, setOpen] = useState(false)
  const [menuSearch, setMenuSearch] = useState('')
  const visibleSchoolMenu = SCHOOL_MENU.filter(item => can(item.permission) && item.label.toLowerCase().includes(menuSearch.trim().toLowerCase()))
  return <div className="app-shell">
    <aside className={`app-side ${open ? 'is-open' : ''}`}>
      <a className="brand" href="/"><span className="brand-mark">S</span><span>Skoolify<span className="brand-dot">.</span></span></a>
      {memberships.length > 1 ? <select className="app-org-switch" value={membership.organization_id} onChange={e => onSwitch(e.target.value)} aria-label="Organization">{memberships.map(m => <option key={m.organization_id} value={m.organization_id}>{m.legal_name}</option>)}</select>
        : membership && <p className="app-org-name">{membership.legal_name}<small>{membership.role_name}</small></p>}
      <label className="app-menu-search"><span aria-hidden="true">⌕</span><input value={menuSearch} onChange={e => setMenuSearch(e.target.value)} placeholder="Search menu…" aria-label="Search menu" /></label>
      <nav className="app-school-nav" aria-label="School workspace">
        <Link to="/app" onClick={() => setOpen(false)} className={path === '/app' ? 'is-active' : ''}><span className="app-nav-icon">⌂</span><span>Dashboard</span></Link>
        {can('integrations.manage') && <Link to="/app/settings" onClick={() => setOpen(false)} className={path === '/app/settings' ? 'is-active' : ''}><span className="app-nav-icon">✧</span><span>AI Assistant</span><small className="app-nav-status">Off</small></Link>}
        {can('org.manage') && <Link to="/app/settings" onClick={() => setOpen(false)} className={path === '/app/settings' ? 'is-active' : ''}><span className="app-nav-icon">⚙</span><span>General Settings</span></Link>}
        {visibleSchoolMenu.map(item => {
          const to = item.to || `/app/records?type=${item.type}`
          const query = new URLSearchParams(window.location.search)
          const active = item.status ? path === '/app/records' && query.get('type') === item.type && query.get('status') === item.status
            : item.type ? path === '/app/records' && query.get('type') === item.type && query.get('status') !== 'disabled'
              : path === item.to
          return <Link key={item.label} to={to} title={item.locked ? 'Configure WhatsApp availability in Settings' : item.label} onClick={() => setOpen(false)} className={`${active ? 'is-active' : ''} ${item.locked ? 'is-locked' : ''}`}><span className="app-nav-icon">{item.icon}</span><span>{item.label}</span>{item.locked && <small className="app-nav-lock" aria-label="Configure in settings">⌑</small>}</Link>
        })}
        {!!menuSearch.trim() && !visibleSchoolMenu.length && <span className="app-menu-empty">No matching sections</span>}
      </nav>
      <div className="app-nav-secondary"><small>ACCOUNT & SUPPORT</small><nav>{NAV.filter(([, , p]) => can(p)).map(([to, text]) => <Link key={to} to={to} onClick={() => setOpen(false)} className={path === to || path?.startsWith(`${to}/`) ? 'is-active' : ''}>{text}</Link>)}</nav></div>
      <div className="app-side-foot">{user.staff_role && <a href="/console">Staff console</a>}<span>{user.email}</span><button className="app-link" onClick={async () => { await post('/api/auth/logout'); setActiveOrg(null); window.location.href = '/login' }}>Sign out</button></div>
    </aside>
    <main className="app-main"><button className="app-menu" onClick={() => setOpen(!open)} aria-label="Menu">☰</button>{children}</main>
  </div>
}

function PolicyBanner({ policies, onDone }) {
  const [accepted, setAccepted] = useState(false)
  return <Notice tone="warn"><b>Updated policies need your review.</b> {policies.map(p => <span key={p.id}> <a href={`/policies/${p.type}`} target="_blank">{p.title} v{p.version}</a> (effective {date(p.effective_date)}){p.summary_of_changes && ` — ${p.summary_of_changes}`}.</span>)}
    <label className="ui-check"><input type="checkbox" checked={accepted} onChange={e => setAccepted(e.target.checked)} /><span>I have read and accept the updated policies on behalf of my organization.</span></label>
    <Button disabled={!accepted} onClick={async () => { await post('/api/portal/policies/accept', { policy_ids: policies.map(p => p.id) }); onDone() }}>Accept</Button></Notice>
}

function Route({ path, can, user, portalRole, membership }) {
  const [, , section, id] = path.split('/')
  switch (section) {
    case undefined: case '': return <RoleDashboard role={portalRole} can={can} membership={membership} />
    case 'plans': return <Plans />
    case 'orders': return <OrderPage id={id} can={can} />
    case 'billing': return <Billing can={can} />
    case 'invoices': return <InvoicePage id={id} />
    case 'refunds': return <RefundPage id={id} can={can} />
    case 'records': return <Records key={window.location.search} can={can} />
    case 'students': return id === 'import' ? <StudentImportPage /> : id === 'promotion' ? <StudentPromotionPage /> : <Notice>Page not found. <Link to="/app">Back to dashboard</Link></Notice>
    case 'team': return <Team />
    case 'data': return <DataPrivacy can={can} />
    case 'support': return id ? <TicketPage id={id} /> : <Support />
    case 'settings': return <Settings can={can} user={user} />
    default: return <Notice>Page not found. <Link to="/app">Back to overview</Link></Notice>
  }
}

const PageTitle = ({ title, intro, children }) => <header className="app-title"><div><h1>{title}</h1>{intro && <p>{intro}</p>}</div>{children}</header>

const schoolMoney = value => `PKR ${Number(value || 0).toLocaleString('en-PK', { maximumFractionDigits: 2 })}`

function RoleDashboard({ role, can }) {
  const location = usePath()
  const search = role === 'guardian' ? window.location.search : ''
  const state = useLoad(() => get(`/api/v1/dashboard/${role}/${search}`), [role, search])
  return <Loadable state={state}>{data => {
    if (role === 'admin') return <AdminDashboard data={data} />
    if (role === 'employee') return <EmployeeDashboard data={data} />
    if (role === 'student') return <StudentDashboard data={data} />
    if (role === 'guardian') return <GuardianDashboard data={data} />
    return <Notice>Your school hasn’t assigned a dashboard role to this account.</Notice>
  }}</Loadable>
}

function AdminDashboard({ data }) {
  const actions = data.quick_actions || {}
  const shortcut = type => `/app/records?type=${type}&action=add`
  return <>
    <PageTitle title={`Welcome, ${data.organization}`} intro={new Date(`${data.date}T00:00:00`).toLocaleDateString('en-PK', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })} />
    <div className="app-stats app-school-stats">
      {data.counts.students !== null && <Stat label="Active students" value={data.counts.students.toLocaleString()} />}
      {data.counts.staff !== null && <Stat label="Staff" value={data.counts.staff.toLocaleString()} />}
      {data.counts.classes !== null && <Stat label="Classes" value={data.counts.classes.toLocaleString()} />}
      {data.attendance && <Stat label="Attendance entries today" value={data.attendance.today.toLocaleString()} />}
    </div>
    <div className="app-dashboard-actions">
      {actions.add_student && <Link to={shortcut('student')}>＋ Add student</Link>}
      {actions.collect_fees && <Link to={shortcut('fee')}>＋ Collect fees</Link>}
      {actions.mark_attendance && <Link to={shortcut('attendance')}>＋ Mark attendance</Link>}
      {actions.send_announcement && <Link to={shortcut('communication')}>＋ Send announcement</Link>}
      {actions.add_student && <Link to="/app/students/import">⇧ Import CSV</Link>}
      {actions.students_promote && <Link to="/app/students/promotion">↑ Promote students</Link>}
    </div>
    <div className="app-grid app-dashboard-grid">
      {data.attendance && <Panel title="Today’s attendance by class" actions={<Link to="/app/records?type=attendance">View attendance</Link>}>
        <Table rows={data.attendance.by_class} empty="No attendance has been marked today." columns={[{ label: 'Class', key: 'class' }, { label: 'Present', key: 'present' }, { label: 'Absent', key: 'absent' }, { label: 'Late', key: 'late' }, { label: 'Total', key: 'total' }]} />
      </Panel>}
      {data.fees && <Panel title="Fees overview" actions={<Link to="/app/records?type=fee&status=defaulters">Defaulters ({data.fees.defaulters_count}) →</Link>}>
        <div className="app-fee-totals"><Stat label="Collected today" value={schoolMoney(data.fees.collected_today)} /><Stat label="Collected this month" value={schoolMoney(data.fees.collected_month)} /><Stat label="Outstanding" value={schoolMoney(data.fees.outstanding)} tone={data.fees.outstanding ? 'warn' : undefined} /></div>
        <Table rows={data.fees.defaulters.slice(0, 5)} empty="No overdue balances." columns={[{ label: 'Student', key: 'student_admission_no' }, { label: 'Fee head', key: 'fee_head' }, { label: 'Due date', render: row => date(row.due_on) }, { label: 'Balance', render: row => schoolMoney(row.balance) }]} />
      </Panel>}
      {data.exams && <Panel title="Exams & assessments" actions={<Link to="/app/records?type=exam">Manage exams →</Link>}>
        <b>{data.exams.active.length} active</b>{data.exams.active.map(exam => <p className="app-dashboard-row" key={exam.id}>{exam.title} · {exam.class}</p>)}
        <h3>Upcoming</h3>{data.exams.upcoming.length ? data.exams.upcoming.slice(0, 4).map(exam => <p className="app-dashboard-row" key={exam.id}><b>{exam.title}</b> · {exam.class} · {date(exam.starts_on)}</p>) : <p className="ui-muted">No upcoming exam dates.</p>}
      </Panel>}
      {data.finance && <Panel title="Income vs expenses" actions={<Link to="/app/records?type=account">View accounts →</Link>}>
        <div className="app-fee-totals"><Stat label="Income this month" value={schoolMoney(data.finance.income_month)} /><Stat label="Expenses this month" value={schoolMoney(data.finance.expenses_month)} /></div>
      </Panel>}
      {data.announcements && <Panel title="Announcements" actions={<Link to="/app/records?type=communication">All communications →</Link>}>
        {data.announcements.length ? data.announcements.map(item => <article className="app-dashboard-notice" key={item.id}><b>{item.subject}</b><small>{item.audience || 'School community'} · {dateTime(item.created_at)}</small><p>{item.message}</p></article>) : <p className="ui-muted">No announcements yet.</p>}
      </Panel>}
      {data.events && <Panel title="Upcoming events">
        {data.events.length ? data.events.map(event => <p className="app-dashboard-row" key={event.id}><b>{date(event.starts_on)}</b> · {event.title}</p>) : <p className="ui-muted">No upcoming events.</p>}
      </Panel>}
    </div>
    {data.subscription && <Panel title="Skoolify subscription" className="app-subscription-card">
      <div className="app-subscription-summary"><div><small>Current plan</small><b>{data.subscription.plan}</b></div><div><small>Users</small><b>{data.subscription.user_usage}{data.subscription.user_limit ? ` / ${data.subscription.user_limit}` : ''}</b></div><div><small>Next renewal</small><b>{date(data.subscription.next_renewal)}</b></div></div>
      <div className="ui-actions">{data.subscription.can_cancel && <Link className="ui-button ui-button-secondary" to="/app/billing">Cancel subscription</Link>}{data.subscription.can_request_refund && <Link className="ui-button ui-button-secondary" to="/app/refunds">Request refund</Link>}{data.subscription.can_export && <Link className="ui-button ui-button-secondary" to="/app/data">Export data</Link>}</div>
    </Panel>}
  </>
}

function EmployeeDashboard({ data }) {
  return <>
    <PageTitle title={`Welcome, ${data.staff_profile?.name || 'school team member'}`} intro={`${data.organization} · ${date(data.date)}`} />
    <div className="app-dashboard-actions">{data.attendance_action && <Link to="/app/records?type=attendance&action=add">＋ Mark attendance</Link>}{data.homework_action && <Link to="/app/records?type=homework&action=add">＋ Post homework</Link>}{data.results_action && <Link to="/app/records?type=result&action=add">＋ Enter marks</Link>}</div>
    <div className="app-grid app-dashboard-grid">
      {data.timetable && <Panel title="Today’s timetable"><Table rows={data.timetable} empty="No classes assigned for today." columns={[{ label: 'Time', render: row => `${row.starts_at || '—'} – ${row.ends_at || '—'}` }, { label: 'Class', key: 'class' }, { label: 'Subject', key: 'subject' }, { label: 'Room', key: 'room' }]} /></Panel>}
      {data.timetable && <Panel title="Assigned classes">{data.assigned_classes.length ? data.assigned_classes.map(name => <Badge key={name} value={name} />) : <p className="ui-muted">No class assignments are linked to your staff profile.</p>}</Panel>}
      {data.pending_marks && <Panel title="Pending marks entry"><Table rows={data.pending_marks} empty="No pending marks linked to your account." columns={[{ label: 'Class', key: 'class' }, { label: 'Subject', key: 'subject' }, { label: 'Exam', key: 'exam' }]} /></Panel>}
      {data.homework && <Panel title="Homework posted"><Table rows={data.homework} empty="No homework is posted for your assigned classes." columns={[{ label: 'Title', key: 'title' }, { label: 'Class', key: 'class' }, { label: 'Due', render: row => date(row.due_on) }]} /></Panel>}
      {data.payslips && <Panel title="Payslips"><p className="ui-muted">Payroll and payslip access will be available in phase 2.</p></Panel>}
    </div>
  </>
}

function StudentDashboard({ data }) {
  if (!data.student) return <><PageTitle title="Student dashboard" /><Notice>{data.message}</Notice></>
  return <StudentHome data={data} />
}

function GuardianDashboard({ data }) {
  const current = data.selected_child
  return <>
    <PageTitle title="Family dashboard" intro="School updates for your linked children." />
    {data.children.length > 1 && <label className="app-child-switch">Child<select value={current?.student.admission_no || ''} onChange={event => navigate(`/app?child=${encodeURIComponent(event.target.value)}`)}>{data.children.map(child => <option key={child.admission_no} value={child.admission_no}>{child.name} · {child.class || child.admission_no}</option>)}</select></label>}
    {current ? <StudentHome data={current} /> : <Notice>Your school has not linked a student record to this guardian account yet.</Notice>}
  </>
}

function StudentHome({ data }) {
  const student = data.student
  const outstanding = data.fees.reduce((sum, fee) => sum + Math.max(0, Number(fee.amount || 0) - Number(fee.paid_amount || (fee.status === 'paid' ? fee.amount : 0))), 0)
  return <>
    <PageTitle title={`Welcome, ${student.name}`} intro={`${student.class || 'Student'} · ${student.admission_no}`} />
    <div className="app-stats app-school-stats"><Stat label="Present · last 30 days" value={data.attendance.present} /><Stat label="Absent · last 30 days" value={data.attendance.absent} /><Stat label="Late · last 30 days" value={data.attendance.late} /><Stat label="Outstanding fees" value={schoolMoney(outstanding)} /></div>
    {outstanding > 0 && <div className="app-dashboard-actions"><button className="ui-button ui-button-secondary" disabled title="Online school-fee checkout is not configured yet.">Pay online · Coming soon</button></div>}
    <div className="app-grid app-dashboard-grid">
      <Panel title="Fee statement"><Table rows={data.fees} empty="No fee entries yet." columns={[{ label: 'Period', key: 'period' }, { label: 'Fee head', key: 'fee_head' }, { label: 'Amount', render: fee => schoolMoney(fee.amount) }, { label: 'Balance', render: fee => schoolMoney(Math.max(0, Number(fee.amount || 0) - Number(fee.paid_amount || (fee.status === 'paid' ? fee.amount : 0)))) }, { label: 'Status', render: fee => <Badge value={fee.status} /> }, { label: 'Due', render: fee => date(fee.due_on) }]} /></Panel>
      <Panel title="Latest results"><Table rows={data.results} empty="No results have been published." columns={[{ label: 'Exam', key: 'exam' }, { label: 'Subject', key: 'subject' }, { label: 'Marks', render: row => `${row.marks ?? '—'} / ${row.max_marks ?? '—'}` }, { label: 'Grade', key: 'grade' }]} /></Panel>
      <Panel title="Homework"><Table rows={data.homework} empty="No homework posted." columns={[{ label: 'Assignment', key: 'title' }, { label: 'Subject', key: 'subject' }, { label: 'Due', render: row => date(row.due_on) }]} /></Panel>
      <Panel title="Notices">{data.notices.length ? data.notices.map(notice => <article className="app-dashboard-notice" key={notice.id}><b>{notice.subject}</b><small>{dateTime(notice.created_at)}</small><p>{notice.message}</p></article>) : <p className="ui-muted">No notices.</p>}</Panel>
      <Panel title="Upcoming exams"><Table rows={data.exams} empty="No upcoming exams." columns={[{ label: 'Exam', key: 'title' }, { label: 'Class', key: 'class' }, { label: 'Starts', render: row => date(row.starts_on) }, { label: 'Ends', render: row => date(row.ends_on) }]} /><p className="ui-muted">Online exams and quizzes are planned for phase 2.</p></Panel>
    </div>
  </>
}

function SubscriptionSummary({ s }) {
  return <div className="app-sub">
    <div><b>{s.product_name}</b> <Badge value={s.status} /></div>
    <p>{s.status === 'cancel_scheduled' ? `Cancelled — access until ${date(s.cancel_at)}.`
      : s.status === 'past_due' ? `Renewal unpaid — access continues until ${date(s.grace_until)}.`
        : ['expired', 'terminated'].includes(s.status) ? `Ended ${date(s.ended_at)}.`
          : s.auto_renew ? `Renews ${date(s.current_period_end)} for ${money(s.renewal_amount, s.currency)} every ${s.renewal_period_months} month(s).`
            : `Paid through ${date(s.current_period_end)}. Does not renew automatically.`}</p>
  </div>
}

function Overview({ can }) {
  const state = useLoad(() => get('/api/portal/overview'))
  const records = useLoad(() => get('/api/portal/records').catch(() => []))
  return <Loadable state={state}>{d => <>
    <PageTitle title={`Welcome to ${d.organization.legal_name}`} intro={`Your school workspace · ${d.role}`} />
    {can('records.read') && <Loadable state={records}>{products => {
      const school = products.find(product => product.code === 'digital_school' && product.access)
      if (!school) return null
      const count = type => school.types.find(record => record.type === type)?.count ?? 0
      return <>
        <div className="app-stats app-school-stats">
          <Stat label="Students" value={count('student').toLocaleString()} />
          <Stat label="Guardians" value={count('guardian').toLocaleString()} />
          <Stat label="Staff" value={count('staff').toLocaleString()} />
          <Stat label="Attendance entries" value={count('attendance').toLocaleString()} />
        </div>
        <SchoolFinancePanel />
        <Panel title="Go to a school record" className="app-quick-panel">
          <div className="app-quicklinks">
          {[['Students', 'student'], ['Attendance', 'attendance'], ['Results & grades', 'result'], ['Fees', 'fee'], ['Staff', 'staff'], ['Communications', 'communication']].map(([title, type]) => <Link key={type} to={`/app/records?type=${type}`} className="app-quicklink"><span>{title}</span><small>{count(type)} records</small><b aria-hidden="true">→</b></Link>)}
          </div>
        </Panel>
      </>
    }}</Loadable>}
    <div className="app-grid">
      <Panel title="Subscriptions" actions={can('billing.manage') && <Link className="ui-button ui-button-secondary" to="/app/plans">Add a product</Link>}>
        {d.subscriptions.length ? d.subscriptions.map(s => <SubscriptionSummary key={s.id} s={s} />) : <p className="ui-muted">No subscriptions yet. {can('billing.manage') && <Link to="/app/plans">Choose a plan</Link>}</p>}
      </Panel>
      <Panel title="Needs attention">
        {d.pending_orders.map(o => <p key={o.id}><Link to={`/app/orders/${o.id}`}>{o.product_name} order</Link> — <Badge value={o.status} /> {money(o.total, o.currency)}</p>)}
        {d.open_invoices.map(i => <p key={i.id}><Link to={`/app/invoices/${i.id}`}>Invoice {i.number}</Link> — {money(i.total, i.currency)} due {date(i.due_at)}</p>)}
        {d.open_tickets > 0 && <p><Link to="/app/support">{d.open_tickets} open support request(s)</Link></p>}
        {!d.pending_orders.length && !d.open_invoices.length && !d.open_tickets && <p className="ui-muted">You’re all caught up.</p>}
      </Panel>
    </div>
  </>}</Loadable>
}

function SchoolFinancePanel() {
  const state = useLoad(() => get('/api/portal/records/digital_school/account').catch(() => []))
  return <Panel title="Income vs expenses" className="app-finance-panel">
    <p className="app-finance-caption">Based on account entries saved in your school workspace.</p>
    <Loadable state={state}>{entries => {
      const now = new Date()
      const months = Array.from({ length: 6 }, (_, index) => new Date(now.getFullYear(), now.getMonth() - 5 + index, 1))
      const totals = months.map(month => {
        const rows = entries.filter(entry => {
          if (!entry.date) return false
          const day = new Date(`${entry.date.slice(0, 10)}T00:00:00`)
          return day.getFullYear() === month.getFullYear() && day.getMonth() === month.getMonth()
        })
        return {
          label: month.toLocaleDateString('en', { month: 'short' }),
          income: rows.filter(row => row.entry_type === 'income').reduce((sum, row) => sum + Number(row.amount || 0), 0),
          expense: rows.filter(row => row.entry_type === 'expense').reduce((sum, row) => sum + Number(row.amount || 0), 0),
        }
      })
      const max = Math.max(1, ...totals.flatMap(row => [row.income, row.expense]))
      const incomeTotal = totals.reduce((sum, row) => sum + row.income, 0)
      const expenseTotal = totals.reduce((sum, row) => sum + row.expense, 0)
      return <>
        <div className="app-finance-totals"><span><small>Income · 6 months</small><b>{incomeTotal.toLocaleString()}</b></span><span><small>Expenses · 6 months</small><b>{expenseTotal.toLocaleString()}</b></span></div>
        <div className="app-finance-chart" role="img" aria-label="Monthly school income and expense entries for the past six months">
          {totals.map(row => <div className="app-finance-month" key={row.label}>
            <div className="app-finance-bars"><i title={`Income ${row.income}`} style={{ height: `${Math.max(3, row.income / max * 100)}%` }} /><i title={`Expenses ${row.expense}`} style={{ height: `${Math.max(3, row.expense / max * 100)}%` }} /></div>
            <small>{row.label}</small>
          </div>)}
        </div>
        <div className="app-finance-legend"><span><i /> Income</span><span><i /> Expenses</span></div>
        {!entries.length && <p className="ui-muted app-finance-empty">Add account entries to see your school’s monthly totals.</p>}
      </>
    }}</Loadable>
  </Panel>
}

// ---------- Plans, orders and checkout ----------
function Plans() {
  const catalog = useLoad(() => get('/api/public/catalog'))
  const preselect = new URLSearchParams(window.location.search).get('price')
  const [autoRenew, setAutoRenew] = useState({})
  return <><PageTitle title="Choose a plan" intro="You’ll review the full order, pricing and renewal terms before anything is charged." />
    <Loadable state={catalog}>{d => d.products.map(p => <Panel key={p.id} title={p.name}><div className="app-plan-grid">{p.plans.map(plan => <article key={plan.id} className={`app-plan ${preselect === plan.id ? 'is-selected' : ''}`}>
      <h3>{plan.name}</h3><p className="app-price">{money(plan.amount, plan.currency)} <small>/ {plan.interval_months === 1 ? 'month' : `${plan.interval_months} months`} + {plan.tax_rate_bp / 100}% tax</small></p>
      {plan.setup_fee > 0 && <p>One-time setup {money(plan.setup_fee, plan.currency)}</p>}
      <p className="ui-muted">{plan.user_limit} users · {plan.record_limit.toLocaleString()} records · {plan.support_commitment}</p>
      <label className="ui-check"><input type="checkbox" checked={!!autoRenew[plan.id]} onChange={e => setAutoRenew({ ...autoRenew, [plan.id]: e.target.checked })} /><span>Renew automatically<small>{money(plan.renewal_amount, plan.currency)} every {plan.interval_months} month(s) until cancelled</small></span></label>
      <Button onClick={async () => navigate(`/app/orders/${(await post('/api/portal/orders', { plan_price_id: plan.id, auto_renew: !!autoRenew[plan.id] })).id}`)}>Review order</Button>
    </article>)}</div></Panel>)}</Loadable></>
}

function OrderPage({ id, can }) {
  const state = useLoad(() => get(`/api/portal/orders/${id}`), [id])
  const [accepted, setAccepted] = useState({})
  const [confirmRenewal, setConfirmRenewal] = useState(false)
  const [method, setMethod] = useState('safepay')
  const [bank, setBank] = useState(null)
  return <Loadable state={state}>{o => {
    const d = o.disclosure
    const accept = async () => {
      const res = await post(`/api/portal/orders/${o.id}/accept`, { accepted_policy_ids: Object.keys(accepted).filter(k => accepted[k]), confirm_renewal: confirmRenewal, payment_method: method })
      if (res.checkout?.redirectUrl) window.location.href = res.checkout.redirectUrl
      else if (res.checkout?.method === 'bank_transfer') setBank(res.checkout)
      else navigate('/app')
    }
    return <>
      <PageTitle title={`${o.product_name} order`} intro={`Created ${date(o.created_at)}`}><Badge value={o.status} /></PageTitle>
      <div className="app-grid">
        <Panel title="Order summary">
          <Table rows={d.lines} columns={[{ label: 'Item', render: l => <>{l.description}<br /><small className="ui-muted">{label(l.kind)}</small></> }, { label: 'Amount', render: l => money(l.amount, d.currency) }]} />
          <dl className="app-terms"><dt>Subtotal</dt><dd>{money(d.subtotal, d.currency)}</dd><dt>Tax</dt><dd>{money(d.tax, d.currency)}</dd><dt><b>Due now</b></dt><dd><b>{money(d.total, d.currency)}</b></dd>
            <dt>Term</dt><dd>{d.term_months} month(s)</dd>{d.seats && <><dt>Users</dt><dd>{d.seats}</dd></>}{d.limits?.records && <><dt>Records</dt><dd>{d.limits.records.toLocaleString()}</dd></>}
            {d.support_commitment && <><dt>Support</dt><dd>{d.support_commitment}</dd></>}{d.contract_ref && <><dt>Contract</dt><dd>{d.contract_ref}</dd></>}{d.sla_schedule_ref && <><dt>Service levels</dt><dd>{d.sla_schedule_ref}</dd></>}
            <dt>Governing law</dt><dd>{d.governing_law}</dd></dl>
          {o.liability_terms && <p className="app-fineprint">Liability: {o.liability_terms}</p>}
          {o.supersedes_public_terms && <p className="app-fineprint">Your signed agreement takes precedence over the public terms where it says so.</p>}
          <Notice tone={d.renewal ? 'warn' : 'info'}><b>Renewal:</b> {d.renewal_text}</Notice>
        </Panel>
        <Panel title={o.status === 'pending_acceptance' ? 'Review and accept' : 'Acceptance record'}>
          {o.status === 'pending_acceptance' ? (can('billing.manage') ? <>
            {o.required_policies.map(p => <label key={p.id} className="ui-check"><input type="checkbox" checked={!!accepted[p.id]} onChange={e => setAccepted({ ...accepted, [p.id]: e.target.checked })} /><span>I accept the <a href={`/policies/${p.type}`} target="_blank">{p.title}</a> (v{p.version}, effective {date(p.effective_date)})</span></label>)}
            {d.renewal && <label className="ui-check"><input type="checkbox" checked={confirmRenewal} onChange={e => setConfirmRenewal(e.target.checked)} /><span>I agree this subscription renews automatically every {d.renewal.period_months} month(s) at {money(d.renewal.amount, d.renewal.currency)} until I cancel.</span></label>}
            {d.total > 0 && <Field field={{ key: 'method', label: 'Payment method', type: 'select', options: [['safepay', 'Card or wallet (Safepay secure checkout)'], ['bank_transfer', 'Bank transfer']] }} value={method} onChange={setMethod} />}
            <p className="app-fineprint">By accepting you confirm you are authorized to bind your organization. Card details are entered only on the payment provider’s page.</p>
            <Button onClick={accept}>{d.total > 0 ? 'Accept and pay' : 'Accept order'}</Button>
          </> : <p className="ui-muted">An owner or billing manager must accept this order.</p>)
            : <Table rows={o.acceptances} columns={[{ label: 'Policy', render: a => <a href={`/policies/${a.type}?version=${a.version}`} target="_blank">{a.title} v{a.version}</a> }, { label: 'Accepted by', key: 'accepted_by' }, { label: 'When', render: a => dateTime(a.accepted_at) }]} />}
          {bank && <Notice tone="good"><b>Bank transfer details</b><br />Pay {money(bank.amount, bank.currency)} to {bank.bank.accountTitle}, {bank.bank.bankName}, IBAN {bank.bank.iban}. Use reference <b>{bank.reference}</b>, then enter your bank’s transaction reference in <Link to="/app/billing">Billing</Link>. Access starts once we confirm receipt.</Notice>}
        </Panel>
      </div></>
  }}</Loadable>
}

// ---------- Billing, cancellation and refunds ----------
function Billing({ can }) {
  const overview = useLoad(() => get('/api/portal/overview'))
  const billing = useLoad(() => get('/api/portal/billing'))
  const refunds = useLoad(() => get('/api/portal/refunds'))
  const orders = useLoad(() => get('/api/portal/orders'))
  const paid = new URLSearchParams(window.location.search).get('paid')
  const reload = () => { overview.reload(); billing.reload(); refunds.reload() }
  return <><PageTitle title="Billing" intro="Subscriptions, orders, invoices, payments, cancellations and refunds." />
    {paid && <Notice tone="good">Thanks — your payment was received. If this was your first payment, your subscription is now active.</Notice>}
    <Panel title="Subscriptions"><Loadable state={overview}>{d => d.subscriptions.length ? d.subscriptions.map(s => <div key={s.id} className="app-row"><SubscriptionSummary s={s} />
      {can('subscription.cancel') && ['active', 'past_due'].includes(s.status) && <CancelControl sub={s} onDone={reload} />}</div>) : <p className="ui-muted">No subscriptions.</p>}</Loadable></Panel>
    <Panel title="Orders"><Loadable state={orders}>{rows => <Table rows={rows} onRow={o => navigate(`/app/orders/${o.id}`)} columns={[{ label: 'Product', key: 'product_name' }, { label: 'Created', render: o => date(o.created_at) }, { label: 'Total', render: o => money(o.total, o.currency) }, { label: 'Auto-renew', render: o => o.auto_renew ? 'Yes' : 'No' }, { label: 'Status', render: o => <Badge value={o.status} /> }]} />}</Loadable></Panel>
    <Loadable state={billing}>{d => <>
      <Panel title="Invoices"><Table rows={d.invoices} onRow={i => navigate(`/app/invoices/${i.id}`)} columns={[{ label: 'Number', key: 'number' }, { label: 'Type', render: i => label(i.kind) }, { label: 'Issued', render: i => date(i.issued_at) }, { label: 'Total', render: i => money(i.total, i.currency) }, { label: 'Refunded', render: i => i.refunded ? money(i.refunded, i.currency) : '—' }, { label: 'Status', render: i => <Badge value={i.status} /> }]} /></Panel>
      <Panel title="Payments"><Table rows={d.payments} columns={[{ label: 'Reference', key: 'reference' }, { label: 'Invoice', key: 'invoice_number' }, { label: 'Method', render: p => label(p.method) }, { label: 'Amount', render: p => money(p.amount, p.currency) }, { label: 'Gateway / bank ref', render: p => p.gateway_ref || p.bank_reference || '—' }, { label: 'Paid', render: p => date(p.paid_at) }, { label: 'Status', render: p => <Badge value={p.status} /> }]} />
        {can('billing.manage') && d.payments.filter(p => p.method === 'bank_transfer' && p.status === 'pending').map(p => <div key={p.id} className="app-inline-form"><b>Bank transfer {p.reference}</b>
          <Form submitLabel="Submit transfer reference" fields={[{ key: 'bank_reference', label: 'Your bank transaction reference', required: true }, { key: 'payer_name', label: 'Account holder name' }]} success="Thanks — our finance team will confirm receipt." onSubmit={async v => { await post(`/api/portal/payments/${p.id}/bank-reference`, v); billing.reload() }} /></div>)}
      </Panel>
      {d.cancellations.length > 0 && <Panel title="Cancellations"><Table rows={d.cancellations} columns={[{ label: 'Submitted', render: c => dateTime(c.submitted_at) }, { label: 'Channel', render: c => label(c.channel) }, { label: 'Effective', render: c => date(c.effective_date) }, { label: 'Renewal stopped', render: c => c.status === 'confirmed' ? (c.renewal_stopped ? 'Yes' : 'After renewal — under review') : '—' }, { label: 'Status', render: c => <Badge value={c.status} /> }]} /></Panel>}
      <Panel title="Refund requests"><Loadable state={refunds}>{r => <>
        <Table rows={r.cases} onRow={c => navigate(`/app/refunds/${c.id}`)} empty="No refund requests." columns={[{ label: 'Case', key: 'number' }, { label: 'Reason', render: c => r.reasons[c.reason_code] }, { label: 'Requested', render: c => date(c.requested_at) }, { label: 'Response due', render: c => date(c.response_due) }, { label: 'Status', render: c => <Badge value={c.status} /> }]} />
        {can('refunds.request') && <RefundForm payments={d.payments.filter(p => ['paid', 'partially_refunded'].includes(p.status))} reasons={r.reasons} onDone={refunds.reload} />}
      </>}</Loadable></Panel>
    </>}</Loadable>
  </>
}

function CancelControl({ sub, onDone }) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState(null)
  if (!open) return <button className="ui-button ui-button-secondary" onClick={() => setOpen(true)}>Cancel subscription</button>
  return <div className="app-inline-form">
    <p>Cancelling now stops the next renewal charge. You keep access until <b>{date(sub.status === 'past_due' ? new Date().toISOString() : sub.current_period_end)}</b>. Export your data before then from Data &amp; privacy.</p>
    <Field field={{ key: 'reason', label: 'Reason (optional)', type: 'textarea', rows: 2 }} value={reason} onChange={setReason} />
    <ErrorNote error={error} />
    <div className="ui-actions"><Button variant="danger" onClick={async () => { try { await post(`/api/portal/subscriptions/${sub.id}/cancel`, { reason }); onDone() } catch (e) { setError(e) } }}>Confirm cancellation</Button><button className="ui-button ui-button-secondary" onClick={() => setOpen(false)}>Keep subscription</button></div>
  </div>
}

function RefundForm({ payments, reasons, onDone }) {
  if (!payments.length) return null
  return <details className="app-details"><summary>Request a refund</summary>
    <p className="app-fineprint">For your first subscription payment, please ask within 7 calendar days. This voluntary window does not limit your rights under applicable law. Never include card numbers or CVV.</p>
    <Form submitLabel="Submit request" resetOnSuccess success={c => `Request ${c.number} submitted. We aim to respond by ${date(c.response_due)}.`}
      fields={[{ key: 'payment_id', label: 'Payment', type: 'select', required: true, options: payments.map(p => [p.id, `${p.reference} · ${money(p.amount, p.currency)} · ${date(p.paid_at)}`]) },
        { key: 'reason_code', label: 'Reason', type: 'select', required: true, options: Object.entries(reasons) },
        { key: 'description', label: 'What happened?', type: 'textarea', required: true }]}
      onSubmit={async v => { const c = await post('/api/portal/refunds', v); onDone(); return c }} />
  </details>
}

function RefundPage({ id, can }) {
  const state = useLoad(() => get(`/api/portal/refunds/${id}`), [id])
  return <Loadable state={state}>{c => <>
    <PageTitle title={`Refund request ${c.number}`} intro={`Transaction ${c.transaction_ref} · requested ${date(c.requested_at)}`}><Badge value={c.status} /></PageTitle>
    <div className="app-grid">
      <Panel title="Status">
        <dl className="app-terms"><dt>Response target</dt><dd>{c.response_due ? date(c.response_due) : 'Waiting for your reply'}</dd>
          {c.decision && <><dt>Decision</dt><dd>{label(c.decision)}{c.amount_approved ? ` — ${money(c.amount_approved)}` : ''}</dd><dt>Reason</dt><dd>{c.decision_rationale}</dd></>}
          {c.initiation_due && !c.initiated_at && <><dt>Refund initiated by</dt><dd>{date(c.initiation_due)}</dd></>}
          {c.initiated_at && <><dt>Initiated</dt><dd>{date(c.initiated_at)} · ref {c.provider_ref}</dd></>}
          {c.settled_at && <><dt>Completed</dt><dd>{date(c.settled_at)}</dd></>}</dl>
      </Panel>
      <Panel title="Messages">
        {c.messages.map((m, i) => <div key={i} className={`app-msg app-msg-${m.author_type}`}><small>{label(m.author_type)} · {dateTime(m.created_at)}</small><p>{m.body}</p></div>)}
        {can('refunds.request') && ['info_requested', 'submitted', 'under_review'].includes(c.status) && <Form submitLabel="Send" resetOnSuccess fields={[{ key: 'message', label: 'Reply', type: 'textarea', required: true, help: 'Do not include card numbers or CVV.' }]} onSubmit={async v => { await post(`/api/portal/refunds/${c.id}/reply`, v); state.reload() }} />}
      </Panel>
    </div></>}</Loadable>
}

function InvoicePage({ id }) {
  const state = useLoad(() => get(`/api/portal/invoices/${id}`), [id])
  return <Loadable state={state}>{({ invoice: i, organization, lines, payments }) => <>
    <PageTitle title={`Invoice ${i.number}`}><div className="ui-actions"><Badge value={i.status} /><button className="ui-button ui-button-secondary" onClick={() => window.print()}>Print</button></div></PageTitle>
    <Panel className="app-invoice">
      <p><b>Billed to:</b> {organization.legal_name}<br />Issued {date(i.issued_at)} · Due {date(i.due_at)}{i.period_start && <><br />Service period {date(i.period_start)} – {date(i.period_end)}</>}</p>
      <Table rows={lines} columns={[{ label: 'Description', key: 'description' }, { label: 'Amount', render: l => money(l.amount, i.currency) }]} />
      <dl className="app-terms"><dt>Subtotal</dt><dd>{money(i.subtotal, i.currency)}</dd><dt>Tax</dt><dd>{money(i.tax, i.currency)}</dd><dt><b>Total</b></dt><dd><b>{money(i.total, i.currency)}</b></dd>{i.refunded > 0 && <><dt>Refunded</dt><dd>{money(i.refunded, i.currency)}</dd></>}</dl>
      <h3>Payments</h3>
      <Table rows={payments} columns={[{ label: 'Reference', key: 'reference' }, { label: 'Method', render: p => label(p.method) }, { label: 'Provider ref', render: p => p.gateway_ref || p.bank_reference || '—' }, { label: 'Paid', render: p => date(p.paid_at) }, { label: 'Status', render: p => <Badge value={p.status} /> }]} />
      {i.status === 'open' && <div className="ui-actions"><Button onClick={async () => { const r = await post(`/api/portal/invoices/${i.id}/pay`, { method: 'safepay' }); if (r.checkout.redirectUrl) window.location.href = r.checkout.redirectUrl }}>Pay by card or wallet</Button>
        <Button variant="secondary" onClick={async () => { await post(`/api/portal/invoices/${i.id}/pay`, { method: 'bank_transfer' }); navigate('/app/billing') }}>Pay by bank transfer</Button></div>}
    </Panel></>}</Loadable>
}

// ---------- Records (FR-19, FR-20) ----------
function Records({ can }) {
  const defs = useLoad(() => get('/api/portal/records'))
  const query = new URLSearchParams(window.location.search)
  const [sel, setSel] = useState(() => ({ type: query.get('type') || undefined }))
  const [feePeriod, setFeePeriod] = useState(() => new Date().toISOString().slice(0, 7))
  const [feeResult, setFeeResult] = useState(null)
  const [feeError, setFeeError] = useState(null)
  const [feeBusy, setFeeBusy] = useState(false)
  return <Loadable state={defs}>{products => {
    const available = products.filter(p => p.access)
    if (!available.length) return <><PageTitle title="Records" /><Notice>No active subscription. {can('billing.manage') ? <Link to="/app/plans">Choose a plan</Link> : 'Ask an owner to subscribe.'} Existing data can still be exported from Data &amp; privacy.</Notice></>
    const product = available.find(p => p.code === sel.product) || available.find(p => p.types.some(t => t.type === sel.type)) || available[0]
    const rawType = sel.type === 'file' ? 'file' : product.types.find(t => t.type === sel.type)?.type || product.types[0].type
    const isFees = product.code === 'digital_school' && ['fee', 'fee_structure', 'fee_discount', 'fee_carry_forward'].includes(rawType)
    const type = rawType
    const visibleTypes = isFees ? product.types.filter(t => ['fee', 'fee_structure', 'fee_discount', 'fee_carry_forward'].includes(t.type)) : product.types
    const active = query.get('status') === 'disabled' ? 'disabled_students' : type
    const setType = next => { setSel({ product: product.code, type: next }); if (window.history?.pushState) window.history.pushState({}, '', `/app/records?type=${next}`) }
    const generateFees = async () => {
      setFeeBusy(true); setFeeError(null); setFeeResult(null)
      try { setFeeResult(await post('/api/portal/fees/generate-challans', { period: feePeriod })); defs.reload() }
      catch (error) { setFeeError(error) } finally { setFeeBusy(false) }
    }
    return <><PageTitle title={isFees ? 'Fees & challans' : 'School records'} intro="Manage school records with role-based access." />
      {available.length > 1 && <div className="app-tabs">{available.map(p => <button key={p.code} className={p.code === product.code ? 'is-active' : ''} onClick={() => setSel({ product: p.code })}>{p.name}</button>)}</div>}
      <div className="app-tabs app-tabs-sub">{visibleTypes.map(t => <button key={t.type} className={active === t.type ? 'is-active' : ''} onClick={() => setType(t.type)}>{t.label} <small>{t.count}</small></button>)}
        {!isFees && <>{canReadSchoolType('student', can) && <button className={active === 'disabled_students' ? 'is-active' : ''} onClick={() => navigate('/app/records?type=student&status=disabled')}>Disabled Students</button>}{can('records.read') && <button className={type === 'file' ? 'is-active' : ''} onClick={() => setType('file')}>Files <small>{product.files}</small></button>}</>}</div>
      {isFees && <Panel title="Monthly challans" actions={<div className="ui-actions"><input type="month" value={feePeriod} onChange={e => setFeePeriod(e.target.value)} aria-label="Challan month" /><Button disabled={feeBusy} onClick={generateFees}>{feeBusy ? 'Generating…' : 'Generate monthly challans'}</Button></div>}>
        <p className="app-fineprint">Monthly class fee structures are applied to enrolled students with discounts and eligible previous month balances.</p><ErrorNote error={feeError} />{feeResult && <Notice tone="good">{feeResult.message || `${feeResult.created} challan lines generated; ${feeResult.skipped} already existed.`}</Notice>}
      </Panel>}
      {type === 'file' ? <Files product={product.code} can={can} onChange={defs.reload} /> : <RecordTable key={product.code + type} product={product.code} def={product.types.find(t => t.type === type)} can={can} onChange={defs.reload} status={query.get('status')} openAdd={query.get('action') === 'add'} />}
    </>
  }}</Loadable>
}

function RecordTable({ product, def, can, onChange, status, openAdd }) {
  const [q, setQ] = useState('')
  const [editing, setEditing] = useState(openAdd ? {} : null)
  const rows = useLoad(() => get(`/api/portal/records/${product}/${def.type}?q=${encodeURIComponent(q)}${status ? `&status=${encodeURIComponent(status)}` : ''}`), [product, def.type, q, status])
  const fields = def.fields.map(f => ({ key: f.key, label: f.label, required: f.required, type: f.type === 'longtext' ? 'textarea' : f.type === 'phone' ? 'tel' : f.type, options: f.options }))
  const canWrite = canWriteSchoolType(def.type, can)
  const refresh = () => { rows.reload(); onChange() }
  return <Panel title={def.label} actions={<><input className="app-search" placeholder="Search…" value={q} onChange={e => setQ(e.target.value)} aria-label="Search records" />{canWrite && <button className="ui-button ui-button-primary" onClick={() => setEditing({})}>Add</button>}</>}>
    {editing && <div className="app-inline-form"><Form key={editing.id || 'new'} initial={editing} fields={fields} submitLabel={editing.id ? 'Save changes' : 'Add record'}
      onSubmit={async v => { if (editing.id) await put(`/api/portal/records/${product}/${def.type}/${editing.id}`, v); else await post(`/api/portal/records/${product}/${def.type}`, v); setEditing(null); refresh() }}>
      {() => <button type="button" className="app-link" onClick={() => setEditing(null)}>Cancel</button>}</Form></div>}
    <Loadable state={rows}>{list => <Table rows={list} empty="No records yet." columns={[...def.fields.slice(0, 5).map(f => ({ key: f.key, label: f.label, render: r => f.type === 'date' ? date(r[f.key]) : String(r[f.key] ?? '—') })),
      { label: '', render: r => <span className="ui-actions">{canWrite && <button className="app-link" onClick={() => setEditing(r)}>Edit</button>}{can('reports.read') && product === 'digital_school' && ['student', 'fee', 'result'].includes(def.type) && <button className="app-link" onClick={async () => { const doc = window.open('', '_blank', 'width=900,height=700'); if (!doc) return; try { const [branding] = await get(`/api/portal/records/${product}/school_branding`); writeSchoolDocument(doc, def.type === 'student' ? 'Admission letter' : def.type === 'fee' ? 'Fee slip' : 'Result card', r, branding || {}) } catch { doc.close(); alert('School branding could not be loaded. Check your report permissions.') } }}>Print</button>}{can('records.delete') && <Button variant="link" confirm="Delete this record? This cannot be undone." onClick={async () => { await del(`/api/portal/records/${product}/${def.type}/${r.id}`); refresh() }}>Delete</Button>}</span> }]} />}</Loadable>
  </Panel>
}

function writeSchoolDocument(doc, title, record, branding = {}) {
  const safe = value => String(value ?? '—').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]))
  const logo = branding.logo_url ? `<img src="${safe(branding.logo_url)}" alt="School logo" style="max-width:110px;max-height:80px">` : ''
  const fields = Object.entries(record).filter(([key, value]) => !['id', 'created_at', 'updated_at'].includes(key) && value !== '' && value != null)
    .map(([key, value]) => `<tr><th>${safe(label(key))}</th><td>${safe(value)}</td></tr>`).join('')
  doc.document.write(`<!doctype html><html><head><title>${safe(title)}</title><style>body{font:15px Arial,sans-serif;color:#17212b;margin:40px}header{display:flex;gap:24px;align-items:center;border-bottom:2px solid #5268d9;padding-bottom:20px}h1{margin:0 0 8px;font-size:26px}h2{margin:30px 0 12px}p{margin:5px 0;color:#596574}table{width:100%;border-collapse:collapse;margin-top:20px}th,td{text-align:left;padding:10px;border-bottom:1px solid #ddd}th{width:35%;color:#596574;text-transform:capitalize}.print{margin-top:26px;padding:10px 18px}@media print{.print{display:none}body{margin:15mm}}</style></head><body><header>${logo}<div><h1>${safe(branding.school_name || 'School')}</h1><p>${safe(branding.tagline || '')}</p><p>${safe(branding.address || '')}${branding.phone ? ` · ${safe(branding.phone)}` : ''}</p></div></header><h2>${safe(title)}</h2><table>${fields}</table><button class="print" onclick="window.print()">Print</button></body></html>`)
  doc.document.close()
}

function StudentImportPage() {
  const [file, setFile] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const submit = async event => {
    event.preventDefault(); setError(null); setResult(null)
    if (!file) { setError(new Error('Choose a CSV file first.')); return }
    if (file.size > 2 * 1024 * 1024) { setError(new Error('CSV files must be 2 MB or smaller.')); return }
    setBusy(true)
    try { setResult(await post('/api/portal/students/import', { csv: await file.text() })) }
    catch (err) { setError(err) } finally { setBusy(false) }
  }
  return <><PageTitle title="Import students" intro="Upload a CSV file. Required columns: name and admission_no. Other student fields are optional." />
    <Panel title="Student CSV import"><form className="ui-form" onSubmit={submit}><label className="ui-field"><span>CSV file</span><input type="file" accept=".csv,text/csv" onChange={e => setFile(e.target.files?.[0] || null)} /></label>
      <p className="app-fineprint">Duplicate admission numbers are skipped and included in the row error report. Maximum file size: 2 MB.</p><ErrorNote error={error} /><button className="ui-button ui-button-primary" disabled={busy}>{busy ? 'Importing…' : 'Import students'}</button></form>
      {result && <div className="app-import-results"><Notice tone="good">Imported {result.created} student{result.created === 1 ? '' : 's'}; {result.errors.length} row error{result.errors.length === 1 ? '' : 's'}.</Notice>
        {result.errors.length > 0 && <Table rows={result.errors} columns={[{ label: 'CSV row', key: 'row' }, { label: 'Issue', key: 'message' }]} />}</div>}
    </Panel><p><Link to="/app/records?type=student">← Back to students</Link></p></>
}

function StudentPromotionPage() {
  const [result, setResult] = useState(null)
  return <><PageTitle title="Student promotion" intro="Move enrolled students as a class into the next class and academic session." />
    <Panel title="Promote a class"><Form submitLabel="Promote enrolled students" initial={{ from_academic_year: '', confirm: false }}
      fields={[{ key: 'from_class', label: 'Current class', required: true }, { key: 'to_class', label: 'Next class', required: true },
        { key: 'from_academic_year', label: 'Current academic year' }, { key: 'academic_year', label: 'Next academic year', required: true },
        { key: 'confirm', label: 'I have reviewed this class-wide promotion', type: 'checkbox', required: true }]}
      onSubmit={async values => { const response = await post('/api/portal/students/promote', values); setResult(response); return response }}
      success={response => `${response.promoted} students promoted from ${response.from_class} to ${response.to_class}.`} />
      {result && <p className="app-fineprint">Target session: {result.academic_year}. You can review updated student records in Students.</p>}
    </Panel><p><Link to="/app/records?type=student">← Back to students</Link></p></>
}

function Files({ product, can, onChange }) {
  const files = useLoad(() => get(`/api/portal/files/${product}`), [product])
  const [error, setError] = useState(null)
  const upload = async e => {
    const file = e.target.files[0]
    if (!file) return
    setError(null)
    try {
      if (file.size > 5 * 1024 * 1024) throw new Error('Files must be 5 MB or smaller.')
      const base64 = await new Promise((resolve, reject) => { const r = new FileReader(); r.onload = () => resolve(String(r.result).split(',')[1]); r.onerror = reject; r.readAsDataURL(file) })
      await post(`/api/portal/files/${product}`, { name: file.name, mime: file.type, base64 })
      files.reload(); onChange()
    } catch (err) { setError(err) } finally { e.target.value = '' }
  }
  return <Panel title="Files" actions={can('records.write') && <label className="ui-button ui-button-primary">Upload<input type="file" hidden onChange={upload} /></label>}>
    <ErrorNote error={error} />
    <Loadable state={files}>{list => <Table rows={list} empty="No files uploaded." columns={[{ label: 'Name', key: 'name' }, { label: 'Size', render: f => `${Math.ceil(f.size / 1024)} KB` }, { label: 'Uploaded', render: f => date(f.created_at) },
      { label: '', render: f => <span className="ui-actions"><Button variant="link" onClick={() => download(`/api/portal/files/${product}/${f.id}`)}>Download</Button>{can('records.delete') && <Button variant="link" confirm="Delete this file?" onClick={async () => { await del(`/api/portal/files/${product}/${f.id}`); files.reload(); onChange() }}>Delete</Button>}</span> }]} />}</Loadable>
  </Panel>
}

// ---------- Team and roles (FR-05) ----------
function Team() {
  const state = useLoad(() => get('/api/portal/members'))
  const [temp, setTemp] = useState(null)
  return <Loadable state={state}>{d => <>
    <PageTitle title="Team & roles" intro={`${d.members.filter(m => m.status === 'active').length} of ${d.seat_limit} users on your plan.`} />
    <Panel title="Members">
      <Table rows={d.members} columns={[{ label: 'Name', key: 'name' }, { label: 'Email', key: 'email' },
        { label: 'Role', render: m => <select value={m.role_id} aria-label={`Role for ${m.name}`} onChange={async e => { try { await patch(`/api/portal/members/${m.id}`, { role_id: e.target.value }); state.reload() } catch (err) { alert(err.message) } }}>{d.roles.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select> },
        { label: 'Status', render: m => <Badge value={m.status} /> },
        { label: '', render: m => <Button variant="link" confirm={m.status === 'active' ? `Remove ${m.name}'s access?` : undefined} onClick={async () => { await patch(`/api/portal/members/${m.id}`, { status: m.status === 'active' ? 'disabled' : 'active' }); state.reload() }}>{m.status === 'active' ? 'Remove access' : 'Restore'}</Button> }]} />
      {temp && <Notice tone="good">Account created. Share this temporary password securely: <code>{temp}</code> — it won’t be shown again. They should change it in Settings.</Notice>}
      <details className="app-details"><summary>Add a member</summary>
        <Form submitLabel="Add member" resetOnSuccess fields={[{ key: 'name', label: 'Name', required: true }, { key: 'email', label: 'Email', type: 'email', required: true }, { key: 'role_id', label: 'Role', type: 'select', required: true, options: d.roles.map(r => [r.id, r.name]) }]}
          onSubmit={async v => { const r = await post('/api/portal/members', v); setTemp(r.temporary_password); state.reload() }} success="Member added." /></details>
    </Panel>
    <Panel title="Roles">
      <Table rows={d.roles} columns={[{ label: 'Role', render: r => <b>{r.name}</b> }, { label: 'Can', render: r => r.permissions.map(p => d.permissions[p]).join(' · ') },
        { label: '', render: r => !r.system && <Button variant="link" confirm="Delete this role?" onClick={async () => { await del(`/api/portal/roles/${r.id}`); state.reload() }}>Delete</Button> }]} />
      <details className="app-details"><summary>Create a custom role</summary>
        <Form submitLabel="Create role" resetOnSuccess fields={[{ key: 'name', label: 'Role name', required: true, placeholder: 'Teacher' }, ...Object.entries(d.permissions).map(([key, text]) => ({ key: `perm:${key}`, label: text, type: 'checkbox' }))]}
          onSubmit={async v => { await post('/api/portal/roles', { name: v.name, permissions: Object.keys(v).filter(k => k.startsWith('perm:') && v[k]).map(k => k.slice(5)) }); state.reload() }} success="Role created." /></details>
    </Panel></>}</Loadable>
}

// ---------- Data export, retention and privacy (FR-21 – FR-23) ----------
function DataPrivacy({ can }) {
  const exports = useLoad(() => get('/api/portal/exports'))
  const retention = useLoad(() => get('/api/portal/retention'))
  const privacy = useLoad(() => can('privacy.manage') ? get('/api/portal/privacy-requests') : Promise.resolve(null))
  return <><PageTitle title="Data & privacy" intro="Export your organization’s records and files at any time, including after your subscription ends." />
    <Panel title="Export" actions={<Button onClick={async () => { await post('/api/portal/exports'); exports.reload() }}>Create export</Button>}>
      <p className="app-fineprint">Exports include every record and file in JSON. Download links last 7 days. Enterprise export help follows your order.</p>
      <Loadable state={exports}>{rows => <Table rows={rows} empty="No exports yet." columns={[{ label: 'Created', render: e => dateTime(e.created_at) }, { label: 'Expires', render: e => date(e.expires_at) }, { label: 'Status', render: e => <Badge value={e.status} /> },
        { label: '', render: e => e.status === 'ready' && <Button variant="link" onClick={() => download(`/api/portal/exports/${e.id}/download`)}>Download</Button> }]} />}</Loadable>
    </Panel>
    <Panel title="Retention schedule">
      <Loadable state={retention}>{rows => rows.filter(r => r.confirmed).length ? <Table rows={rows.filter(r => r.confirmed)} columns={[{ label: 'Product', render: r => label(r.product_code) }, { label: 'Records', render: r => label(r.record_class) }, { label: 'Kept for', render: r => r.action === 'retain' ? 'Kept' : `${r.retain_days} days after the subscription ends, then deleted` }]} />
        : <p className="ui-muted">No deletion schedule has been confirmed for your products yet, so your content is not automatically deleted. Account, billing, tax and security records are kept as the law requires. Deleted data can remain in backups until they rotate.</p>}</Loadable>
    </Panel>
    {can('privacy.manage') && <Panel title="Privacy requests about your records">
      <p className="app-fineprint">People whose records your organization controls (for example students’ families) may ask to see, correct or delete them. We pass verified requests to you.</p>
      <Loadable state={privacy}>{rows => rows?.length ? rows.map(r => <div key={r.id} className="app-row"><div><b>{r.number}</b> · {label(r.type)} request from {r.requester_name} ({r.requester_email}) <Badge value={r.status} /><p>{r.description}</p>{r.customer_response && <p className="ui-muted">Your response: {r.customer_response}</p>}</div>
        {r.status === 'routed_to_customer' && <Form submitLabel="Record response" fields={[{ key: 'response', label: 'What did you do?', type: 'textarea', required: true }]} onSubmit={async v => { await post(`/api/portal/privacy-requests/${r.id}/respond`, v); privacy.reload() }} />}</div>) : <p className="ui-muted">No requests.</p>}</Loadable>
    </Panel>}
  </>
}

// ---------- Support (FR-24, FR-30) ----------
function Support() {
  const tickets = useLoad(() => get('/api/portal/tickets'))
  return <><PageTitle title="Support" intro="Ask for help, report a service fault, or report a suspected security incident." />
    <div className="app-grid">
      <Panel title="Your requests"><Loadable state={tickets}>{rows => <Table rows={rows} onRow={t => navigate(`/app/support/${t.id}`)} empty="No requests yet." columns={[{ label: 'Ref', key: 'number' }, { label: 'Subject', key: 'subject' }, { label: 'Type', render: t => label(t.kind) }, { label: 'Updated', render: t => date(t.updated_at) }, { label: 'Status', render: t => <Badge value={t.status} /> }]} />}</Loadable></Panel>
      <Panel title="New request">
        <Form submitLabel="Send" resetOnSuccess initial={{ kind: 'support', severity: 'normal' }} success={t => `Logged as ${t.number}.`}
          fields={[{ key: 'kind', label: 'Type', type: 'select', options: [['support', 'Question or help'], ['service_fault', 'Something isn’t working'], ['billing', 'Billing'], ['security', 'Suspected account compromise'], ['incident', 'Security incident or data concern']] },
            { key: 'severity', label: 'Urgency', type: 'select', options: ['low', 'normal', 'high', 'urgent'] },
            { key: 'subject', label: 'Subject', required: true }, { key: 'body', label: 'Details', type: 'textarea', required: true, help: 'Never include passwords, full card numbers or CVV.' }]}
          onSubmit={async v => { const t = await post('/api/portal/tickets', v); tickets.reload(); return t }} />
      </Panel>
    </div>
    <Panel title="Product feedback">
      <p className="app-fineprint">Suggestions are kept separately from your records. Please don’t include student, client or other confidential details.</p>
      <Form submitLabel="Send feedback" resetOnSuccess initial={{ category: 'idea' }} success="Thank you!" fields={[{ key: 'category', label: 'Type', type: 'select', options: ['idea', 'usability', 'bug', 'other'] }, { key: 'body', label: 'Your suggestion', type: 'textarea', required: true }]} onSubmit={v => post('/api/portal/feedback', v)} />
    </Panel></>
}

function TicketPage({ id }) {
  const state = useLoad(() => get(`/api/portal/tickets/${id}`), [id])
  return <Loadable state={state}>{t => <><PageTitle title={`${t.number}: ${t.subject}`} intro={`${label(t.kind)} · ${label(t.severity)} urgency`}><Badge value={t.status} /></PageTitle>
    <Panel>{t.messages.map((m, i) => <div key={i} className={`app-msg app-msg-${m.author_type}`}><small>{m.author_type === 'staff' ? 'Novu Labs support' : 'You'} · {dateTime(m.created_at)}</small><p>{m.body}</p></div>)}
      {!['closed'].includes(t.status) && <Form submitLabel="Reply" resetOnSuccess fields={[{ key: 'body', label: 'Reply', type: 'textarea', required: true }]} onSubmit={async v => { await post(`/api/portal/tickets/${t.id}/messages`, v); state.reload() }} />}
    </Panel><Link to="/app/support">← All requests</Link></>}</Loadable>
}

// ---------- Settings (FR-04, FR-27, FR-28) ----------
function Settings({ can, user }) {
  const overview = useLoad(() => get('/api/portal/overview'))
  const contacts = useLoad(() => can('org.manage') ? get('/api/portal/contacts') : Promise.resolve([]))
  const integrations = useLoad(() => get('/api/portal/integrations'))
  const activity = useLoad(() => can('org.manage') ? get('/api/portal/activity') : Promise.resolve([]))
  return <><PageTitle title="Settings" />
    {can('org.manage') && <div className="app-grid">
      <Panel title="Organization"><Loadable state={overview}>{d => <Form initial={{ legal_name: d.organization.legal_name, org_type: d.organization.org_type }} success="Saved."
        fields={[{ key: 'legal_name', label: 'Legal name', required: true }, { key: 'org_type', label: 'Type', type: 'select', options: [['school', 'School or academy'], ['law_firm', 'Law firm'], ['business', 'Business'], ['other', 'Other']] }]}
        onSubmit={v => patch('/api/portal/org', v)} />}</Loadable></Panel>
      <Panel title="Contacts"><Loadable state={contacts}>{rows => <Table rows={rows} columns={[{ label: 'Type', render: c => label(c.kind) }, { label: 'Name', key: 'name' }, { label: 'Email', key: 'email' }, { label: '', render: c => <Button variant="link" onClick={async () => { await del(`/api/portal/contacts/${c.id}`); contacts.reload() }}>Remove</Button> }]} />}</Loadable>
        <details className="app-details"><summary>Add contact</summary><Form submitLabel="Add" resetOnSuccess fields={[{ key: 'kind', label: 'Type', type: 'select', required: true, options: [['billing', 'Billing'], ['technical', 'Technical'], ['privacy', 'Privacy (receives routed privacy requests)'], ['owner', 'Owner']] }, { key: 'name', label: 'Name' }, { key: 'email', label: 'Email', type: 'email', required: true }]} onSubmit={async v => { await post('/api/portal/contacts', v); contacts.reload() }} /></details>
      </Panel>
    </div>}
    <Panel title="Integrations & AI features"><Loadable state={integrations}>{rows => rows.filter(i => !['payment', 'bank'].includes(i.category)).map(i => <IntegrationRow key={i.code} i={i} canManage={can('integrations.manage')} onDone={integrations.reload} />)}</Loadable></Panel>
    <Panel title="Your password"><p className="ui-muted">Signed in as {user.email}</p><Form submitLabel="Change password" resetOnSuccess success="Password changed." fields={[{ key: 'current_password', label: 'Current password', type: 'password', required: true }, { key: 'new_password', label: 'New password', type: 'password', required: true, help: 'At least 10 characters.' }]} onSubmit={v => post('/api/auth/password', v)} /></Panel>
    {can('org.manage') && <Panel title="Activity log"><Loadable state={activity}>{rows => <Table rows={rows} columns={[{ label: 'When', render: a => dateTime(a.at) }, { label: 'Who', render: a => a.actor_name || label(a.actor_type) }, { label: 'Event', key: 'event' }, { label: 'Item', render: a => a.target_type ? label(a.target_type) : '—' }]} />}</Loadable></Panel>}
  </>
}

function IntegrationRow({ i, canManage, onDone }) {
  const [agree, setAgree] = useState(false)
  const [open, setOpen] = useState(false)
  const toggle = async enabled => { await post(`/api/portal/integrations/${i.code}`, { enabled, accepted_notice_id: enabled ? i.notice?.id : undefined }); setOpen(false); onDone() }
  return <div className="app-row"><div><b>{i.name}</b> {i.enabled ? <Badge value="active" /> : <small className="ui-muted">Off</small>}<p className="ui-muted">{i.description} · {i.availability}{i.provider && ` · Provider: ${i.provider}`}{i.sends_customer_content ? ' · Shares the content you choose with this provider when on.' : ''}</p>
    {i.terms_url && <a href={i.terms_url} target="_blank" rel="noreferrer">Provider terms</a>}</div>
    {canManage && (i.enabled ? <Button variant="secondary" onClick={() => toggle(false)}>Turn off</Button>
      : i.notice ? (open ? <div className="app-inline-form"><h3>{i.notice.title} (v{i.notice.version})</h3><p>{i.notice.body}</p><label className="ui-check"><input type="checkbox" checked={agree} onChange={e => setAgree(e.target.checked)} /><span>I understand and want to enable this feature for my organization.</span></label><Button disabled={!agree} onClick={() => toggle(true)}>Enable</Button></div>
        : <button className="ui-button ui-button-secondary" onClick={() => setOpen(true)}>Review and enable</button>)
        : <Button variant="secondary" onClick={() => toggle(true)}>Turn on</Button>)}
  </div>
}

