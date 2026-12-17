import { useMemo } from 'react'
import { fmtDay, levelColor } from '../util'

export default function TimelineBar({ route, baseHour, mode, setMode, hour, setHour, playing, setPlaying, showHeat, setShowHeat }) {
  const hours = 48
  const strip = useMemo(() => {
    if (!route) return []
    return Array.from({ length: hours + 1 }, (_, h) => Math.max(-1, ...route.checkpoints.map((cp) => cp.hl[h] ?? -1)))
  }, [route])

  const label = fmtDay(new Date(Date.parse(baseHour) + hour * 3600e3).toISOString())

  return (
    <div className="timeline" aria-label="Forecast timeline">
      <div className="tl-top">
        <div className="seg small" role="group" aria-label="Map view">
          <button aria-pressed={mode === 'eta'} onClick={() => { setMode('eta'); setPlaying(false) }}>My trip (at ETA)</button>
          <button aria-pressed={mode === 'snapshot'} onClick={() => setMode('snapshot')}>Forecast snapshot</button>
        </div>
        <label className="toggle">
          <input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} /> Heatmap
        </label>
      </div>

      <div className={`tl-body ${mode === 'eta' ? 'dim' : ''}`}>
        <button
          className="play"
          aria-label={playing ? 'Pause forecast animation' : 'Play forecast animation'}
          onClick={() => {
            setMode('snapshot')
            setPlaying(!playing)
          }}
        >
          {playing ? '❚❚' : '▶'}
        </button>
        <div className="tl-track">
          <div className="strip" aria-hidden="true">
            {strip.map((l, h) => (
              <span key={h} style={{ background: levelColor(l) }} />
            ))}
          </div>
          <input
            type="range"
            min="0"
            max={hours}
            value={hour}
            aria-label="Forecast hour after departure"
            onChange={(e) => {
              setMode('snapshot')
              setHour(Number(e.target.value))
            }}
          />
        </div>
        <div className="tl-label">
          <strong>+{hour} h</strong>
          <span>{label}</span>
        </div>
      </div>
      <p className="tl-note">
        {mode === 'eta'
          ? 'Colors show each checkpoint at the time your truck gets there. Drag the slider to scrub the corridor forecast.'
          : 'Colors show the weather everywhere along all three routes at the chosen hour, with your load rules applied. The strip above the slider shows the worst point on the selected route each hour.'}
      </p>
    </div>
  )
}
