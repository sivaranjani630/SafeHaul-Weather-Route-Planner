import { useState } from 'react'
import RiskRibbon from './RiskRibbon'
import { ROUTE_COLORS, buildBrief, fmtDuration, fmtTime, levelColor, num } from '../util'

export default function RouteCards({ result, selectedId, onSelect, onShowHotspot }) {
  const [copied, setCopied] = useState(false)
  const ordered = [...result.routes].sort((a, b) => a.rank - b.rank)
  const { meta } = result

  const copyBrief = async (route) => {
    try {
      await navigator.clipboard.writeText(buildBrief(result, route))
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      setCopied(false)
    }
  }

  return (
    <div className="stack">
      {meta.message && <div className="notice danger" role="alert">{meta.message}</div>}
      {meta.warnings.map((w) => (
        <div className="notice" key={w}>{w}</div>
      ))}

      {ordered.map((r) => {
        const active = r.id === selectedId
        const rec = r.verdict === 'Recommended'
        return (
          <article
            key={r.id}
            className={`card ${active ? 'active' : ''} ${r.unsuitable ? 'unsuitable' : ''}`}
            style={{ '--route': ROUTE_COLORS[r.id] }}
          >
            <div
              className="card-main"
              role="button"
              tabIndex={0}
              aria-pressed={active}
              onClick={() => onSelect(r.id)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  onSelect(r.id)
                }
              }}
            >
              <header>
                <span className="badge-route">{r.id}</span>
                <div className="grow">
                  <h3>{r.label}</h3>
                  <p className="via">via {r.via}</p>
                </div>
                <span className={`verdict ${rec ? 'good' : r.unsuitable ? 'bad' : ''}`}>{r.verdict}</span>
              </header>

              <dl className="facts">
                <div><dt>Drive time</dt><dd>{fmtDuration(r.duration_min)}</dd></div>
                <div><dt>Distance</dt><dd>{r.distance_mi} mi</dd></div>
                <div><dt>Arrive</dt><dd>{fmtTime(r.eta)}</dd></div>
              </dl>

              <RiskRibbon metrics={r.metrics} total={r.distance_mi} />

              <dl className="facts risk">
                <div><dt>Severe miles</dt><dd style={{ color: r.metrics.severe_miles > 0 ? levelColor(3) : undefined }}>{num(r.metrics.severe_miles)}</dd></div>
                <div><dt>High miles</dt><dd>{num(r.metrics.high_miles)}</dd></div>
                <div><dt>Avg risk</dt><dd>{num(r.metrics.avg_risk, 2)}<small> / 4</small></dd></div>
              </dl>

              <p className="explain">{r.explanation}</p>
              <p className="tags">
                <span className="tag">{r.fingerprint.label}</span>
                {r.metrics.load_penalty_miles > 0 && (
                  <span className="tag load">{num(r.metrics.load_penalty_miles)} mi rated worse by your load</span>
                )}
                {r.metrics.coverage_pct < 100 && <span className="tag warn">{r.metrics.coverage_pct}% forecast coverage</span>}
              </p>
            </div>

            <footer>
              {r.hotspot ? (
                <button className="link" onClick={() => onShowHotspot(r.id, r.hotspot.checkpoint_index)}>
                  Worst stretch: miles {r.hotspot.start_mile}–{r.hotspot.end_mile} ({r.hotspot.level_name}, {r.hotspot.cause}). Show on map
                </button>
              ) : (
                <span className="muted">No High-risk stretch on this route.</span>
              )}
              {active && (
                <button className="link" onClick={() => copyBrief(r)}>{copied ? 'Copied' : 'Copy driver brief'}</button>
              )}
            </footer>
          </article>
        )
      })}
    </div>
  )
}
