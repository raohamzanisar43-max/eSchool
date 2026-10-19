import { useMemo, useState, useEffect } from 'react'
import './Pages.css'
import { PricingPage, PolicyPage, AuthPage, CancelPage, RefundRequestPage, PrivacyRequestPage, IntegrationsPage } from './app/PublicPages.jsx'

const productPages = {
  '/products/basic': { title: 'Skoolify for schools', label: 'SCHOOL WORKSPACE', intro: 'A practical home for the student and school records your team works with every day.', points: ['Student, guardian, and staff records', 'Attendance entries by student and class', 'Results, grades, and fee status', 'Organization roles, files, and data exports'], action: 'Create a school account' },
  '/products/mobile-apps': { title: 'Skoolify mobile apps', label: 'LEARNING ON THE GO', intro: 'Keep students, families, and teachers connected from their phones.', points: ['Class updates and school announcements', 'Attendance and timetable access', 'Homework and learning resources', 'Parent and teacher communication'], action: 'Get mobile app updates' },
  '/products/desktop': { title: 'Skoolify Desktop', label: 'DESKTOP SCHOOL MANAGEMENT', intro: 'A focused desktop experience for your school’s administration team.', points: ['Work with core school records', 'Manage fees and accounts', 'Prepare exams and results', 'Keep daily office tasks organized'], action: 'Ask about desktop access' },
  '/products/integrations': { title: 'Connect your school tools', label: 'INTEGRATIONS', intro: 'Bring your school communication and workflows into one connected routine.', points: ['SMS notifications', 'WhatsApp communication workflows', 'Data import and export', 'Integration planning for your institution'], action: 'Discuss an integration' },
  '/products/pro': { title: 'Skoolify Pro', label: 'SELF-HOSTED', intro: 'A configurable school management platform for institutions that want to host their own system.', points: ['Self-hosted deployment options', 'Configurable roles and workflows', 'Institution-wide student and staff records', 'Dedicated implementation planning'], action: 'Talk about Skoolify Pro' },
  '/products/lms': { title: 'Skoolify Learning', label: 'LEARNING MANAGEMENT', intro: 'Organize online learning, course materials, and classroom activity in one place.', points: ['Course and lesson organization', 'Learning resources and assignments', 'Student progress tracking', 'Online class support'], action: 'Explore learning tools' },
  '/products/cloud-services': { title: 'Cloud services', label: 'HOSTING & SUPPORT', intro: 'Get help planning a secure, dependable home for your school’s digital tools.', points: ['Cloud setup guidance', 'Data migration planning', 'Backup and continuity options', 'Ongoing support for administrators'], action: 'Plan cloud services' },
}

const featureItems = [
  ['Student records', 'Keep enrollment details and student information together.'], ['Guardian directory', 'Keep family contact details associated with students.'], ['Staff directory', 'Organize staff profiles and school team access.'], ['Attendance records', 'Record attendance by date, class, student, and status.'], ['Results & grades', 'Store exams, subjects, marks, and grades.'], ['Fee records', 'Track fee periods, amounts, and payment status.'], ['School communications', 'Keep announcements and school messages organized.'], ['Files & exports', 'Upload school files and export organization data.'], ['Roles & permissions', 'Give team members access based on their responsibilities.'],
]

const articles = [
  ['How AI Exam Generators Save Teachers 12+ Hours Every Exam Week', 'A look into how Bloom’s Taxonomy calibrated AI questions improve test rigor while cutting faculty preparation time.', 'AI in Education'],
  ['Touchless School Gate Safety: Facial Attendance & Instant Parent WhatsApp', 'How modern schools are combining facial recognition with automated parental notifications for foolproof campus security.', 'Campus Operations'],
  ['Integrating Tarbiyah & Hifz into Modern School Academics', 'Why forward-thinking Islamic academies are adopting Ayah-by-Ayah memorization tracking alongside Cambridge curricula.', 'Faith & Values'],
]

const faqs = [
  ['What is Skoolify?', 'Skoolify is a school workspace for managing student, guardian, and staff records, attendance, results, fee status, and school communications.'],
  ['Can I use Skoolify for a college or academy?', 'The pages and product concepts are designed for schools, colleges, academies, and other learning institutions.'],
  ['Does Skoolify have mobile access?', 'The mobile app page describes planned mobile workflows for students, families, and teachers. Contact the team to discuss availability.'],
  ['How do I get started?', 'Create an account, set up your organization, and invite your school team. You can review available products and pricing before placing an order.'],
]

function PageHeader() {
  return <header className="local-header"><a className="brand" href="/" aria-label="Skoolify home"><span className="brand-mark">S</span><span>Skoolify<span className="brand-dot">.</span></span></a><nav><a href="/products/basic">Products</a><a href="/features">Features</a><a href="/pricing">Pricing</a><a href="/about">About</a><a href="/help">Help</a><a className="local-login" href="/login">Log in</a><a className="local-button" href="/signup">Get started <span>→</span></a></nav></header>
}

function PageFooter() {
  return <footer className="local-footer"><div><a className="brand" href="/"><span className="brand-mark">S</span><span>Skoolify<span className="brand-dot">.</span></span></a><p>Make school life simpler.</p></div><section><b>Platform</b><a href="/products/basic">Skoolify Basic</a><a href="/products/lms">Learning</a><a href="/features">Features</a><a href="/pricing">Plans</a></section><section><b>Company</b><a href="/about">About</a><a href="/blog">Blog</a><a href="/contact">Contact</a></section><section><b>Support</b><a href="/help">Help center</a><a href="/tutorials">Tutorials</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a></section><section><b>Your account</b><a href="/refund-policy">Cancellation & refunds</a><a href="/cancel">Cancel a subscription</a><a href="/refund-request">Request a refund</a><a href="/privacy-request">Privacy request</a><a href="/integrations">Integrations</a></section><small>© {new Date().getFullYear()} Skoolify</small></footer>
}

export function Layout({ children }) {
  return <div className="local-page"><PageHeader/><main>{children}</main><PageFooter/></div>
}

function ContactForm({ type = 'contact' }) {
  const isLogin = type === 'login'
  const isSignup = type === 'signup'

  // Login State
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')

  // Signup / Contact State
  const [schoolName, setSchoolName] = useState('')
  const [contactName, setContactName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [role, setRole] = useState('School Administrator / Principal')
  const [requirements, setRequirements] = useState('')

  // Submission State
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [successData, setSuccessData] = useState(null)

  const handleQuickFill = (u, p) => {
    setIdentifier(u)
    setPassword(p)
    setErrorMsg('')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setErrorMsg('')

    if (isLogin) {
      try {
        const res = await fetch('/api/auth/login/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
          },
          credentials: 'include',
          body: JSON.stringify({
            username: identifier.trim(),
            password: password.trim()
          })
        })

        const data = await res.json()
        if (!res.ok || !data.user) {
          throw new Error(data.detail || data.error || 'Invalid username or password.')
        }

        try {
          localStorage.setItem('educore_user', JSON.stringify(data.user))
        } catch {
          // ignore localStorage issues in private windows
        }
        setSuccessData(data.user)

        // Automatically open the authenticated EduCore workspace on port 4000
        setTimeout(() => {
          window.location.href = 'http://localhost:4000/'
        }, 1800)
      } catch (err) {
        console.error('Login error:', err)
        setErrorMsg(err.message || 'Cannot connect to authentication service. Ensure backend is running.')
      } finally {
        setLoading(false)
      }
    } else {
      // Demo / Contact Registration
      try {
        const payload = {
          student_name: isSignup ? `Campus Pilot: ${schoolName.trim() || 'New School'}` : `General Campus Inquiry: ${contactName.trim() || 'Visitor'}`,
          parent_name: contactName.trim() || schoolName.trim() || 'Campus Administrator',
          parent_email: email.trim(),
          parent_phone: phone.trim() || '0300 1234567',
          submission_type: 'ONLINE_PUBLIC_FORM',
          notes: isSignup 
            ? `Institutional Demo Request | Role: ${role} | Requirements: ${requirements}`
            : `Contact Inquiry: ${requirements}`
        }

        const res = await fetch('/api/assessments/registrations/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
          },
          credentials: 'include',
          body: JSON.stringify(payload)
        })

        const data = await res.json()
        if (!res.ok) {
          throw new Error(data.error || 'Failed to submit inquiry to server.')
        }

        setSuccessData(data)
      } catch (err) {
        console.error('Registration error:', err)
        setErrorMsg(err.message || 'Could not submit inquiry. Please try again.')
      } finally {
        setLoading(false)
      }
    }
  }

  if (successData) {
    if (isLogin) {
      return (
        <div className="local-form">
          <div className="form-alert-success" role="alert">
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
              <span style={{ fontSize: '20px' }}>✓</span>
              <strong>Welcome, {successData.full_name || successData.username}!</strong>
            </div>
            <p style={{ margin: '0 0 10px', fontSize: '13px' }}>
              Role: <strong>{successData.role}</strong> • Institution: <strong>{successData.school_name || 'NovuLabs Flagship Academy'}</strong>
            </p>
            <p style={{ margin: '0 0 14px', fontSize: '12px', color: '#15803D' }}>
              Your credentials are authenticated. Launching your EduCore Workspace...
            </p>
            <a href="http://localhost:4000/" className="workspace-launch-btn">
              🚀 Enter EduCore Workspace Now →
            </a>
          </div>
        </div>
      )
    }

    return (
      <div className="local-form">
        <div className="form-alert-success" role="alert">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
            <span style={{ fontSize: '20px' }}>✓</span>
            <strong>{isSignup ? 'Campus Pilot Request Received!' : 'Inquiry Sent!'} (Ref #{successData.id})</strong>
          </div>
          <p style={{ margin: '0 0 10px', fontSize: '13px' }}>
            Thank you, <strong>{contactName || schoolName || 'Partner'}</strong>. Your request has been recorded in the central NovuLabs EduCore system.
          </p>
          <p style={{ margin: 0, fontSize: '12px', color: '#15803D' }}>
            Our engineering team has received your submission and will contact you via WhatsApp / email.
          </p>
        </div>
      </div>
    )
  }

  return (
    <form className="local-form" onSubmit={handleSubmit}>
      {isLogin && (
        <div className="login-demo-container">
          <div className="login-demo-title">
            <span>⚡ Quick Demo Credentials (1-Click Fill)</span>
          </div>
          <div className="login-demo-chips">
            <button
              type="button"
              className="login-demo-chip"
              onClick={() => handleQuickFill('admin', 'adminpassword')}
            >
              👑 Admin (Principal / SuperAdmin)
            </button>
            <button
              type="button"
              className="login-demo-chip"
              onClick={() => handleQuickFill('teacher_ahmed', 'teacher123')}
            >
              👨‍🏫 Teacher Cockpit
            </button>
            <button
              type="button"
              className="login-demo-chip"
              onClick={() => handleQuickFill('parent_ahmed', 'parent123')}
            >
              👨‍👩‍👧 Parent Portal
            </button>
            <button
              type="button"
              className="login-demo-chip"
              onClick={() => handleQuickFill('student1', 'student123')}
            >
              🎓 Student Hub
            </button>
          </div>
        </div>
      )}

      {errorMsg && (
        <div className="form-alert-error" role="alert">
          <span>⚠️</span>
          <span>{errorMsg}</span>
        </div>
      )}

      {isSignup && (
        <label>
          School / Campus Name *
          <input
            required
            type="text"
            placeholder="e.g. Crescent International School"
            value={schoolName}
            onChange={(e) => setSchoolName(e.target.value)}
          />
        </label>
      )}

      {(type === 'contact' || isSignup) && (
        <label>
          {isSignup ? 'Principal / Administrator Contact Name *' : 'Your Name *'}
          <input
            required
            type="text"
            placeholder="e.g. Dr. Tariq Mahmood"
            value={contactName}
            onChange={(e) => setContactName(e.target.value)}
          />
        </label>
      )}

      {isLogin ? (
        <label>
          Username or Institutional Email *
          <input
            required
            type="text"
            placeholder="admin or admin@educore.edu.pk"
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
          />
        </label>
      ) : (
        <label>
          Work Email Address *
          <input
            required
            type="email"
            placeholder="principal@school.edu.pk"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
      )}

      {(type === 'contact' || isSignup) && (
        <label>
          Phone / WhatsApp *
          <input
            required
            type="tel"
            placeholder="0300 1234567"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
        </label>
      )}

      {isLogin && (
        <label>
          Password *
          <input
            required
            type="password"
            placeholder="Enter password"
            minLength="4"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
      )}

      {isSignup && (
        <label>
          Your Role
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            <option>School Administrator / Principal</option>
            <option>Academic Director / Coordinator</option>
            <option>Faculty / Teacher</option>
            <option>IT / Systems Head</option>
          </select>
        </label>
      )}

      {(type === 'contact' || isSignup) && (
        <label>
          {isSignup ? 'Campus Scope & Goals' : 'Message / Questions'}
          <textarea
            required
            placeholder={isSignup ? "e.g. 500 students, Cambridge O/A-Levels, interested in Biometric Attendance and AI Exams." : "How can we help your institution?"}
            rows="3"
            value={requirements}
            onChange={(e) => setRequirements(e.target.value)}
          />
        </label>
      )}

      <button className="local-button" type="submit" disabled={loading}>
        {loading
          ? (isLogin ? 'Authenticating...' : 'Submitting to EduCore...')
          : (isLogin ? 'Sign In to Portal' : isSignup ? 'Request Institutional Demo' : 'Send Message')} <span>→</span>
      </button>

      {isLogin && (
        <p className="form-note">
          🔒 Secure 256-Bit SSL cookie authentication direct to Django backend.
        </p>
      )}
    </form>
  )
}

function ProductPage({ data }) {
  return (
    <Layout>
      <section className="local-hero">
        <span className="local-eyebrow">{data.label}</span>
        <h1>{data.title}</h1>
        <p>{data.intro}</p>
        <a className="local-button" href="/contact">{data.action} <span>→</span></a>
        <div className="product-visual">
          <div className="product-visual-sidebar">E<br/>▦<br/>◷<br/>✎</div>
          <div>
            <small>CAMPUS DASHBOARD PREVIEW</small>
            <h3>Real-time operations, standardized.</h3>
            <div className="product-metrics">
              <span><b>Enrolled</b><strong>1,284</strong></span>
              <span><b>Attendance</b><strong>97.2%</strong></span>
              <span><b>Syllabus</b><strong>84%</strong></span>
            </div>
            <div className="product-chart"><i/><i/><i/><i/><i/><i/><i/><i/><i/><i/><i/><i/></div>
          </div>
        </div>
      </section>
      <section className="local-content">
        <div className="local-section-heading">
          <span className="local-eyebrow">KEY CAPABILITIES</span>
          <h2>Engineered for academic precision and zero friction.</h2>
        </div>
        <div className="local-card-grid">
          {data.points.map((point, i) => (
            <article className="local-card" key={point}>
              <span className="local-card-icon">{['✓', '▦', '◷', '✦'][i % 4]}</span>
              <h3>{point}</h3>
              <p>Designed to provide maximum transparency, automation, and speed for your faculty and administration.</p>
            </article>
          ))}
        </div>
      </section>
    </Layout>
  )
}

function FormPage({ path }) {
  const isSignup = path === '/signup'
  const isLogin = path === '/login'
  const title = isSignup ? 'Schedule a 1-on-1 Campus Demo' : isLogin ? 'Sign In to EduCore Portal' : 'Contact NovuLabs EduCore Team'
  const subtitle = isSignup
    ? 'See how NovuLabs EduCore can transform your school’s examinations, attendance, and LMS in under 48 hours.'
    : isLogin
    ? 'Access your dedicated Admin, Teacher, Student, or Parent workspace.'
    : 'Have questions about onboarding, biometric integrations, or pricing? We are here to help.'

  return (
    <Layout>
      <section className="form-page">
        <div>
          <span className="local-eyebrow">{isSignup ? 'CAMPUS PILOT' : isLogin ? 'WORKSPACE LOGIN' : 'GET IN TOUCH'}</span>
          <h1>{title}</h1>
          <p>{subtitle}</p>
          {isLogin && <p className="form-note">Use your institutional credentials provided by your campus administrator.</p>}
        </div>
        <ContactForm type={isSignup ? 'signup' : isLogin ? 'login' : 'contact'}/>
      </section>
    </Layout>
  )
}

function FeaturesPage() {
  return (
    <Layout>
      <section className="local-page-heading">
        <span className="local-eyebrow">NOVULABS EDUCORE ARCHITECTURE</span>
        <h1>14+ Modules for modern education.</h1>
        <p>Explore the complete suite of academic, operational, AI, and values-based tools built into EduCore.</p>
      </section>
      <section className="local-content">
        <div className="local-card-grid">
          {featureItems.map(([title, desc], i) => (
            <article className="local-card" key={title}>
              <span className="local-card-icon">{['▦', '◷', '✎', '⌁', '♧', '◈'][i % 6]}</span>
              <h3>{title}</h3>
              <p>{desc}</p>
            </article>
          ))}
        </div>
      </section>
    </Layout>
  )
}

function ProductsPage() {
  return (
    <Layout>
      <section className="local-page-heading">
        <span className="local-eyebrow">4 DEDICATED PORTALS & MODULES</span>
        <h1>Workspaces that fit every role in your institution.</h1>
        <p>Explore purpose-built interfaces for Principals, Teachers, Students, and Parents.</p>
      </section>
      <section className="local-content">
        <div className="local-card-grid">
          {Object.entries(productPages).map(([path, product]) => (
            <article className="local-card" key={path}>
              <span className="local-eyebrow">{product.label}</span>
              <h3>{product.title}</h3>
              <p>{product.intro}</p>
              <a className="text-link" href={path}>Explore portal →</a>
            </article>
          ))}
        </div>
      </section>
    </Layout>
  )
}

function BlogPage({ path }) {
  const slug = path.split('/')[2]
  const article = articles.find(item => item[0].toLowerCase().replaceAll(' ', '-').replace(/[^a-z0-9-]/g, '') === slug)
  if (article) {
    return (
      <Layout>
        <article className="article-page">
          <span className="local-eyebrow">{article[2]} • NOVULABS JOURNAL</span>
          <h1>{article[0]}</h1>
          <p className="article-lead">{article[1]}</p>
          <p>Modern education demands tools that respect teacher time, enhance academic rigor, and keep parents closely informed. Rather than juggling disparate spreadsheets and multiple disconnected apps, forward-thinking institutions are uniting under single, AI-powered suites.</p>
          <p>NovuLabs EduCore was purpose-built from the ground up to solve these friction points—bringing AI examinations, touchless attendance, Tarbiyah tracking, and unified role portals into a single institutional standard.</p>
          <a className="text-link" href="/blog">← Back to all articles</a>
        </article>
      </Layout>
    )
  }

  return (
    <Layout>
      <section className="local-page-heading">
        <span className="local-eyebrow">CAMPUS INSIGHTS & PEDAGOGY</span>
        <h1>Ideas for progressive school leadership.</h1>
        <p>Practical articles on AI in education, campus safety, and values-based curriculum management.</p>
      </section>
      <section className="local-content">
        <div className="local-card-grid">
          {articles.map(([title, desc, category]) => (
            <article className="local-card blog-card" key={title}>
              <span className="local-eyebrow">{category}</span>
              <h3>{title}</h3>
              <p>{desc}</p>
              <a className="text-link" href={`/blog/${title.toLowerCase().replaceAll(' ', '-').replace(/[^a-z0-9-]/g, '')}`}>Read article →</a>
            </article>
          ))}
        </div>
      </section>
    </Layout>
  )
}

function HelpPage({ path }) {
  const isTutorial = path === '/tutorials'
  const [query, setQuery] = useState('')
  const shownFaqs = useMemo(() => faqs.filter(([q, a]) => `${q} ${a}`.toLowerCase().includes(query.toLowerCase())), [query])

  return (
    <Layout>
      <section className="local-page-heading">
        <span className="local-eyebrow">{isTutorial ? 'VIDEO WALKTHROUGHS' : 'HELP & KNOWLEDGE BASE'}</span>
        <h1>{isTutorial ? 'Master NovuLabs EduCore step by step.' : 'How can we help your campus?'}</h1>
        <p>{isTutorial ? 'Quick video guides for setting up attendance, generating AI exams, and managing portals.' : 'Find answers about EduCore implementation, security, and features.'}</p>
        {!isTutorial && (
          <input className="help-search" aria-label="Search help articles" placeholder="Search questions (e.g. AI exams, biometric sync, Tarbiyah)..." value={query} onChange={e => setQuery(e.target.value)}/>
        )}
      </section>
      <section className="local-content">
        {isTutorial ? (
          <div className="tutorial-list">
            {[
              'Setting up your Campus Profile & Academic Sessions',
              'Configuring Facial Recognition & QR Gate Attendance',
              'Generating Bloom-Calibrated AI Exam Papers',
              'Managing Ayah-by-Ayah Tarbiyah & Hifz Logs',
              'Publishing Digital Daily Diaries to Parent WhatsApp'
            ].map((title, i) => (
              <article key={title}>
                <span>0{i + 1}</span>
                <div>
                  <h3>{title}</h3>
                  <p>Follow our concise, step-by-step walkthrough to configure this feature in your EduCore workspace. Full documentation and best practices are included.</p>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="help-faqs">
            {shownFaqs.map(([q, a]) => (
              <details key={q}>
                <summary>{q}</summary>
                <p>{a}</p>
              </details>
            ))}
            {shownFaqs.length === 0 && (
              <p>No matching help articles. <a href="/contact">Contact our support team</a> and we will assist you immediately.</p>
            )}
          </div>
        )}
      </section>
    </Layout>
  )
}

function AboutPage() {
  return (
    <Layout>
      <section className="local-hero about-hero">
        <span className="local-eyebrow">ABOUT NOVULABS EDUCORE</span>
        <h1>Empowering educators with AI, values, and intelligence.</h1>
        <p>NovuLabs EduCore was created to modernize educational institutions by unifying daily campus administration with cutting-edge artificial intelligence and holistic Tarbiyah.</p>
        <a className="local-button" href="/features">Explore the Platform <span>→</span></a>
      </section>
      <section className="local-content about-content">
        <div>
          <span className="local-eyebrow">OUR PHILOSOPHY</span>
          <h2>Software that frees educators to focus on teaching.</h2>
        </div>
        <p>We believe school software should not just be a digital spreadsheet. It should actively assist educators by automating exam creation with Bloom’s Taxonomy, taking attendance in 15 seconds, and providing parents with instant peace of mind. EduCore is the all-in-one ecosystem where leadership, faculty, students, and families thrive together.</p>
      </section>
    </Layout>
  )
}

function HomeFallback() {
  return (
    <Layout>
      <section className="local-page-heading">
        <span className="local-eyebrow">NOVULABS EDUCORE</span>
        <h1>We couldn’t find that page.</h1>
        <p>Go back to the homepage or explore our dedicated portals.</p>
        <a className="local-button" href="/">Go to Homepage →</a>
      </section>
    </Layout>
  )
}


export default function LocalPage({ path }) {
  if (productPages[path]) return <ProductPage data={productPages[path]}/>
  if (path === '/products') return <ProductsPage/>
  if (path === '/features') return <FeaturesPage/>
  if (path === '/blog' || path.startsWith('/blog/')) return <BlogPage path={path}/>
  if (path === '/help' || path === '/tutorials') return <HelpPage path={path}/>
  if (path === '/about') return <AboutPage/>
  if (path === '/pricing') return <PricingPage/>
  if (path === '/contact') return <FormPage path={path}/>
  if (path === '/signup' || path === '/login') return <AuthPage mode={path.slice(1)}/>
  if (path === '/privacy' || path === '/terms') return <PolicyPage type={path.slice(1)}/>
  if (path === '/refund-policy') return <PolicyPage type='refund'/>
  if (path.startsWith('/policies/')) return <PolicyPage type={path.split('/')[2]}/>
  if (path === '/cancel') return <CancelPage/>
  if (path === '/refund-request') return <RefundRequestPage/>
  if (path === '/privacy-request') return <PrivacyRequestPage/>
  if (path === '/integrations') return <IntegrationsPage/>
  return <HomeFallback/>
}
