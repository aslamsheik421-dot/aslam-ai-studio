import { useCallback, useEffect, useState } from 'react'
import { Film, History as Clock, ImageIcon, Info, LayoutDashboard, Settings as Cog, Type } from 'lucide-react'
import { api } from './api'
import Generate from './Generate'
import { About, Dashboard, History, Home, MyVideos, Settings } from './pages'
import { Logo, Notice } from './ui'

const nav = [['dashboard', 'Dashboard', LayoutDashboard], ['text', 'Text to Video', Type], ['image', 'Image to Video', ImageIcon],
  ['videos', 'My Videos', Film], ['history', 'History', Clock], ['settings', 'Settings', Cog], ['about', 'About', Info]]
const current = () => location.hash.replace(/^#\/?/, '')

function SignIn({ setupNeeded, done }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault()
    try {
      await api('/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password }) })
      done()
    } catch (e) { setError(e.message) }
  }
  return (
    <main className="grid min-h-screen place-items-center p-4">
      <form onSubmit={submit} className="glass enter w-full max-w-sm space-y-4">
        <Logo />
        <p className="text-violet-200/70">Create. Imagine. Generate.</p>
        {setupNeeded ? <Notice>Sign-in is not set up. The owner must add APP_PASSWORD (10 or more characters) in Render.</Notice> : (
          <>
            <label className="block text-sm font-semibold">Access code
              <input className="field mt-2" type="password" required autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} />
            </label>
            <button className="btn w-full">Enter studio</button>
          </>
        )}
        {error && <Notice>{error}</Notice>}
      </form>
    </main>
  )
}

export default function App() {
  const [session, setSession] = useState(null)
  const [failed, setFailed] = useState('')
  const check = useCallback(() => api('/session').then(s => { setSession(s); setFailed('') }).catch(e => setFailed(e.message)), [])
  useEffect(() => {
    check()
    addEventListener('studio-signed-out', check)
    return () => removeEventListener('studio-signed-out', check)
  }, [check])
  if (!session) return <main className="space-y-3 p-6">{failed ? <><Notice>{failed}</Notice><button className="ghost" onClick={check}>Try again</button></> : <p>Starting the studio…</p>}</main>
  if (!session.signed_in) return <SignIn setupNeeded={session.setup_needed} done={check} />
  return <Studio />
}

function Studio() {
  const [page, setPage] = useState(current)
  const [jobs, setJobs] = useState([])
  const [options, setOptions] = useState(null)
  const [error, setError] = useState('')

  const refresh = useCallback(() => api('/jobs').then(j => { setJobs(j); setError('') }).catch(e => setError(e.message)), [])
  const reload = useCallback(() => api('/options').then(setOptions).catch(e => setError(e.message)), [])
  const busy = jobs.some(j => j.status === 'queued' || j.status === 'running')

  useEffect(() => {
    const change = () => { setPage(current()); window.scrollTo(0, 0) }
    addEventListener('hashchange', change)
    return () => removeEventListener('hashchange', change)
  }, [])
  useEffect(() => { refresh(); reload() }, [refresh, reload])
  useEffect(() => { // check often only while a job is running
    if (!busy) return
    const timer = setInterval(refresh, 3000)
    return () => clearInterval(timer)
  }, [busy, refresh])

  async function remove(id) {
    if (!window.confirm('Delete this item permanently?')) return
    try { await api('/jobs/' + id, { method: 'DELETE' }); refresh() } catch (e) { setError(e.message) }
  }

  const shared = { jobs, options, refresh, reload, remove }
  const view = {
    '': <Home />, dashboard: <Dashboard {...shared} />, text: <Generate key="text" mode="text" {...shared} />,
    image: <Generate key="image" mode="image" {...shared} />, videos: <MyVideos {...shared} />,
    history: <History {...shared} />, settings: <Settings {...shared} />, about: <About />,
  }[page] || <Home />

  return (
    <div className="md:flex">
      <aside className="flex shrink-0 flex-col gap-4 border-white/10 bg-black/30 p-4 md:sticky md:top-0 md:h-screen md:w-60 md:border-r">
        <Logo />
        <nav className="flex gap-1 overflow-x-auto md:flex-col">
          {nav.map(([id, name, Icon]) => (
            <a key={id} href={'#/' + id} aria-current={page === id ? 'page' : undefined}
              className={'flex shrink-0 items-center gap-3 rounded-xl px-3 py-2 text-sm transition hover:bg-white/10 ' + (page === id ? 'bg-violet-600/30' : '')}>
              <Icon size={18} />{name}
            </a>
          ))}
        </nav>
      </aside>
      <main className="enter min-w-0 flex-1 space-y-6 p-4 md:p-8" key={page}>
        {error && <Notice>{error}</Notice>}
        {view}
      </main>
    </div>
  )
}
