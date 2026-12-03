import { useState } from 'react'
import { ImageIcon, Type } from 'lucide-react'
import { api, defaults } from './api'
import { JobCard, Notice, Title } from './ui'

const Cards = () => (
  <div className="grid gap-4 sm:grid-cols-2">
    {[['#/text', Type, 'Text to Video', 'Turn a written scene into a video.'], ['#/image', ImageIcon, 'Image to Video', 'Bring a photo or drawing to life.']].map(([href, Icon, name, text]) => (
      <a key={href} href={href} className="glass transition hover:-translate-y-1 hover:border-violet-400/60">
        <Icon className="mb-4 text-violet-400" size={32} /><h2 className="text-xl font-bold">{name}</h2><p className="text-violet-200/70">{text}</p>
      </a>
    ))}
  </div>
)

const Empty = () => <p className="glass text-violet-200/60">No videos yet. Make your first one from Text to Video or Image to Video.</p>

export const Home = () => (
  <div className="space-y-10 py-8">
    <div>
      <h1 className="text-5xl font-extrabold sm:text-7xl">Create. <span className="bg-linear-to-r from-violet-400 to-blue-400 bg-clip-text text-transparent">Imagine.</span> Generate.</h1>
      <p className="mt-4 max-w-xl text-lg text-violet-200/70">AI videos from text or images, with voice-over and MP4 download. No payments or credits. Free cloud GPUs have daily limits.</p>
      <a href="#/dashboard" className="btn mt-6">Open dashboard</a>
    </div>
    <Cards />
  </div>
)

export function Dashboard({ jobs, options }) {
  const active = jobs.filter(j => j.status === 'queued' || j.status === 'running')
  const p = options?.provider
  return (
    <>
      <Title sub="What would you like to make today?">Welcome to your studio</Title>
      <Cards />
      <section className="glass"><h2 className="mb-1 font-bold">Generation status</h2>
        <p className="text-sm">{active.length ? `${active.length} video(s) in progress.` : 'Nothing is being generated.'}</p>
        {p && <p className="text-sm text-violet-200/60">{p.name}: {p.message}</p>}
      </section>
      <h2 className="text-xl font-bold">Recent videos</h2>
      {jobs.length ? <div className="grid items-start gap-4 lg:grid-cols-2">{jobs.slice(0, 4).map(j => <JobCard key={j.id} job={j} />)}</div> : <Empty />}
    </>
  )
}

const kept = options => options?.public
  ? `Download your videos. This server deletes them within ${options.retention_hours} hours, and sooner if it restarts or sleeps.` : ''

export function MyVideos({ jobs, remove, options }) {
  const done = jobs.filter(j => j.status === 'done')
  return (
    <>
      <Title sub="Your finished videos.">My Videos</Title>
      {options?.public && <Notice>{kept(options)}</Notice>}
      {done.length ? <div className="grid items-start gap-4 lg:grid-cols-2">{done.map(j => <JobCard key={j.id} job={j} onDelete={remove} />)}</div> : <Empty />}
    </>
  )
}

export function History({ jobs, remove, options }) {
  return (
    <>
      <Title sub="Your requests, including failed ones.">History</Title>
      {options?.public && <Notice>{kept(options)}</Notice>}
      {jobs.length ? (
        <div className="glass overflow-x-auto">
          <table className="w-full min-w-lg text-left text-sm">
            <thead><tr className="text-violet-300"><th className="p-2">When</th><th>Prompt</th><th>Settings</th><th>Status</th><th></th></tr></thead>
            <tbody>{jobs.map(j => (
              <tr key={j.id} className="border-t border-white/10 align-top">
                <td className="p-2">{new Date(j.created * 1000).toLocaleString()}</td>
                <td className="max-w-56 break-words p-2">{j.prompt}</td>
                <td className="p-2">{j.duration}s · {j.quality} · {j.aspect}</td>
                <td className="p-2" title={j.error || ''}>{j.status}</td>
                <td className="p-2">{!['queued', 'running'].includes(j.status) && <button className="ghost" onClick={() => remove(j.id)}>Delete</button>}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      ) : <Empty />}
    </>
  )
}

export function Settings({ options, reload }) {
  const [token, setToken] = useState('')
  const [message, setMessage] = useState('')
  const [prefs, setPrefs] = useState(defaults)
  const p = options?.provider
  const [checks, setChecks] = useState(null)
  const [checking, setChecking] = useState(false)

  async function checkProvider() {
    setChecking(true)
    try { setChecks(await api('/provider-check', { method: 'POST' })) }
    catch (e) { setChecks([{ label: 'Connection test', ok: false, message: e.message }]) }
    setChecking(false)
  }
  async function signOut() {
    await api('/logout', { method: 'POST' }).catch(() => {})
    dispatchEvent(new Event('studio-signed-out'))
  }

  async function save(value) {
    try {
      await api('/token', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: value }) })
      setToken(''); setMessage(value ? 'Token saved on this computer.' : 'Token removed.'); reload()
    } catch (e) { setMessage(e.message) }
  }
  function pref(key, value) {
    const next = { ...prefs, [key]: value }
    setPrefs(next)
    try { localStorage.setItem('studio-defaults', JSON.stringify(next)) } catch { /* storage blocked */ }
  }
  return (
    <>
      <Title>Settings</Title>
      {options?.public ? (
        <section className="glass space-y-3 text-sm">
          <p>The site owner manages the video service key on the server. Your video list belongs to this sign-in, so download videos before signing out.</p>
          <button className="ghost" onClick={signOut}>Sign out</button>
        </section>
      ) : (
      <section className="glass space-y-3">
        <h2 className="font-bold">Free Hugging Face token</h2>
        <ol className="list-decimal pl-5 text-sm text-violet-200/80">
          <li>Create a free account at huggingface.co and verify your email.</li>
          <li>Open huggingface.co/settings/tokens and create a token of type <b>Read</b>.</li>
          <li>Paste it here. It stays in backend/.env and is not shown again.</li>
        </ol>
        <p className="text-sm">{options?.has_token ? 'A token is saved.' : 'No token saved.'}</p>
        <input className="field" type="password" autoComplete="off" placeholder="hf_..." value={token} onChange={e => setToken(e.target.value)} />
        <div className="flex gap-2"><button className="btn" disabled={!token} onClick={() => save(token)}>Save token</button>
          <button className="ghost" disabled={!options?.has_token} onClick={() => save('')}>Remove</button></div>
        {message && <p role="status" className="text-sm">{message}</p>}
      </section>
      )}
      {p && <section className="glass space-y-1 text-sm break-words"><h2 className="font-bold">Video provider</h2><p>{p.name}</p><p>Text model: {p.text_model}</p><p>Image model: {p.image_model}</p><p className="text-violet-200/60">{p.message}</p>
        <button className="ghost" disabled={checking} onClick={checkProvider}>{checking ? 'Checking…' : 'Check connection'}</button>
        {checks?.map(c => <p key={c.label} role="status">{c.ok ? '✅' : '❌'} {c.label}: {c.message}</p>)}
      </section>}
      <section className="glass space-y-3">
        <h2 className="font-bold">Default choices</h2>
        {[['duration', 'Duration', [5, 10, 15]], ['quality', 'Quality', ['720p', '1080p']], ['aspect', 'Aspect ratio', ['16:9', '9:16', '1:1']]].map(([key, label, values]) => (
          <label key={key} className="block text-sm">{label}
            <select className="field mt-1" value={prefs[key]} onChange={e => pref(key, key === 'duration' ? Number(e.target.value) : e.target.value)}>{values.map(v => <option key={v}>{v}</option>)}</select>
          </label>
        ))}
      </section>
      {!options && <Notice>The server is not responding.</Notice>}
    </>
  )
}

export const About = () => (
  <>
    <Title>About</Title>
    <div className="glass max-w-3xl space-y-3">
      <p>ASLAM AI STUDIO is a personal video studio. The website and FFmpeg processing run on this studio's server. The AI model runs on a cloud GPU.</p>
      <ul className="list-disc space-y-1 pl-5">
        <li>Video: Wan models in public Hugging Face Spaces. Free use has a daily GPU quota and the Spaces can change or go offline.</li>
        <li>Voice: edge-tts, a free library that uses Microsoft Edge's online speech service.</li>
        <li>Your prompts and uploaded images are sent to the video provider. Speech text is sent to Microsoft. Do not upload private material.</li>
        <li>If generation fails, you see the reason. No placeholder video is ever made.</li>
      </ul>
    </div>
  </>
)
