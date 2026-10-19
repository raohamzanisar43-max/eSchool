import { useState } from 'react'
import './App.css'
import './Reference.css'
import LocalPage from './Pages.jsx'
import PortalApp from './app/Portal.jsx'
import ConsoleApp from './app/Console.jsx'
import { SandboxPayPage } from './app/PublicPages.jsx'
import { usePath } from './app/ui.jsx'
import './app/app.css'
import './Typography.css'

const features = [
  ['◈', 'Student records', 'Keep enrollment details and student information together.'],
  ['♧', 'Guardian directory', 'Keep family contacts connected to student records.'],
  ['♙', 'Staff directory', 'Organize staff profiles, roles, and access in one workspace.'],
  ['◷', 'Attendance records', 'Record daily attendance by class and student.'],
  ['✎', 'Results & grades', 'Store marks, subjects, exams, and grade details.'],
  ['▤', 'Fee records', 'Track fee periods, amounts, and payment status.'],
  ['✉', 'School communications', 'Keep announcements and school messages organized.'],
  ['▣', 'Files & exports', 'Store school files and export your organization’s data.'],
  ['◎', 'Roles & permissions', 'Give team members access based on their responsibilities.'],
]

const highlights = [
  ['◎', 'One school workspace', 'Keep student, guardian, and staff records connected to daily work.'],
  ['✦', 'Clear team access', 'Use organization roles to decide who can view or update records.'],
  ['↗', 'Your data stays portable', 'Export records and files when your school needs a copy.'],
]

function Brand({ footer = false }) {
  return <a className={`brand ${footer ? 'brand-footer' : ''}`} href="#home" aria-label="Skoolify home"><span className="brand-mark">S</span><span>Skoolify<span className="brand-dot">.</span></span></a>
}

function Dashboard() {
  return (
    <div className="dashboard-wrap" aria-label="Preview of a school management dashboard">
      <div className="orbit orbit-one" /><div className="orbit orbit-two" />
      <div className="float-card float-card-top"><span className="float-icon purple">✓</span><div><b>Attendance marked</b><small>Class 8 · just now</small></div></div>
      <div className="float-card float-card-bottom"><span className="avatar-stack"><i>R</i><i>A</i><i>M</i></span><div><b>Stay in the loop</b><small>Parents & teachers, connected</small></div></div>
      <div className="dashboard">
        <aside className="dash-side"><div className="mini-logo"><span>e</span></div><div className="side-active">▦</div><i>▣</i><i>♧</i><i>◷</i><i>▤</i><i>⚙</i></aside>
        <div className="dash-main">
          <div className="dash-top"><span>Good morning, <b>School team</b> <span className="wave">✦</span></span><span className="dash-date">⌕　 ◉　 <i>ST</i></span></div>
          <div className="dash-heading"><div><small>ILLUSTRATIVE SAMPLE WORKSPACE</small><h3>School overview</h3></div><a href="/app/records">Open records →</a></div>
          <div className="stat-row"><div className="stat-card"><span className="stat-icon peach">♧</span><small>Total students</small><b>1,284</b><em>↗ 12% this month</em></div><div className="stat-card"><span className="stat-icon lilac">▣</span><small>Present today</small><b>1,176</b><em>↗ 92% attendance</em></div><div className="stat-card"><span className="stat-icon mint">▤</span><small>Fees collected</small><b>$24,680</b><em>↗ 8% this month</em></div></div>
          <div className="dash-lower"><div className="chart-card"><div className="chart-title"><b>Attendance overview</b><small>This week⌄</small></div><div className="chart"><div className="chart-labels"><span>100%</span><span>75%</span><span>50%</span><span>25%</span></div><svg viewBox="0 0 440 130" preserveAspectRatio="none" aria-label="Attendance chart"><defs><linearGradient id="fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#9271ed" stopOpacity=".23"/><stop offset="1" stopColor="#9271ed" stopOpacity="0"/></linearGradient></defs><path d="M0 86 C32 76 37 67 70 72 S110 82 142 54 S185 60 212 42 S250 51 281 36 S316 47 348 29 S393 36 440 12 L440 130 L0 130Z" fill="url(#fill)"/><path d="M0 86 C32 76 37 67 70 72 S110 82 142 54 S185 60 212 42 S250 51 281 36 S316 47 348 29 S393 36 440 12" fill="none" stroke="#9271ed" strokeWidth="3" strokeLinecap="round"/></svg></div><div className="chart-days"><span>Mon</span><span>Tue</span><span>Wed</span><span>Thu</span><span>Fri</span><span>Sat</span><span>Sun</span></div></div><div className="events-card"><div className="chart-title"><b>Today’s classes</b><small>View all &nbsp;→</small></div><div className="event"><i className="event-line violet"/><div><b>Mathematics</b><small>Grade 8 · Room 204</small></div><time>09:00</time></div><div className="event"><i className="event-line coral"/><div><b>English language</b><small>Grade 6 · Room 108</small></div><time>10:30</time></div><div className="event"><i className="event-line blue"/><div><b>General science</b><small>Grade 9 · Lab 02</small></div><time>11:45</time></div></div></div>
        </div>
      </div>
    </div>
  )
}

function HomePage() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [faqOpen, setFaqOpen] = useState(0)
  const [email, setEmail] = useState('')
  const [subscribed, setSubscribed] = useState(false)
  return <div id="home">
    <div className="announcement"><span className="announcement-pill">NEW</span> &nbsp; Meet the all-new Skoolify dashboard <a href="#features">Take a look <span>→</span></a><button aria-label="Dismiss announcement" onClick={e => e.currentTarget.parentElement.remove()}>×</button></div>
    <header className="site-header"><div className="nav-shell"><Brand /><button className="mobile-menu" aria-label="Toggle navigation" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? '×' : '☰'}</button><nav className={menuOpen ? 'nav-open' : ''}><div className="nav-dropdown"><a href="#products">Workspace <span className="chevron">⌄</span></a><div className="nav-popover"><b>School teams</b><a href="/products/basic">Student information</a><a href="/products/mobile-apps">Family access</a><a href="/products/desktop">School administration</a><a href="/products/integrations">Connected tools</a><b>More about Skoolify</b><a href="/products/pro">Flexible deployment</a><a href="/products/lms">Learning tools</a><a href="/products/cloud-services">Setup & support</a></div></div><div className="nav-dropdown"><a href="#why">Explore <span className="chevron">⌄</span></a><div className="nav-popover nav-popover-small"><a href="/blog">Journal</a><a href="/features">Features & tools</a><a href="/about">Our story</a></div></div><a href="#features">Features</a><a href="#reviews">How it works</a><div className="nav-dropdown"><a href="#footer">Help <span className="chevron">⌄</span></a><div className="nav-popover nav-popover-small"><a href="/help">Knowledge base</a><a href="/tutorials">Video tutorials</a><a href="/contact">Contact</a></div></div><a className="login-link" href="/login">Log in</a><a className="button button-nav" href="/signup">Create workspace <span>→</span></a></nav></div></header>
    <main>
      <section className="hero-surface"><div className="hero section-shell"><div className="hero-copy"><div className="eyebrow"><span className="rank-badge">S</span><span>MADE FOR THE SCHOOL DAY</span><span className="verified-mark">✦</span></div><h1>A clearer way to<br/><span className="highlight-word">run your school.</span></h1><p className="hero-description">Bring student records, attendance, fees, results, and your school team into one organized workspace.</p><div className="hero-actions"><a className="button button-primary" href="/signup">Set up your workspace <span>→</span></a><a className="watch-link" href="#features"><span className="play-icon">↓</span> See what you can manage</a></div><div className="hero-proof"><div className="proof-avatars"><i>S</i><i>T</i><i>F</i><i>+</i></div><span><b>For school teams and families</b><small>Start with the records your school needs</small></span></div></div><div className="hero-visual"><Dashboard /><div className="hero-spark spark-a">✳</div><div className="hero-spark spark-b">✦</div></div></div></section>
      <section className="trust-strip"><div className="trust-inner"><p>Built around the everyday work of a school</p><div className="school-logos"><span>Student records</span><span>Attendance</span><span>Fees</span><span>Results</span><span>Families</span></div></div></section>
      <section id="why" className="why-section section-shell"><div className="section-heading"><span className="section-kicker">A CALMER SCHOOL WORKFLOW</span><h2>From morning attendance to <span>end-of-term records.</span></h2><p>Bring the day’s essential information into a shared workspace your school team can manage.</p></div><div className="highlight-grid">{highlights.map(([icon,title,desc],i)=><article className="highlight-card" key={title}><div className={`highlight-icon hi-${i}`}>{icon}</div><h3>{title}</h3><p>{desc}</p></article>)}</div><div className="standout-panel"><div><span className="section-kicker">CONTROL AND PORTABILITY</span><p>Set team roles, review activity, and export your school’s records and files.</p><a href="/signup">Set up a school workspace <span>→</span></a></div><ul><li>Organization roles for school teams</li><li>Activity history for important changes</li><li>Exportable records and uploaded files</li><li>Privacy requests and retention controls</li></ul></div><div className="metrics-bar"><div><b>Students</b><small>Records & guardians</small></div><i/><div><b>School team</b><small>Staff & permissions</small></div><i/><div><b>School day</b><small>Attendance & results</small></div><i/><div className="metric-note"><span>One connected workspace</span><small>Records · fees · communications · exports</small></div></div></section>
      <section id="products" className="offer-section section-shell"><div className="offer-heading"><div><span className="section-kicker">A SCHOOL, IN CONTEXT</span><h2>Keep people and <span>daily records connected.</span></h2></div><p>Use one workspace to organize the information your team returns to throughout the term.</p></div><div className="offer-grid"><article className="offer-card offer-portals"><span className="offer-tag">PEOPLE</span><h3>Know your<br/>school community.</h3><p>Organize student, guardian, and staff profiles.</p><img src="/illustrations/people.svg" alt="School community illustration" loading="lazy"/></article><article className="offer-card offer-chat"><span className="offer-tag">DAILY ROUTINES</span><h3>Keep the day’s<br/>records together.</h3><p>Capture attendance and school communications.</p><img src="/illustrations/classroom.svg" alt="School day illustration" loading="lazy"/></article><article className="offer-card offer-reports"><span className="offer-tag">LEARNING</span><h3>Follow results<br/>across the term.</h3><p>Store exams, subjects, marks, and grades.</p><img src="/illustrations/reports.svg" alt="Results overview illustration" loading="lazy"/></article><article className="offer-card offer-sms"><span className="offer-tag">SCHOOL FINANCE</span><h3>Keep fee status<br/>easy to find.</h3><p>Record fee periods, amounts, and payments.</p><img src="/illustrations/messages.svg" alt="School administration illustration" loading="lazy"/></article><article className="offer-card offer-live"><span className="offer-tag">SCHOOL DATA</span><h3>Stay in control<br/>of your records.</h3><p>Manage team access and export your data.</p><img src="/illustrations/chat.svg" alt="School data workspace illustration" loading="lazy"/></article></div></section>
      <section id="features" className="features-section section-shell"><div className="section-heading"><span className="section-kicker">A SINGLE STOP SOLUTION</span><h2>Everything in its <span>right place.</span></h2><p>Comprehensive features for every need in school management.</p></div><div className="feature-grid">{features.map(([icon,title,desc],i)=><article className="feature-card" key={title}><span className={`feature-icon feature-${i%4}`}>{icon}</span><h3>{title}</h3><p>{desc}</p><a href="/features" aria-label={`Learn about ${title}`}>↗</a></article>)}</div><a className="button button-outline" href="/features">Explore all features <span>→</span></a></section>
      <section className="quote-section"><div className="quote-inner section-shell"><div className="quote-decoration">↗</div><div className="quote-content"><span className="section-kicker">A PRACTICAL DAILY RHYTHM</span><h2>Give the important work a <span>clear place.</span></h2><div className="review-card" id="reviews"><div className="review-stars">01 — 03</div><blockquote>Start with the people in your school community. Keep attendance, fees, results, and communication connected to their records as the year moves forward.</blockquote><div className="review-person"><span className="review-avatar review-0">S</span><div><b>A school workspace that follows your routine</b><small>Students · guardians · staff · school records</small></div></div></div></div><div className="quote-side-art"><div className="testimonial-blob"><span>✳</span><b>Less scattered<br/>school admin.</b><i>↗</i></div><div className="side-spark">✦</div><div className="side-flower">✽</div></div></div></section>
      <section className="faq-section section-shell"><div className="section-heading"><span className="section-kicker">A FEW QUICK ANSWERS</span><h2>Questions? <span>We’re here.</span></h2><p>Learn a little more about Skoolify and getting started.</p></div><div className="faq-list">{[
        ['What is Skoolify?', 'Skoolify is an online school management software and student information system that helps schools, colleges, and academies manage admissions, attendance, exams, results, timetables, and more.'],
        ['What does Skoolify cost?', 'Plans and prices are shown in the product catalog. You can review the full order and renewal terms before placing an order.'],
        ['Can Skoolify be used for colleges and universities?', 'Yes. Skoolify supports schools, colleges, universities, and academies of different sizes.'],
        ['Can I manage admissions and attendance online?', 'Yes. You can manage student admissions, keep student records, and track attendance in the school management system.'],
        ['Is Skoolify cloud-based or self-hosted?', 'Both options are available. Choose the hosted cloud solution or explore self-hosted products for your institution.'],
        ['How do I get started?', 'Sign up for an account, verify your email, and configure your school profile to begin setting up your institution.'],
      ].map(([question,answer],i)=><article className={`faq-item ${faqOpen===i?'faq-active':''}`} key={question}><button aria-expanded={faqOpen===i} onClick={()=>setFaqOpen(faqOpen===i?-1:i)}><span>{question}</span><i>{faqOpen===i?'−':'+'}</i></button>{faqOpen===i&&<p>{answer}</p>}</article>)}</div></section>
      <section id="get-started" className="cta-section section-shell"><div className="cta-card"><div className="cta-decoration cta-dots"/><div className="cta-decoration cta-star">✳</div><span className="section-kicker">START WITH YOUR SCHOOL’S NEEDS</span><h2>Make room for<br/>the <span>work that matters.</span></h2><p>Set up your organization, invite your team, and bring your school records together.</p><a className="button button-light" href="/signup">Create a school workspace <span>→</span></a><small>Review available products and pricing before you commit.</small></div></section>
    </main>
    <footer id="footer" className="site-footer"><div className="footer-inner section-shell"><div className="footer-main"><div className="footer-about"><Brand footer/><p>Skoolify brings school records, everyday administration, and team access into one workspace.</p><div className="social-links"><a href="/blog" aria-label="Skoolify journal">b</a><a href="/features" aria-label="Skoolify features">✦</a><a href="/help" aria-label="Skoolify help">?</a></div></div><div className="footer-column"><b>Information</b><a href="/products">Products</a><a href="/pricing">Plans & pricing</a><a href="/features">Features & tools</a><a href="/about">About Skoolify</a></div><div className="footer-column"><b>Support</b><a href="/help">Knowledge base</a><a href="/tutorials">Video tutorials</a><a href="/blog">Our journal</a><a href="/contact">Contact us</a></div><div className="footer-newsletter"><b>Get updates from Skoolify</b><p>Subscribe now to be in the know.</p><form onSubmit={e=>{e.preventDefault();if(email.includes('@'))setSubscribed(true)}}><input type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="Email address" required/><button aria-label="Subscribe">→</button></form><small>{subscribed?'Thanks for subscribing!':'By subscribing, you accept our privacy policy.'}</small><a className="footer-contact" href="/contact">Contact the Skoolify team</a></div></div><div className="footer-bottom"><span>© {new Date().getFullYear()} Skoolify · All rights reserved.</span><div><a href="/privacy">Privacy</a><a href="/terms">Terms</a></div></div></div></footer>
  </div>
}

function App() {
  const path = usePath().split('?')[0].replace(/\/$/, '') || '/'
  if (path === '/app' || path.startsWith('/app/')) return <PortalApp/>
  if (path === '/console' || path.startsWith('/console/')) return <ConsoleApp/>
  if (path === '/pay/sandbox') return <SandboxPayPage/>
  return path === '/' ? <HomePage/> : <LocalPage key={path} path={path}/>
}

export default App
