import { LEVELS, cpLevel, cpWeather, fmtDay, levelColor, levelName, num } from '../util'

function Hazard({ label, value, unit, level, digits }) {
  return (
    <div className="hazard">
      <span className="hz-name">{label}</span>
      <strong>{value == null ? '–' : `${Number(value).toFixed(digits)} ${unit}`}</strong>
      {level != null && <span className="pill" style={{ background: levelColor(level) }}>{levelName(level)}</span>}
    </div>
  )
}

export default function CheckpointPanel({ route, cpIndex, mode, hour, hourLabel, onPick }) {
  if (!route) return null
  const cp = route.checkpoints[cpIndex ?? -1]
  if (!cp) {
    return <p className="empty">Select a checkpoint dot on the map to see its forecast, arrival time and why it received its rating.</p>
  }
  const lv = cpLevel(cp, mode, hour)
  const w = cpWeather(cp, mode, hour)
  const levels = mode === 'eta' ? cp.levels : null
  const total = route.checkpoints.length

  return (
    <div className="stack">
      <div className="cp-head" style={{ borderColor: levelColor(lv) }}>
        <div>
          <h3>Mile {cp.mile} on {route.label}</h3>
          <p className="muted">{mode === 'eta' ? `Truck arrives ${fmtDay(cp.eta)}` : `Forecast snapshot, ${hourLabel}`}</p>
        </div>
        <span className="pill big" style={{ background: levelColor(lv) }}>{levelName(lv)}</span>
      </div>

      <div className="hazards">
        <Hazard label="Wind" value={w.wind} unit="mph" digits={0} level={levels ? levels.wind : undefined} />
        <Hazard label="Rain" value={w.rain} unit="in/hr" digits={2} level={levels ? levels.rain : undefined} />
        <Hazard label="Snow" value={w.snow} unit="in/hr" digits={2} level={levels ? levels.snow : undefined} />
      </div>
      {mode === 'eta' && cp.gust != null && <p className="muted">Gusts up to {num(cp.gust)} mph at this time.</p>}

      {mode === 'eta' ? (
        <p className="reason">{cp.reason}{cp.load_driven && <strong> Your load weight raised this rating.</strong>}</p>
      ) : (
        <p className="reason">Switch to “My trip” to see how this checkpoint is rated at your arrival time, including load rules.</p>
      )}

      <div>
        <p className="lbl">Next 48 hours at this checkpoint</p>
        <div className="mini-strip" role="img" aria-label="Hourly risk at this checkpoint">
          {cp.hl.map((l, h) => (
            <span key={h} className={h === hour && mode === 'snapshot' ? 'now' : ''} style={{ background: levelColor(l) }} title={`+${h} h: ${levelName(l)}`} />
          ))}
        </div>
      </div>

      <div className="pager">
        <button className="chip" disabled={cpIndex <= 0} onClick={() => onPick(cpIndex - 1)}>Previous checkpoint</button>
        <span className="muted">{cpIndex + 1} of {total}</span>
        <button className="chip" disabled={cpIndex >= total - 1} onClick={() => onPick(cpIndex + 1)}>Next checkpoint</button>
      </div>

      <div className="legend">
        {LEVELS.map((l) => (
          <span key={l.name}><i style={{ background: l.color }} />{l.name}</span>
        ))}
      </div>
    </div>
  )
}
