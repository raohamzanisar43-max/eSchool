import { useState } from 'react'
import { API_BASE, APP_URL } from './config.js'

export function Brand({ footer = false }) {
  return (
    <a className={`brand ${footer ? 'brand-footer' : ''}`} href="/" aria-label="NovuLabs EduCore home">
      <img src="/logo.png" alt="NovuLabs EduCore Logo" className="brand-logo" />
      <span>NovuLabs <span className="brand-accent">EduCore<span className="brand-dot">.</span></span></span>
    </a>
  )
}

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [user, setUser] = useState(() => {
    try {
      const stored = localStorage.getItem('educore_user')
      return stored ? JSON.parse(stored) : null
    } catch {
      return null
    }
  })

  const handleLogout = async () => {
    try {
      await fetch(`${API_BASE}/api/auth/logout/`, { method: 'POST', credentials: 'include' })
    } catch (e) {
      console.warn('Logout warning:', e)
    }
    localStorage.removeItem('educore_user')
    setUser(null)
    window.location.href = '/'
  }

  return (
    <header className="site-header">
      <div className="nav-shell">
        <Brand />
        <button
          className="mobile-menu"
          aria-label="Toggle navigation"
          onClick={() => setMenuOpen(!menuOpen)}
        >
          {menuOpen ? '×' : '☰'}
        </button>
        <nav className={menuOpen ? 'nav-open' : ''}>
          <div className="nav-dropdown">
            <a href="/products/basic">Portals <span className="chevron">⌄</span></a>
            <div className="nav-popover">
              <b>Dedicated Workspaces</b>
              <a href="/products/basic">Admin Portal <em>Campus HQ</em></a>
              <a href="/products/desktop">Teacher Portal <em>Cockpit</em></a>
              <a href="/products/lms">Student Hub <em>LMS & Skills</em></a>
              <a href="/products/mobile-apps">Parent Companion <em>Mobile & Web</em></a>
              <b>Intelligence & Modules</b>
              <a href="/products/pro">AI Exam Generator <em className="paid">Smart</em></a>
              <a href="/products/integrations">Face Attendance & QR <em className="paid">Hardware</em></a>
              <a href="/products/cloud-services">Cloud & SLA <em className="paid">99.95%</em></a>
            </div>
          </div>
          <div className="nav-dropdown">
            <a href="/features">Platform <span className="chevron">⌄</span></a>
            <div className="nav-popover nav-popover-small">
              <a href="/features">All 14+ Modules</a>
              <a href="/pricing">SaaS Plans</a>
              <a href="/about">About NovuLabs</a>
              <a href="/blog">Campus Insights</a>
            </div>
          </div>
          <a href="/features">Modules</a>
          <a href="/pricing">Pricing</a>
          <div className="nav-dropdown">
            <a href="/help">Support <span className="chevron">⌄</span></a>
            <div className="nav-popover nav-popover-small">
              <a href="/help">Knowledge Base</a>
              <a href="/tutorials">Video Walkthroughs</a>
              <a href="/contact">Schedule Campus Demo</a>
            </div>
          </div>
          {user ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <a className="login-link" href={APP_URL} title={`Logged in as ${user.username} (${user.role})`}>
                👤 {user.full_name || user.username} <span style={{ fontSize: '11px', background: '#E0F2FE', color: '#0369A1', padding: '2px 6px', borderRadius: '4px', fontWeight: 600 }}>{user.role}</span>
              </a>
              <button
                type="button"
                onClick={handleLogout}
                style={{ background: 'none', border: '1px solid #CBD5E1', borderRadius: '6px', padding: '4px 8px', fontSize: '12px', color: '#64748B', cursor: 'pointer' }}
              >
                Sign Out
              </button>
            </div>
          ) : (
            <>
              <a className="login-link" href="/login">Portal Login</a>
              <a className="button button-nav" href="/signup">Start Free Trial <span>→</span></a>
            </>
          )}
        </nav>
      </div>
    </header>
  )
}
