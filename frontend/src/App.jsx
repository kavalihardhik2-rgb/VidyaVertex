import { useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useApp } from './context/AppContext'
import Home from './pages/Home'

import TeacherDashboard from './pages/TeacherDashboard'
import StudentDashboard from './pages/StudentDashboard'
import Translate from './pages/Translate'
import Lesson from './pages/Lesson'
import Worksheet from './pages/Worksheet'
import Quiz from './pages/Quiz'
import Flashcards from './pages/Flashcards'
import Assistant from './pages/Assistant'
import Summarizer from './pages/Summarizer'
import Saved from './pages/Saved'
import SavedItem from './pages/SavedItem'
import Settings from './pages/Settings'
import Explore3D from './pages/Explore3D'
import StemLab from './pages/StemLab'
import Simulations from './pages/Simulations'
import Village from './pages/Village'
import VillageSims from './pages/VillageSims'
import ChemLab from './pages/ChemLab'
import Account from './pages/Account'
import Status from './pages/Status'
import MyClasses from './pages/MyClasses'
import LiveTalk from './pages/LiveTalk'
import ReviewQueue from './pages/ReviewQueue'
import MyMaterials from './pages/MyMaterials'
import GlossaryReview from './pages/GlossaryReview'
import ModelGenerator, { GeneratedModel } from './pages/ModelGenerator'
import { useAuth } from './context/AuthContext'
import { RouteIcon } from './components/icons'

// Who sees a menu item. Hiding items keeps each dashboard focused; the server still checks every protected request.
// hideFor: roles that do not see it. only: roles that see it (logged in). Guests see what they always saw.
const NAV = [
  { title: null, items: [{ to: '/', label: 'Home', icon: '⌂', end: true }] },
  { title: 'Teach', items: [
    { to: '/teacher', label: 'Teacher dashboard', icon: '▦', hideFor: ['student'] },
    { to: '/classes', label: 'My classes', icon: '👥', hideFor: ['student'] },
    { to: '/review', label: 'Review content', icon: '✔', only: ['teacher'] },
    { to: '/glossary', label: 'Science glossary', icon: 'Aa', only: ['teacher'] },
    { to: '/lesson', label: 'Lesson generator', icon: '✎', hideFor: ['student'] },
    { to: '/worksheet', label: 'Worksheet generator', icon: '☰', hideFor: ['student'] },
  ] },
  { title: 'Learn', items: [
    { to: '/student', label: 'Student dashboard', icon: '◉', hideFor: ['teacher'] },
    { to: '/assistant', label: 'Learning assistant', icon: '💬' },
    { to: '/quiz', label: 'Quizzes', icon: '?' },
    { to: '/flashcards', label: 'Flashcards', icon: '▭' },
    { to: '/explore3d', label: '3D Explore', icon: '◈' },
    { to: '/model-generator', label: 'Generate 3D model', icon: '✦' },
  ] },
  { title: 'STEM Lab', items: [
    { to: '/stem', label: 'Science topics', icon: '⚛' },
    { to: '/sims', label: 'Simulations', icon: '∿' },
    { to: '/village', label: 'Science in my village', icon: '🌾' },
    { to: '/village-sims', label: 'Village simulations', icon: '🚲' },
    { to: '/chemlab', label: 'Chemistry and formulas', icon: '⚗' },
  ] },
  { title: 'Tools', items: [
    { to: '/translate', label: 'Translator', icon: 'अ' },
    { to: '/livetalk', label: 'LiveTalk', icon: '🎙' },
    { to: '/summarize', label: 'Summarizer', icon: '≡' },
  ] },
  { title: 'My space', items: [
    { to: '/materials', label: 'Class materials', icon: '▤', only: ['teacher', 'student'] },
    { to: '/saved', label: 'Saved materials', icon: '★' },
    { to: '/settings', label: 'Language settings', icon: '⚙' },
    { to: '/account', label: 'Login and account', icon: '👤' },
    { to: '/status', label: 'Service status', icon: '◉' },
  ] },
]

function visibleNav(role) {
  const shows = (it) => (it.only ? it.only.includes(role) : !(it.hideFor || []).includes(role))
  return NAV.map((g) => ({ ...g, items: g.items.filter(shows) })).filter((g) => g.items.length)
}

function Nav({ onNavigate }) {
  const { user } = useAuth()
  return (
    <nav aria-label="Main" className="space-y-5">
      {visibleNav(user?.role).map((g, gi) => (
        <div key={gi}>
          {g.title && <p className="mb-1 px-3 text-xs font-medium text-white/50">{g.title}</p>}
          <ul className="space-y-0.5">
            {g.items.map((it) => (
              <li key={it.to}>
                <NavLink
                  to={it.to}
                  end={it.end}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    `flex min-h-10 items-center gap-3 rounded-lg px-3 py-2 text-[15px] font-medium ${isActive ? 'bg-white text-ink-900' : 'text-white/85 hover:bg-white/10'}`
                  }
                >
                  <span className="flex w-5 justify-center opacity-80"><RouteIcon to={it.to} /></span>
                  {it.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  )
}

// The platform is one backend; AI features share its provider configuration.
function ServiceBanner({ services, health }) {
  const problems = []
  if (services.education === 'down') problems.push('The Vidya Vertex backend is not reachable. Start the unified server on port 8000.')
  else if (services.translation === 'down') problems.push('The translation module is not reachable in the unified backend.')
  else if (health && !health.ai?.configured) problems.push('No AI provider is configured. AI translation and learning generation are unavailable; STEM Lab and 3D still work.')
  if (!problems.length) return null
  return (
    <div role="status" className="no-print space-y-0.5 bg-ink-100 px-4 py-2 text-center text-sm text-ink-900">
      {problems.map((p) => <p key={p}>{p} <NavLink to="/status" className="font-semibold underline">Service status</NavLink></p>)}
    </div>
  )
}

function UserBadge() {
  const { user } = useAuth()
  return (
    <NavLink to="/account" className="mt-2 block rounded-lg bg-white/10 px-3 py-2 text-sm text-white hover:bg-white/20">
      {user ? `${user.name} · ${user.role === 'teacher' ? 'Teacher' : 'Student'}` : 'Log in / Sign up'}
    </NavLink>
  )
}

function Brand() {
  return (
    <div className="flex items-center gap-2">
      <img src="/icon.svg" alt="" className="h-9 w-9" />
      <div className="leading-tight">
        <p className="font-display text-xl font-semibold text-white">Vidya Vertex</p>
        <p className="text-[11px] text-white/60">Bridging languages, empowering learning</p>
      </div>
    </div>
  )
}

export default function App() {
  const { online, health, services } = useApp()
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()
  useEffect(() => {
    setMenuOpen(false)
    document.getElementById('main')?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [location.pathname])

  return (
    <div className="min-h-screen lg:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:p-2">Skip to content</a>
      <aside className="no-print hidden w-64 shrink-0 bg-ink-900 p-4 lg:block">
        <div className="sticky top-4 space-y-6">
          <div>
            <Brand />
            <UserBadge />
          </div>
          <Nav />
        </div>
      </aside>
      <div className="no-print flex items-center justify-between bg-ink-900 p-3 lg:hidden">
        <Brand />
        <button
          className="rounded-lg px-3 py-2 font-semibold text-white hover:bg-white/10"
          aria-expanded={menuOpen}
          aria-controls="mobile-nav"
          onClick={() => setMenuOpen((o) => !o)}
        >
          {menuOpen ? 'Close' : 'Menu'}
        </button>
      </div>
      {menuOpen && (
        <div id="mobile-nav" className="no-print bg-ink-900 px-3 pb-4 lg:hidden">
          <Nav onNavigate={() => setMenuOpen(false)} />
        </div>
      )}
      <div className="min-w-0 flex-1">
        {!online && (
          <div role="status" className="no-print bg-marigold-400 px-4 py-2 text-center text-sm font-semibold text-ink-950">
            You are offline. Saved materials are available; AI generation and translation need a connection.
          </div>
        )}
        {online && <ServiceBanner services={services} health={health} />}
        <main id="main" tabIndex={-1} className="mx-auto max-w-6xl px-4 py-6 outline-none sm:px-6 lg:py-10">
                      <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/teacher" element={<TeacherDashboard />} />
              <Route path="/student" element={<StudentDashboard />} />
              <Route path="/translate" element={<Translate />} />
              <Route path="/livetalk" element={<LiveTalk />} />
              <Route path="/lesson" element={<Lesson />} />
              <Route path="/worksheet" element={<Worksheet />} />
              <Route path="/quiz" element={<Quiz />} />
              <Route path="/flashcards" element={<Flashcards />} />
              <Route path="/assistant" element={<Assistant />} />
              <Route path="/summarize" element={<Summarizer />} />
              <Route path="/saved" element={<Saved />} />
              <Route path="/saved/:id" element={<SavedItem />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/explore3d" element={<Explore3D />} />
              <Route path="/explore3d/:id" element={<Explore3D />} />
              <Route path="/explore3d/generated/:itemId" element={<GeneratedModel />} />
              <Route path="/model-generator" element={<ModelGenerator />} />
              <Route path="/stem" element={<StemLab />} />
              <Route path="/stem/:topicId" element={<StemLab />} />
              <Route path="/sims" element={<Simulations />} />
              <Route path="/sims/:simId" element={<Simulations />} />
              <Route path="/village" element={<Village />} />
              <Route path="/village-sims" element={<VillageSims />} />
              <Route path="/village-sims/:simId" element={<VillageSims />} />
              <Route path="/chemlab" element={<ChemLab />} />
              <Route path="/account" element={<Account />} />
              <Route path="/status" element={<Status />} />
              <Route path="/classes" element={<MyClasses />} />
              <Route path="/review" element={<ReviewQueue />} />
              <Route path="/materials" element={<MyMaterials />} />
              <Route path="/glossary" element={<GlossaryReview />} />
              <Route path="*" element={<p>Page not found.</p>} />
            </Routes>
        </main>
      </div>
    </div>
  )
}
