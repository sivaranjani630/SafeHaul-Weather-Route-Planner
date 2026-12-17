const BASE = import.meta.env.VITE_API_URL || ''

async function request(path, options) {
  let res
  try {
    res = await fetch(`${BASE}${path}`, options)
  } catch {
    throw new Error('Cannot reach the SafeHaul server. Check your connection and try again.')
  }
  let body = null
  try {
    body = await res.json()
  } catch {
    /* non-JSON error page */
  }
  if (!res.ok) {
    const fieldErrors = body?.errors ? Object.values(body.errors).flat().map(String).join(' ') : ''
    throw new Error(body?.detail ? `${body.detail} ${fieldErrors}`.trim() : `Request failed (HTTP ${res.status}).`)
  }
  return body
}

export const planTrip = (payload) =>
  request('/api/plan/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })

export const geocode = (q) => request(`/api/geocode/?q=${encodeURIComponent(q)}`)
