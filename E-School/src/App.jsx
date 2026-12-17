import { useState } from 'react'
import './App.css'
import './Reference.css'
import LocalPage from './Pages.jsx'
import './Typography.css'
import Navbar, { Brand } from './Navbar.jsx'
import Footer from './Footer.jsx'
import dashboardImg from './assets/dashboard.png'

const features = [
  ['✎', 'AI Smart Exams', 'Generate Bloom’s Taxonomy-calibrated question papers, MCQs, theory rubrics, and automated grading keys.'],
  ['◷', 'Smart Face Attendance', 'Rapid attendance tracking with facial recognition, student QR cards, and teacher 15-second manual grid.'],
  ['✉', 'Digital Daily Diary', 'Assign homework, teacher remarks, and lesson logs with automated real-time parent WhatsApp delivery.'],
  ['♧', 'Islamic Studies & Tarbiyah', 'Ayah-level Quranic Hifz tracker (Sabaq, Sabqi, Manzil), Tajweed fluency metrics, and Salah logs.'],
  ['⌁', 'Next-Gen LMS', 'Stream video lectures, upload syllabus milestones, attach lesson slides, and track course completion heatmaps.'],
  ['◈', 'Onsite Admissions', 'Manage incoming applications, entrance assessments, document verification, and one-click student enrollment.'],
  ['▦', 'Timetable & Scheduling', 'Automated period scheduling, conflict-free classroom allocation, and rapid teacher substitution matrix.'],
  ['◎', 'Homework & Assignments', 'Distribute multimedia assignments with submission countdowns, teacher markup, and rubric grading.'],
  ['▣', 'Digital Library', 'Complete cataloging, ISBN lookup, barcode circulation, due date tracking, and digital resource lending.'],
  ['✧', 'STEAM & Future Skills', 'Nurture coding, robotics, public speaking, and 21st-century learner competencies with achievement badges.'],
  ['✦', 'Parent-Teacher Meetings (PTM)', 'Schedule and track structured parent-teacher conferences, student progress logs, and action items.'],
  ['▱', 'Academic Reports & Analytics', 'In-depth multi-board report cards, student percentile radar charts, and Cambridge/National standard compliance.'],
  ['⌁', 'Encrypted Campus Chat', 'Role-scoped secure instant messaging between teachers, parents, and administrative leadership with chat monitoring.'],
  ['♙', 'Staff & Faculty Management', 'Organize teacher profiles, subject assignments, department quotas, and faculty attendance.'],
]

const highlights = [
  ['◎', '4 Dedicated Portals', 'Tailored, distraction-free workspaces for School Admins, Teachers, Students, and Parents.'],
  ['✦', 'AI-First Intelligence', 'Bloom’s Taxonomy exam generation, automated rubric keys, and real-time student at-risk detection.'],
  ['↗', 'Values-Based Education', 'Comprehensive Islamic Studies framework, Ayah-by-Ayah Hifz tracker, and holistic Tarbiyah monitoring.'],
]




function PageDivider({ label, icon = '✦' }) {
  return (
    <div className="page-divider" role="separator" aria-label={label}>
      <span><i>{icon}</i>{label}</span>
    </div>
  )
}

function Dashboard() {
  return (
    <div
      className="dashboard-wrap"
      aria-label="NovuLabs EduCore school management dashboard preview"
    >
      <img
        src={dashboardImg}
        alt="NovuLabs EduCore School Management Dashboard"
        className="dashboard-preview-image"
      />
      <div className="dashboard-chip chip-ai"><span className="chip-icon">AI</span><span>AI<small>Exam Generation</small></span></div>
      <div className="dashboard-chip chip-face"><span className="chip-icon">◉</span><span>Facial<small>Attendance</small></span></div>
      <div className="dashboard-chip chip-verified"><span className="chip-icon">✓</span><span>Face Attendance Verified<small>Grade 9-A • Just now</small></span></div>
      <div className="dashboard-chip chip-diary"><span className="chip-icon">✉</span><span>Digital Diary Sync<small>Parents &amp; teachers connected via WhatsApp</small></span></div>
    </div>
  );
}





function HomePage() {
  const [faqOpen, setFaqOpen] = useState(0)
  const [activeReview, setActiveReview] = useState(0)

  const reviews = [
    ['“NovuLabs EduCore replaced disconnected software tools across our campus. Marking attendance takes 15 seconds, and teachers love the AI question generator during exam weeks.”', 'Dr. Tariq Al-Mansoor', 'Managing Director • Beacon Crescent International Schools'],
    ['“The AI Smart Exam generator alone saves our faculty over 12 hours every exam cycle. And parents appreciate the instant WhatsApp attendance alerts when their children enter the school gate.”', 'Sarah Jenkins, M.Ed.', 'Academic Vice Principal • Oakridge Global Academy'],
    ['“The Ayah-level Hifz & Tarbiyah tracker is something we had searched for years. It allows teachers and parents to monitor Quranic memorization progress with absolute clarity.”', 'Mufti Imran Qureshi', 'Head of Islamic Curriculum • Al-Huda Islamic Collegiate'],
  ]

  const faqs = [
    ['What is NovuLabs EduCore?', 'NovuLabs EduCore is an integrated, next-generation AI School ERP, LMS, and Campus Intelligence Suite. It connects administrators, teachers, students, and parents with automated assessments, facial attendance, digital daily diary, Islamic studies, and future skills portfolios.'],
    ['What are the 4 dedicated portals?', 'EduCore provides 4 purpose-built portals: Admin Portal for campus management and admissions; Teacher Portal for rapid attendance, AI exams, and diary; Student Portal for video courses, assignments, and skills; and Parent Portal for live attendance, diary logs, PTMs, and direct teacher chat.'],
    ['How does the AI Smart Exam and Question Generator work?', 'Our assessment engine is calibrated against national curricula and Bloom’s Taxonomy. Teachers can specify subject, grade, chapter, cognitive difficulty, and format (MCQs, structured theory, or oral rubrics). Teachers maintain 100% human editorial authority to review and customize questions.'],
    ['Do we need specialized biometric hardware for attendance?', 'No. EduCore supports facial recognition, QR code badges on student IDs, and standard RFID/biometric readers. Teachers can also mark 35 students in 15 seconds using our intuitive manual grid with zero additional hardware required.'],
    ['What is the Islamic Studies and Tarbiyah module?', 'Tailored for faith-based schools and Islamic academies, this module includes an Ayah-level Hifz tracker (Sabaq, Sabqi, Manzil), Tajweed fluency tracking, daily prayer (Salah) habit checks with parental verification, and holistic Islamic Akhlaq character scoring.'],
    ['Can we customize report cards to match our school or board requirements?', 'Yes. EduCore generates official PDF report cards supporting custom school crests, principal signatures, letterhead styling, dual-language headings, and custom grading scales (Cambridge A*-G, GPA 4.0, or percentage bands).'],
    ['How fast can our school onboard and migrate data?', 'Most schools complete full onboarding in under 48 hours. NovuLabs provides automated CSV/Excel import tools for student records, staff details, and past grades. Our implementation team is available to assist throughout the transition.'],
  ]

  return (
    <div id="home">
      <Navbar />

      <main>
        {/* Hero Section */}
        <section className="hero-surface">
          <div className="hero section-shell">
            <div className="hero-copy">
              <div className="eyebrow">
                <span>AI-POWERED • MODERN • ALL-IN-ONE</span>
              </div>
              <h2>
                Smarter School<br/>
                Management for a<br/>
                <span className="highlight-word">Brighter Tomorrow</span>
              </h2>
              <p className="hero-description">
                NovuLabs EduCore brings together AI-powered automation, real-time insights and a complete suite of tools — helping schools, colleges and universities manage admissions, academics, faculty, and operations effortlessly, all in one platform.
              </p>
              <div className="hero-features">
                {[
                  ['M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-8 9a6 6 0 0 1 12 0H4Zm13-8h4v2h-4v-2Zm0 4h4v2h-4v-2Z', 'Admissions & Enrollment', 'Simplify the admissions process'],
                  ['M12 3 1 9l11 6 9-4.9V17h2V9L12 3Zm-6 9.200v4c0 1.700 2.700 3.300 6 3.300s6-1.600 6-3.300v-4L12 17l-6-4.800Z', 'Academic Management', 'Track progress, results & performance'],
                  ['M9 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7Zm7 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM2 20c0-3.300 3-5.500 7-5.500s7 2.200 7 5.500H2Zm14.500-5.300c3 .2 5.500 1.800 5.500 5.300h-4.300c0-2-.5-3.700-1.200-5.300Z', 'Faculty & Staff', 'Manage your team with ease'],
                  ['M12 6.500C10.500 5.300 8.500 4.700 5 4.700v13c3.500 0 5.500.6 7 1.800 1.500-1.200 3.500-1.800 7-1.800v-13c-3.500 0-5.500.6-7 1.800Z', 'Digital Library', 'Learning resources at your fingertips'],
                  ['M4 20V10h4v10H4Zm6 0V4h4v16h-4Zm6 0v-7h4v7h-4Z', 'Reports & Analytics', 'Data-driven decisions'],
                ].map(([path, title, text]) => (
                  <div className="hero-feature" key={title}>
                    <span className="hero-feature-icon">
                      <svg viewBox="0 0 24 24" width="26" height="26" fill="currentColor"><path d={path} /></svg>
                    </span>
                    <b>{title}</b>
                    <small>{text}</small>
                  </div>
                ))}
              </div>
              <div className="hero-actions">
                <a className="button button-primary" href="/signup">Start Free 14-Day Trial <span>→</span></a>
                <a className="watch-link" href="#products"><span className="play-icon">▶</span> Watch Platform Overview</a>
              </div>
              <div className="hero-proof">
                <div className="proof-avatars"><i>A</i><i>T</i><i>S</i><i>P</i></div>
                <span>
                  <b>Trusted by 1,000+ Schools & Colleges</b>
                  <small>From small schools to large universities — we're with you.</small>
                </span>
              </div>
            </div>
            <div className="hero-visual">
              <Dashboard />
              <div className="hero-spark spark-a">✳</div>
              <div className="hero-spark spark-b">✦</div>
            </div>
          </div>
        </section>

        {/* Assurance Strip */}
        <section className="assurance-strip" aria-label="Why choose NovuLabs EduCore">
          <div className="assurance-inner">
            {[
              [
                <svg key="i" viewBox="0 0 24 24" width="38" height="38" fill="currentColor"><path d="M12 2 4 5v6c0 5 3.4 9.3 8 11 4.6-1.7 8-6 8-11V5l-8-3Zm1 15h-2v-4H7v-2h4V7h2v4h4v2h-4v4Z"/></svg>,
                'Secure & Reliable', 'Your data, always protected',
              ],
              [
                <svg key="i" viewBox="0 0 24 24" width="38" height="38" fill="currentColor"><path d="M12 3 1 9l11 6 9-4.9V17h2V9L12 3Zm-6 9.2v4c0 1.7 2.7 3.3 6 3.3s6-1.6 6-3.3v-4L12 17l-6-4.8Z"/></svg>,
                'Built for Education', 'Trusted by 1,000+ institutions',
              ],
              [
                <svg key="i" viewBox="0 0 24 24" width="38" height="38" fill="currentColor"><path d="M10 4c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7Zm8-3c.3 2 1 2.700 3 3-2 .3-2.700 1-3 3-.3-2-1-2.700-3-3 2-.3 2.700-1 3-3Zm0 14c.3 2 1 2.700 3 3-2 .3-2.700 1-3 3-.3-2-1-2.700-3-3 2-.3 2.700-1 3-3Z"/></svg>,
                'AI-Powered Insights', 'Make smarter decisions',
              ],
              [
                <svg key="i" viewBox="0 0 24 24" width="38" height="38" fill="currentColor"><path d="M12 2a9 9 0 0 0-9 9v5a3 3 0 0 0 3 3h1v-8H5v-0a7 7 0 0 1 14 0h-2v8h1v1a2 2 0 0 1-2 2h-3v2h3a4 4 0 0 0 4-4v-9a9 9 0 0 0-9-9Z"/></svg>,
                'Dedicated Support', 'We’re here when you need us',
              ],
            ].map(([icon, title, text]) => (
              <div className="assurance-item" key={title}>
                <span className="assurance-icon">{icon}</span>
                <span>
                  <b>{title}</b>
                  <small>{text}</small>
                </span>
              </div>
            ))}
          </div>
        </section>

        {/* Trust Metrics Strip */}
        <section className="trust-strip">
          <div className="trust-inner">
            <p>Empowering progressive campuses with institutional-grade intelligence</p>
            <div className="school-logos metric-list">
              {[
                ['14+', 'Integrated Modules'],
                ['4', 'Dedicated Portals'],
                ['99.8%', 'Attendance Accuracy'],
                ['45', 'hrs/mo Saved'],
                ['99.95%', 'Cloud SLA'],
              ].map(([value, label]) => (
                <span className="metric" key={label}>
                  <strong>{value}</strong>
                  <em>{label}</em>
                </span>
              ))}
            </div>
          </div>
        </section>

<PageDivider label="Why EduCore" icon="✓" />

        {/* Why Choose EduCore */}
        <section id="why" className="wc-section">
          <div className="wc-inner">
            <div className="wc-heading">
              <span className="wc-kicker">WHY CHOOSE NOVULABS EDUCORE?</span>
              <h2>A smarter foundation for <span>campus excellence.</span></h2>
              <p>Unify academic planning, examinations, attendance, and parent communication into one seamless ecosystem.</p>
            </div>
            <div className="wc-cards">
              {[
                ['M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm7 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM2 20c0-3.3 3-5.5 7-5.5s7 2.2 7 5.5H2Z', 'wc-c0'],
                ['M10 4c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7Zm8-3c.3 2 1 2.7 3 3-2 .3-2.7 1-3 3-.3-2-1-2.7-3-3 2-.3 2.7-1 3-3Z', 'wc-c1'],
                ['M20 4C9 4 4 9 4 16c0 1.5.3 2.8.8 4C6 18 8 14 12 12c-3 3-4.5 6-5 9 1.5.7 3 1 5 1 6 0 9-6 8-18Z', 'wc-c2'],
              ].map(([path, cls], i) => (
                <article className={`wc-card ${cls}`} key={highlights[i][1]}>
                  <span className="wc-card-icon"><svg viewBox="0 0 24 24" width="28" height="28" fill="currentColor"><path d={path} /></svg></span>
                  <h3>{highlights[i][1]}</h3>
                  <span className="wc-arrow">→</span>
                  <p>{highlights[i][2]}</p>
                </article>
              ))}
            </div>
            <div className="wc-row">
              <div className="wc-enterprise">
                <span className="wc-ent-icon">▦</span>
                <div>
                  <small>ENTERPRISE-GRADE RELIABILITY</small>
                  <p>Built for modern schools that value data privacy, student safety, and seamless everyday workflows.</p>
                  <a href="/demo">▣ Schedule your 1-on-1 school walkthrough <span>→</span></a>
                </div>
              </div>
              <ul className="wc-checks">
                <li>Strict multi-tenant security and Role-Based Access Control (RBAC)</li>
                <li>AES-256 data encryption at rest and TLS 1.3 in transit</li>
                <li>AI assessments aligned with Bloom’s Taxonomy and national curricula</li>
                <li>Daily automated off-site backups with guaranteed 99.95% uptime</li>
              </ul>
            </div>
            <div className="wc-portals">
              {[
                ['M12 2 4 5v6c0 5 3.4 9.3 8 11 4.6-1.7 8-6 8-11V5l-8-3Z', 'Admin Portal', 'Admissions, Timetables & Reports', 'wc-p0'],
                ['M3 4h18v11H3V4Zm2 2v7h14V6H5Zm4 11h6l1 3H8l1-3Z', 'Teacher Portal', 'Face Attendance & AI Exams', 'wc-p1'],
                ['M12 3 1 9l11 6 9-4.9V17h2V9L12 3Zm-6 9.2v4c0 1.7 2.7 3.3 6 3.3s6-1.6 6-3.3v-4L12 17l-6-4.8Z', 'Student Portal', 'LMS Courses & STEAM Skills', 'wc-p2'],
                ['M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm7 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM2 20c0-3.3 3-5.5 7-5.5s7 2.2 7 5.5H2Z', 'Parent Portal', 'Live Gate Attendance, Diary & WhatsApp Alerts', 'wc-p3'],
              ].map(([path, title, text, cls]) => (
                <div className={`wc-portal ${cls}`} key={title}>
                  <span className="wc-portal-icon"><svg viewBox="0 0 24 24" width="26" height="26" fill="currentColor"><path d={path} /></svg></span>
                  <span><b>{title}</b><small>{text}</small></span>
                  <i>›</i>
                </div>
              ))}
            </div>
          </div>
        </section>

<PageDivider label="Four Portals" icon="◎" />

        {/* 4 Dedicated Portals Section */}
        <section id="products" className="offer-section section-shell">
          <div className="offer-heading">
            <div>
              <span className="section-kicker">4 DEDICATED WORKSPACES</span>
              <h2>One platform, <span>every role empowered.</span></h2>
            </div>
            <p>EduCore delivers dedicated, distraction-free digital environments tailored to each campus stakeholder.</p>
          </div>
          <div className="offer-grid">
            <article className="offer-card offer-portals">
              <span className="offer-tag">PORTAL 01 • CAMPUS LEADERSHIP</span>
              <h3>Admin & Principal<br/>Command Center.</h3>
              <p>Admissions pipeline, master timetable scheduling, library circulation, teacher attendance, and campus-wide chat monitoring.</p>
              <a className="offer-action" href="/products/basic">Explore Admin Portal <span>→</span></a>
              <img src="/illustrations/people.svg" alt="Admin Portal Command Center" loading="lazy"/>
            </article>
            <article className="offer-card offer-chat">
              <span className="offer-tag">PORTAL 02 • FACULTY COCKPIT</span>
              <h3>Teacher Workspace<br/>& AI Exam Suite.</h3>
              <p>Mark 35 students in 15 seconds, generate Bloom-calibrated exam papers, assign digital diary, and manage student grading.</p>
              <a className="offer-action" href="/products/desktop">Explore Teacher Cockpit <span>→</span></a>
              <img src="/illustrations/classroom.svg" alt="Teacher Workspace and AI Exam Suite" loading="lazy"/>
            </article>
            <article className="offer-card offer-reports">
              <span className="offer-tag">PORTAL 03 • LEARNER EXPERIENCE</span>
              <h3>Student Learning<br/>& Skills Hub.</h3>
              <p>Video courses, lesson attachments, homework submission, timetable countdowns, Islamic studies, and STEAM portfolio badges.</p>
              <a className="offer-action" href="/products/lms">Explore Student Hub <span>→</span></a>
              <img src="/illustrations/reports.svg" alt="Student Learning and Skills Hub" loading="lazy"/>
            </article>
            <article className="offer-card offer-sms">
              <span className="offer-tag">PORTAL 04 • FAMILY COMPANION</span>
              <h3>Parent Portal &<br/>WhatsApp Alerts.</h3>
              <p>Instant school gate entry alerts, daily homework diary with teacher remarks, PTM schedule bookings, and direct teacher line.</p>
              <a className="offer-action" href="/products/mobile-apps">Explore Parent Portal <span>→</span></a>
              <img src="/illustrations/messages.svg" alt="Parent Portal and WhatsApp Alerts" loading="lazy"/>
            </article>
            <article className="offer-card offer-live">
              <span className="offer-tag">CORE ENGINE • AI & VALUES</span>
              <h3>Smart AI Exams &<br/>Ayah-Level Tarbiyah.</h3>
              <p>Advanced AI assessment engine paired with Quranic Hifz tracker, Tajweed milestones, and moral Akhlaq logs.</p>
              <a className="offer-action" href="/products/pro">Explore AI Assessments <span>→</span></a>
              <img src="/illustrations/chat.svg" alt="AI Exams and Tarbiyah Engine" loading="lazy"/>
            </article>
          </div>
        </section>

<PageDivider label="Modules" icon="▦" />

        {/* 14+ Integrated Modules */}
        <section id="features" className="features-section section-shell">
          <div className="section-heading">
            <span className="section-kicker">ALL-IN-ONE CAMPUS ARCHITECTURE</span>
            <h2>14+ Modules built for <span>institutional growth.</span></h2>
            <p>Everything your campus needs from day-to-day attendance to advanced AI examinations and Tarbiyah tracking.</p>
          </div>
          <div className="feature-grid">
            {features.map(([icon, title, desc], i) => (
              <article className="feature-card" key={title}>
                <span className={`feature-icon feature-${i % 4}`}>{icon}</span>
                <h3>{title}</h3>
                <p>{desc}</p>
                <a href="/features" aria-label={`Learn about ${title}`}>↗</a>
              </article>
            ))}
          </div>
          <a className="button button-outline" href="/features">Explore all 14+ modules in detail <span>→</span></a>
        </section>

<PageDivider label="Testimonials" icon="“" />

        {/* Testimonials */}
        <section className="quote-section">
          <div className="quote-inner section-shell">
            <div className="quote-decoration">“</div>
            <div className="quote-content">
              <span className="section-kicker">VOICES FROM THE CLASSROOM</span>
              <h2>Trusted by forward-thinking <span>school leaders.</span></h2>
              <div className="review-card" id="reviews">
                <div className="review-stars">★★★★★</div>
                <blockquote>{reviews[activeReview][0]}</blockquote>
                <div className="review-person">
                  <span className={`review-avatar review-${activeReview}`}>
                    {reviews[activeReview][1].slice(0, 1)}
                  </span>
                  <div>
                    <b>{reviews[activeReview][1]}</b>
                    <small>{reviews[activeReview][2]}</small>
                  </div>
                  <div className="review-controls">
                    <button aria-label="Previous review" onClick={() => setActiveReview((activeReview + reviews.length - 1) % reviews.length)}>←</button>
                    <button aria-label="Next review" onClick={() => setActiveReview((activeReview + 1) % reviews.length)}>→</button>
                  </div>
                </div>
              </div>
            </div>
            <div className="quote-side-art">
              <div className="testimonial-blob">
                <span>“</span>
                <b>Smarter campuses<br/>start with EduCore.</b>
                <i>✳</i>
              </div>
              <div className="side-spark">✦</div>
              <div className="side-flower">✽</div>
            </div>
          </div>
        </section>

<PageDivider label="FAQs" icon="?" />

        {/* FAQs */}
        <section className="faq-section section-shell">
          <div className="section-heading">
            <span className="section-kicker">FREQUENTLY ASKED QUESTIONS</span>
            <h2>Everything you need to <span>know.</span></h2>
            <p>Got questions about NovuLabs EduCore? Here are the answers to the most common queries.</p>
          </div>
          <div className="faq-list">
            {faqs.map(([question, answer], i) => (
              <article className={`faq-item ${faqOpen === i ? 'faq-active' : ''}`} key={question}>
                <button aria-expanded={faqOpen === i} onClick={() => setFaqOpen(faqOpen === i ? -1 : i)}>
                  <span>{question}</span>
                  <i>{faqOpen === i ? '−' : '+'}</i>
                </button>
                {faqOpen === i && <p>{answer}</p>}
              </article>
            ))}
          </div>
        </section>

<PageDivider label="Get Started" icon="→" />

        {/* CTA Banner */}
        <section id="get-started" className="cta-section section-shell">
          <div className="cta-card">
            <div className="cta-decoration cta-dots"/>
            <div className="cta-decoration cta-star">✳</div>
            <span className="section-kicker">MODERNIZE YOUR SCHOOL TODAY</span>
            <h2>Ready to transform your<br/>campus with <span>NovuLabs EduCore?</span></h2>
            <p>Empower your administration, inspire teachers, engage students, and give parents total peace of mind.</p>
            <a className="button button-light" href="/demo">Schedule a Live Campus Demo <span>→</span></a>
            <small>Fast 48-Hour Onboarding • Free Excel Data Migration • 24/7 Support</small>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  )
}

const WHATSAPP_NUMBER = '923268292154' // country code + number, no "+" or spaces

function WhatsAppButton() {
  return (
    <a
      className="whatsapp-float"
      href={`https://wa.me/${WHATSAPP_NUMBER}?text=${encodeURIComponent('Hello, I would like to know more about NovuLabs EduCore.')}`}
      target="_blank"
      rel="noopener noreferrer"
      aria-label="Chat with us on WhatsApp"
    >
      <span className="whatsapp-label">WhatsApp</span>
      <span className="whatsapp-icon">
        <svg viewBox="0 0 24 24" width="26" height="26" fill="currentColor" aria-hidden="true">
          <path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2.05 22l5.25-1.38a9.9 9.9 0 0 0 4.74 1.21h.01c5.46 0 9.91-4.45 9.91-9.91 0-2.65-1.03-5.14-2.9-7.01A9.82 9.82 0 0 0 12.04 2Zm0 18.15h-.01a8.2 8.2 0 0 1-4.19-1.15l-.3-.18-3.12.82.83-3.04-.2-.31a8.2 8.2 0 0 1-1.26-4.38c0-4.54 3.7-8.23 8.25-8.23 2.2 0 4.27.86 5.82 2.42a8.18 8.18 0 0 1 2.41 5.82c0 4.54-3.7 8.23-8.23 8.23Zm4.52-6.16c-.25-.12-1.47-.72-1.69-.81-.23-.08-.39-.12-.56.12-.17.25-.64.81-.78.97-.14.17-.29.19-.54.06-.25-.12-1.05-.39-2-1.23-.74-.66-1.23-1.47-1.38-1.72-.14-.25-.02-.38.11-.51.11-.11.25-.29.37-.43.12-.14.17-.25.25-.41.08-.17.04-.31-.02-.43-.06-.12-.56-1.34-.76-1.84-.2-.48-.4-.42-.56-.42h-.48c-.17 0-.43.06-.66.31-.23.25-.87.85-.87 2.07 0 1.22.89 2.4 1.01 2.56.12.17 1.75 2.67 4.23 3.74.59.26 1.05.41 1.41.52.59.19 1.13.16 1.56.1.48-.07 1.47-.6 1.67-1.18.21-.58.21-1.07.14-1.18-.06-.1-.23-.16-.48-.29Z"/>
        </svg>
      </span>
    </a>
  )
}

function App() {
  const path = window.location.pathname.replace(/\/$/, '') || '/'
  return (
    <>
      {path === '/' ? <HomePage/> : <LocalPage path={path}/>}
      <WhatsAppButton />
    </>
  )
}

export default App
