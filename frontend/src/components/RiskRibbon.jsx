import { LEVELS, UNKNOWN_COLOR } from '../util'

/** Stacked bar: how many of the route's miles fall in each risk level. */
export default function RiskRibbon({ metrics, total }) {
  const parts = metrics.level_miles.map((m, i) => ({ m, color: LEVELS[i].color, name: LEVELS[i].name }))
  parts.push({ m: metrics.unknown_miles, color: UNKNOWN_COLOR, name: 'No data' })
  return (
    <div className="ribbon" role="img" aria-label={parts.filter((p) => p.m > 0).map((p) => `${p.name} ${Math.round(p.m)} miles`).join(', ')}>
      {parts
        .filter((p) => p.m > 0)
        .map((p) => (
          <span key={p.name} title={`${p.name}: ${Math.round(p.m)} mi`} style={{ width: `${(p.m / total) * 100}%`, background: p.color }} />
        ))}
    </div>
  )
}
