import { useEffect, useState } from 'react'
import { ImageUp, Sparkles } from 'lucide-react'
import { api, defaults } from './api'
import { JobCard, Notice, Title } from './ui'

function Choice({ label, value, set, options }) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-semibold">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map(([v, text]) => (
          <button type="button" key={v} aria-pressed={value === v} onClick={() => set(v)}
            className={'ghost ' + (value === v ? '!border-violet-400 bg-violet-500/25' : '')}>{text}</button>
        ))}
      </div>
    </fieldset>
  )
}

export default function Generate({ mode, options, jobs, refresh }) {
  const [form, setForm] = useState(() => ({ prompt: '', speech: '', voiceover: false, music: false, ...defaults() }))
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const [jobId, setJobId] = useState('')
  const set = key => value => setForm(f => ({ ...f, [key]: value }))

  useEffect(() => {
    if (!file) return setPreview('')
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function pick(chosen) {
    setError('')
    if (!chosen) return
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(chosen.type)) return setError('Choose a JPG, PNG or WEBP image.')
    if (chosen.size > 10 * 1048576) return setError('The image is larger than 10 MB.')
    setFile(chosen)
  }

  async function submit(event) {
    event.preventDefault()
    setError('')
    if (mode === 'image' && !file) return setError('Upload an image first.')
    const data = new FormData()
    data.append('mode', mode)
    Object.entries(form).forEach(([k, v]) => data.append(k, v))
    if (mode === 'image') data.append('image', file)
    setSending(true)
    try {
      const job = await api('/jobs', { method: 'POST', body: data })
      setJobId(job.id)
      await refresh()
    } catch (e) { setError(e.message) }
    setSending(false)
  }

  const job = jobs.find(j => j.id === jobId)
  return (
    <>
      <Title sub={mode === 'text' ? 'Describe a scene and the AI model renders it.' : 'Upload a picture and describe how it should move.'}>
        {mode === 'text' ? 'Text to Video' : 'Image to Video'}
      </Title>
      <div className="grid items-start gap-4 xl:grid-cols-2">
        <form onSubmit={submit} className="glass space-y-5">
          {mode === 'image' && (
            <label className="block cursor-pointer rounded-xl border border-dashed border-violet-400/40 p-4 text-center"
              onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); pick(e.dataTransfer.files[0]) }}>
              {preview ? <img src={preview} alt="Your upload" className="mx-auto max-h-64 rounded-lg" />
                : <span className="flex flex-col items-center gap-2 py-6"><ImageUp />Click or drop a JPG, PNG or WEBP (max 10 MB)</span>}
              <input type="file" className="sr-only" accept=".jpg,.jpeg,.png,.webp" onChange={e => pick(e.target.files[0])} />
              {file && <span className="mt-2 block break-all text-xs">{file.name}</span>}
            </label>
          )}
          <label className="block text-sm font-semibold">{mode === 'text' ? 'Prompt' : 'Animation prompt'}
            <textarea className="field mt-2 min-h-28 font-normal" required minLength={3} maxLength={800} value={form.prompt}
              placeholder={mode === 'text' ? 'A paper boat drifting down a rainy street, slow camera follow' : 'The hair moves gently in the wind, camera slowly zooms in'}
              onChange={e => set('prompt')(e.target.value)} />
          </label>
          <Choice label="Duration" value={form.duration} set={set('duration')} options={[[5, '5 seconds'], [10, '10 seconds'], [15, '15 seconds']]} />
          {form.duration > 5 && <p className="text-xs text-violet-200/70">The model makes about 5 s at a time, so this stitches {form.duration / 5} clips and uses {form.duration / 5}× the free quota.</p>}
          <Choice label="Quality" value={form.quality} set={set('quality')} options={[['720p', '720p HD'], ['1080p', '1080p Full HD']]} />
          <p className="text-xs text-violet-200/70">The default models render below 720p. FFmpeg upscales to your choice.</p>
          <Choice label="Aspect ratio" value={form.aspect} set={set('aspect')} options={[['9:16', '9:16 Reels / Shorts'], ['16:9', '16:9 YouTube'], ['1:1', '1:1 Square']]} />
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.voiceover} onChange={e => set('voiceover')(e.target.checked)} />Voice-over</label>
          {form.voiceover && (
            <div className="space-y-4">
              <label className="block text-sm font-semibold">Voice language
                <select className="field mt-2" value={form.language} onChange={e => set('language')(e.target.value)}>
                  {options?.languages.map(l => <option key={l.code} value={l.code}>{l.name}</option>)}
                </select>
              </label>
              <Choice label="Voice" value={form.voice_type} set={set('voice_type')} options={[['natural', 'Natural (default, female)'], ['female', 'Female'], ['male', 'Male']]} />
              <label className="block text-sm font-semibold">Speech text (write it in the chosen language)
                <textarea className="field mt-2 font-normal" required maxLength={600} value={form.speech} onChange={e => set('speech')(e.target.value)} />
              </label>
            </div>
          )}
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.music} onChange={e => set('music')(e.target.checked)} />Background music</label>
          {error && <Notice>{error}</Notice>}
          <button className="btn w-full" disabled={sending}><Sparkles size={18} />{sending ? 'Sending…' : 'Generate Video'}</button>
        </form>
        {job ? <JobCard job={job} /> : <div className="glass py-16 text-center text-violet-200/60">Your video and its progress will appear here.</div>}
      </div>
    </>
  )
}
