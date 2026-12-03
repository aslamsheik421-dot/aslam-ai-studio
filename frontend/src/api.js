export async function api(path, options) {
  let reply
  try {
    reply = await fetch('/api' + path, options)
  } catch {
    throw new Error('Cannot reach the studio server. Check your internet. A sleeping free server needs about a minute to wake.')
  }
  const body = await reply.json().catch(() => ({}))
  if (reply.status === 401 && path !== '/login') dispatchEvent(new Event('studio-signed-out'))
  if (!reply.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${reply.status}).`)
  return body
}

export const defaults = () => {
  const base = { duration: 5, quality: '720p', aspect: '16:9', language: 'en', voice_type: 'natural' }
  try { return { ...base, ...JSON.parse(localStorage.getItem('studio-defaults')) } } catch { return base }
}
