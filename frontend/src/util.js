export const LEVELS = [
  { name: 'Low', color: '#2f9e44' },
  { name: 'Moderate', color: '#e8b800' },
  { name: 'High', color: '#f08c00' },
  { name: 'Severe', color: '#e03131' },
  { name: 'No Travel', color: '#7b2cbf' },
]
export const UNKNOWN_COLOR = '#8b97a3'
export const ROUTE_COLORS = { A: '#0b4f8a', B: '#7a3e9d', C: '#b85c00' }

export const levelColor = (lv) => (lv == null || lv < 0 ? UNKNOWN_COLOR : LEVELS[lv].color)
export const levelName = (lv) => (lv == null || lv < 0 ? 'No data' : LEVELS[lv].name)

/** Level / weather of a checkpoint either at the truck's ETA or in the forecast snapshot at +hour. */
export const cpLevel = (cp, mode, hour) => (mode === 'eta' ? cp.level : cp.hl[hour] ?? -1)
export const cpWeather = (cp, mode, hour) =>
  mode === 'eta'
    ? { wind: cp.wind, rain: cp.rain, snow: cp.snow }
    : { wind: cp.hw[hour], rain: cp.hr[hour], snow: cp.hs[hour] }

export const fmtTime = (iso) =>
  new Date(iso).toLocaleString([], { weekday: 'short', hour: 'numeric', minute: '2-digit' })
export const fmtDay = (iso) =>
  new Date(iso).toLocaleString([], { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
export const fmtDuration = (min) => `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, '0')} m`
export const num = (v, d = 0) => (v == null ? '–' : Number(v).toFixed(d))

export function toLocalInput(date) {
  const p = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}T${p(date.getHours())}:${p(date.getMinutes())}`
}

export function defaultDeparture() {
  const d = new Date(Date.now() + 2 * 3600e3)
  d.setMinutes(0, 0, 0)
  return toLocalInput(d)
}

export function buildBrief(result, route) {
  const m = route.metrics
  const lines = [
    'SAFEHAUL DRIVER BRIEF',
    `${route.label} via ${route.via}: ${route.distance_mi} mi, ${fmtDuration(route.duration_min)}, ETA ${fmtDay(route.eta)}`,
    `Load ${result.meta.load_lb.toLocaleString()} lb, departing ${fmtDay(result.meta.departure)}`,
    `Severe-or-worse ${m.severe_miles} mi, High ${m.high_miles} mi, average risk ${num(m.avg_risk, 2)}, forecast coverage ${m.coverage_pct}%`,
  ]
  if (m.load_penalty_miles > 0) lines.push(`${m.load_penalty_miles} mi are rated worse only because of your load weight.`)
  if (route.hotspot)
    lines.push(`Worst stretch: miles ${route.hotspot.start_mile} to ${route.hotspot.end_mile}, ${route.hotspot.level_name} (${route.hotspot.cause}).`)
  lines.push(route.explanation)
  return lines.join('\n')
}
