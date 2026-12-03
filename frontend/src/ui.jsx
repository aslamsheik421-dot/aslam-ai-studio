import { Clapperboard, Download, Loader2, Trash2, TriangleAlert } from 'lucide-react'

export const Logo = () => (
  <a href="#/" className="flex items-center gap-3">
    <span className="grid size-10 place-items-center rounded-xl bg-linear-to-br from-violet-500 to-blue-500"><Clapperboard size={22} /></span>
    <span className="font-extrabold tracking-wide">ASLAM <span className="text-violet-400">AI STUDIO</span></span>
  </a>
)

export const Title = ({ children, sub }) => (
  <header><h1 className="text-3xl font-bold">{children}</h1>{sub && <p className="mt-1 text-violet-200/70">{sub}</p>}</header>
)

export const Notice = ({ children }) => (
  <p role="alert" className="flex gap-2 rounded-xl border border-amber-400/30 bg-amber-400/10 p-3 text-sm text-amber-100">
    <TriangleAlert size={18} className="shrink-0" /><span className="min-w-0 break-words">{children}</span>
  </p>
)

export function JobCard({ job, onDelete }) {
  const busy = job.status === 'queued' || job.status === 'running'
  const url = `/api/jobs/${job.id}/video`
  return (
    <article className="glass enter space-y-3">
      <p className="line-clamp-2 font-semibold" title={job.prompt}>{job.prompt}</p>
      <p className="text-xs text-violet-200/60">
        {job.mode === 'image' ? 'Image to video' : 'Text to video'} · asked for {job.duration} s, {job.quality}, {job.aspect} · {new Date(job.created * 1000).toLocaleString()}
      </p>
      {busy && (
        <div aria-live="polite" className="space-y-2">
          <p className="flex items-center gap-2 text-sm"><Loader2 size={16} className="shrink-0 animate-spin" />{job.stage}</p>
          <progress className="h-2 w-full accent-violet-500" value={job.step} max={job.steps} />
          <p className="text-xs text-violet-200/60">{job.step} of {job.steps} steps finished</p>
        </div>
      )}
      {job.status === 'failed' && <Notice>{job.error}</Notice>}
      {job.status === 'done' && (
        <>
          <video className="max-h-96 w-full rounded-xl bg-black" src={url} controls preload="metadata" playsInline />
          <p className="text-sm tabular-nums">{job.actual_duration} s · {job.width}×{job.height} · {(job.size / 1048576).toFixed(2)} MB</p>
          {job.warnings.map(w => <Notice key={w}>{w}</Notice>)}
        </>
      )}
      <div className="flex gap-2">
        {job.status === 'done' && <a className="ghost" href={url + '?download=true'} download><Download size={16} />Download MP4</a>}
        {!busy && onDelete && <button className="ghost" onClick={() => onDelete(job.id)}><Trash2 size={16} />Delete</button>}
      </div>
    </article>
  )
}
