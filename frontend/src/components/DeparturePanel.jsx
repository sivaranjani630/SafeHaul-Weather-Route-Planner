import { useState } from 'react'
import { fmtDay, levelColor, num } from '../util'

function barColor(o) {
  if (o.status !== 'ok') return levelColor(4)
  if (o.metrics.severe_miles > 0) return levelColor(3)
  if (o.metrics.high_miles > 0) return levelColor(2)
  if (o.metrics.avg_risk > 0.3) return levelColor(1)
  return levelColor(0)
}

export default function DeparturePanel({ advisor, onApply, loading }) {
  const { options, recommendation: rec } = advisor
  const [picked, setPicked] = useState(rec.offset_h ?? 0)
  const scale = Math.max(1, ...options.map((o) => o.metrics.severe_miles * 3 + o.metrics.high_miles))
  const current = options.find((o) => o.offset_h === picked) || options[0]

  return (
    <div className="stack">
      <div className={`notice ${rec.kind === 'none' ? 'danger' : rec.kind === 'go' ? 'good' : ''}`}>{rec.text}</div>

      <div>
        <p className="lbl">Best route per departure time (next 24 h)</p>
        <div className="bars" role="group" aria-label="Departure options">
          {options.map((o) => {
            const score = o.metrics.severe_miles * 3 + o.metrics.high_miles
            return (
              <button
                key={o.offset_h}
                className={`bar ${o.offset_h === picked ? 'picked' : ''} ${o.offset_h === rec.offset_h ? 'best' : ''}`}
                onClick={() => setPicked(o.offset_h)}
                title={`Leave +${o.offset_h} h: Route ${o.route_id}, ${o.metrics.severe_miles} severe mi, ${o.metrics.high_miles} high mi`}
              >
                <i style={{ height: `${Math.max(8, (score / scale) * 100)}%`, background: barColor(o) }} />
                <span>{o.offset_h === 0 ? 'Now' : `+${o.offset_h}`}</span>
              </button>
            )
          })}
        </div>
        <p className="hint">Taller bar means more severe and high-risk miles. Purple means no safe option.</p>
      </div>

      <dl className="facts risk">
        <div><dt>Depart</dt><dd>{fmtDay(current.depart_at)}</dd></div>
        <div><dt>Best route</dt><dd>{current.route_id}</dd></div>
        <div><dt>Severe / High mi</dt><dd>{num(current.metrics.severe_miles)} / {num(current.metrics.high_miles)}</dd></div>
      </dl>

      <button className="primary" disabled={loading || picked === 0} onClick={() => onApply(current.depart_at)}>
        {picked === 0 ? 'This is your current departure' : 'Re-plan with this departure'}
      </button>
    </div>
  )
}
