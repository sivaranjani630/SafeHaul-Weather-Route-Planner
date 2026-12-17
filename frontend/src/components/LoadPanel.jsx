import { ROUTE_COLORS, levelColor, num } from '../util'

export default function LoadPanel({ matrix, routes }) {
  return (
    <div className="stack">
      <p className="muted">
        The assessment rules change at 30,000 lb and 40,000 lb. This shows whether a lighter or heavier load would change
        the best route for the same departure.
      </p>
      <div className="table-wrap">
        <table className="matrix">
          <thead>
            <tr>
              <th>Load</th>
              {routes.map((r) => (
                <th key={r.id} style={{ color: ROUTE_COLORS[r.id] }}>Route {r.id}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.map((band) => (
              <tr key={band.label} className={band.is_current ? 'current' : ''}>
                <th scope="row">
                  {band.label}
                  {band.is_current && <small> (your load)</small>}
                </th>
                {routes.map((r) => {
                  const m = band.routes[r.id]
                  const best = band.recommended === r.id
                  return (
                    <td key={r.id} className={best ? 'best' : ''}>
                      <strong style={{ color: m.severe_miles > 0 ? levelColor(3) : undefined }}>{num(m.severe_miles)} mi</strong>
                      <small>severe</small>
                      <small>{num(m.high_miles)} mi high</small>
                      {best && <em>best</em>}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {new Set(matrix.map((b) => b.recommended)).size > 1 && (
        <div className="notice">The best route changes with load weight on this trip. Double-check the load you entered.</div>
      )}
    </div>
  )
}
