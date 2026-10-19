import { useMemo, useState } from 'react'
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
  ['A calmer start to the school year', 'A simple checklist for preparing classes, timetables, and family communication before students return.', 'Planning'],
  ['Making attendance easier for everyone', 'Ways to make daily attendance clearer for teachers, administrators, students, and families.', 'School operations'],
  ['Better school communication, one update at a time', 'How a thoughtful communication routine can keep families informed without overwhelming them.', 'Community'],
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
  const [sent, setSent] = useState(false)
  const isAccount = type === 'signup' || type === 'login'
  return <form className="local-form" onSubmit={e => { e.preventDefault(); setSent(true) }}>
    {type === 'signup' && <label>School or institution<input required placeholder="Your school name"/></label>}
    {type === 'contact' && <label>Your name<input required placeholder="Full name"/></label>}
    <label>Email address<input required type="email" placeholder="you@school.edu"/></label>
    {type === 'login' && <label>Password<input required type="password" placeholder="Your password" minLength="6"/></label>}
    {type === 'signup' && <label>Your role<select defaultValue=""><option value="" disabled>Select a role</option><option>School administrator</option><option>Teacher</option><option>Parent</option><option>Other</option></select></label>}
    {type === 'contact' && <label>How can we help?<textarea required placeholder="Tell us a little about what you need." rows="4"/></label>}
    <button className="local-button" type="submit">{type === 'login' ? 'Log in' : type === 'signup' ? 'Request an account' : 'Prepare message'} <span>→</span></button>
    {sent && <p className="form-note">{isAccount ? 'Thanks. This demo form is ready, but account authentication is not connected yet.' : 'Thanks. This demo form is ready, but message delivery is not connected yet.'}</p>}
  </form>
}

function ProductPage({ data }) {
  return <Layout><section className="local-hero"><span className="local-eyebrow">{data.label}</span><h1>{data.title}</h1><p>{data.intro}</p><a className="local-button" href="/contact">{data.action} <span>→</span></a><div className="product-visual"><div className="product-visual-sidebar">S<br/>▦<br/>◷<br/>▤</div><div><small>SCHOOL OVERVIEW</small><h3>Your school, at a glance.</h3><div className="product-metrics"><span><b>Students</b><strong>1,248</strong></span><span><b>Present today</b><strong>94%</strong></span><span><b>Open tasks</b><strong>18</strong></span></div><div className="product-chart"><i/><i/><i/><i/><i/><i/><i/><i/><i/><i/><i/><i/></div></div></div></section><section className="local-content"><div className="local-section-heading"><span className="local-eyebrow">WHAT’S INCLUDED</span><h2>Tools for the work your school does every day.</h2></div><div className="local-card-grid">{data.points.map((point,i)=><article className="local-card" key={point}><span className="local-card-icon">{['✓','▦','◷','✦'][i%4]}</span><h3>{point}</h3><p>Keep this part of school life organized and easy to follow for your team.</p></article>)}</div></section></Layout>
}

function FormPage({ path }) {
  const isSignup = path === '/signup'
  const isLogin = path === '/login'
  const title = isSignup ? 'Create your school account' : isLogin ? 'Welcome back' : 'Talk to the Skoolify team'
  const subtitle = isSignup ? 'Tell us about your school to get started.' : isLogin ? 'Sign in to continue to your school workspace.' : 'Share a few details and we’ll help you find the right next step.'
  return <Layout><section className="form-page"><div><span className="local-eyebrow">{isSignup ? 'GET STARTED' : isLogin ? 'YOUR WORKSPACE' : 'CONTACT'}</span><h1>{title}</h1><p>{subtitle}</p>{isLogin && <p className="form-note">Authentication is not connected in this project yet.</p>}</div><ContactForm type={isSignup?'signup':isLogin?'login':'contact'}/></section></Layout>
}

function FeaturesPage() {
  return <Layout><section className="local-page-heading"><span className="local-eyebrow">SKOOLIFY FEATURES</span><h1>One place for school operations.</h1><p>Explore the tools that help keep your institution organized and connected.</p></section><section className="local-content"><div className="local-card-grid">{featureItems.map(([title,desc],i)=><article className="local-card" key={title}><span className="local-card-icon">{['▦','◷','▤','⌁','✎','◈'][i%6]}</span><h3>{title}</h3><p>{desc}</p></article>)}</div></section></Layout>
}

function ProductsPage() {
  return <Layout><section className="local-page-heading"><span className="local-eyebrow">SKOOLIFY PRODUCTS</span><h1>Tools that fit the way your school works.</h1><p>Start with school management essentials, then explore learning, mobile, and hosting options.</p></section><section className="local-content"><div className="local-card-grid">{Object.entries(productPages).map(([path,product])=><article className="local-card" key={path}><span className="local-eyebrow">{product.label}</span><h3>{product.title}</h3><p>{product.intro}</p><a className="text-link" href={path}>Learn more →</a></article>)}</div></section></Layout>
}

function BlogPage({ path }) {
  const slug = path.split('/')[2]
  const article = articles.find(item => item[0].toLowerCase().replaceAll(' ','-').replace(/[^w-]/g,'') === slug)
  if (article) return <Layout><article className="article-page"><span className="local-eyebrow">{article[2]} · SKOOLIFY JOURNAL</span><h1>{article[0]}</h1><p className="article-lead">{article[1]}</p><p>Strong school routines grow from clear information and small, repeatable steps. Start by agreeing on the details your team needs, make responsibilities easy to understand, and share updates through a channel families can find.</p><p>Skoolify is designed to bring these everyday tasks together so school teams can spend less time chasing information and more time supporting learning.</p><a className="text-link" href="/blog">← Back to all articles</a></article></Layout>
  return <Layout><section className="local-page-heading"><span className="local-eyebrow">SKOOLIFY JOURNAL</span><h1>Ideas for a smoother school day.</h1><p>Practical notes on school operations, learning, and communication.</p></section><section className="local-content"><div className="local-card-grid">{articles.map(([title,desc,category])=><article className="local-card blog-card" key={title}><span className="local-eyebrow">{category}</span><h3>{title}</h3><p>{desc}</p><a className="text-link" href={`/blog/${title.toLowerCase().replaceAll(' ','-').replace(/[^a-z0-9-]/g,'')}`}>Read article →</a></article>)}</div></section></Layout>
}

function HelpPage({ path }) {
  const isTutorial = path === '/tutorials'
  const [query, setQuery] = useState('')
  const shownFaqs = useMemo(() => faqs.filter(([q,a]) => `${q} ${a}`.toLowerCase().includes(query.toLowerCase())), [query])
  return <Layout><section className="local-page-heading"><span className="local-eyebrow">{isTutorial?'LEARNING CENTER':'HELP CENTER'}</span><h1>{isTutorial?'Learn Skoolify, step by step.':'How can we help?'}</h1><p>{isTutorial?'Short walkthroughs for setting up and running your school workspace.':'Find answers about Skoolify and managing your school.'}</p>{!isTutorial&&<input className="help-search" aria-label="Search help articles" placeholder="Search questions…" value={query} onChange={e=>setQuery(e.target.value)}/>}</section><section className="local-content">{isTutorial?<div className="tutorial-list">{['Set up your school profile','Add classes, subjects, and staff','Enroll students and organize records','Take attendance and build your timetable','Set up fees, exams, and reports'].map((title,i)=><article key={title}><span>0{i+1}</span><div><h3>{title}</h3><p>Open the relevant section in your workspace, enter the required details, and save your changes. Review the setup with your school administrator before inviting your team.</p></div></article>)}</div>:<div className="help-faqs">{shownFaqs.map(([q,a])=><details key={q}><summary>{q}</summary><p>{a}</p></details>)}{shownFaqs.length===0&&<p>No matching help articles. <a href="/contact">Contact us</a> and we’ll point you in the right direction.</p>}</div>}</section></Layout>
}

function AboutPage() {
  return <Layout><section className="local-hero about-hero"><span className="local-eyebrow">ABOUT SKOOLIFY</span><h1>More time for what matters at school.</h1><p>Skoolify brings the everyday work of school management into a clearer, more connected workspace.</p><a className="local-button" href="/features">Explore the platform <span>→</span></a></section><section className="local-content about-content"><div><span className="local-eyebrow">OUR APPROACH</span><h2>Good tools should make school feel more manageable.</h2></div><p>We believe school software should be straightforward for the people who use it every day. Skoolify is organized around the essential work of school communities: caring for student records, supporting teachers, keeping families informed, and helping administrators see what needs attention.</p></section></Layout>
}

function HomeFallback() {
  return <Layout><section className="local-page-heading"><span className="local-eyebrow">SKOOLIFY</span><h1>We couldn’t find that page.</h1><p>Go back to the homepage or choose a section below.</p><a className="local-button" href="/">Go to homepage →</a></section></Layout>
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
