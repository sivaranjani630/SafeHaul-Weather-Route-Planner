import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { planTrip } from './api'
import CheckpointPanel from './components/CheckpointPanel'
import DeparturePanel from './components/DeparturePanel'
import LoadPanel from './components/LoadPanel'
import MapView from './components/MapView'
import PlannerForm from './components/PlannerForm'
import RouteCards from './components/RouteCards'
import TimelineBar from './components/TimelineBar'
import { LEVELS, defaultDeparture, fmtDay } from './util'

const TABS = [
  ['routes', 'Routes'],
  ['checkpoint', 'Checkpoint'],
  ['departure', 'Departure advisor'],
  ['load', 'Load impact'],
]

export default function App() {
  const [form, setForm] = useState({
    origin: null,
    destination: null,
    departure: defaultDeparture(),
    load: 45000,
    interval: 25,
    basis: 'sustained',
  })
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [cpIndex, setCpIndex] = useState(null)
  const [tab, setTab] = useState('routes')
  const [mode, setMode] = useState('eta')
  const [hour, setHour] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [showHeat, setShowHeat] = useState(true)
  const requestId = useRef(0)

  const run = useCallback(async (f) => {
    const id = ++requestId.current
    setLoading(true)
    setError(null)
    setPlaying(false)
    try {
      const data = await planTrip({
        origin: f.origin,
        destination: f.destination,
        departure: new Date(f.departure).toISOString(),
        load_lb: f.load,
        interval_miles: f.interval,
        wind_basis: f.basis,
      })
      if (id !== requestId.current) return
      const best = data.recommended_route_id || [...data.routes].sort((a, b) => a.rank - b.rank)[0].id
      setResult(data)
      setSelectedId(best)
      setCpIndex(null)
      setMode('eta')
      setHour(0)
      setTab('routes')
    } catch (e) {
      if (id === requestId.current) setError(e.message)
    } finally {
      if (id === requestId.current) setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!playing) return undefined
    const t = setInterval(() => setHour((h) => (h >= 48 ? 0 : h + 1)), 450)
    return () => clearInterval(t)
  }, [playing])

  const selected = useMemo(() => result?.routes.find((r) => r.id === selectedId), [result, selectedId])
  const hourLabel = result ? fmtDay(new Date(Date.parse(result.meta.base_hour) + hour * 3600e3).toISOString()) : ''

  const selectCp = (i) => {
    setCpIndex(i)
    setTab('checkpoint')
  }
  const showHotspot = (routeId, index) => {
    setSelectedId(routeId)
    setCpIndex(index)
  }
  const applyDeparture = (iso) => {
    const d = new Date(iso)
    const p = (n) => String(n).padStart(2, '0')
    const local = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
    const next = { ...form, departure: local }
    setForm(next)
    run(next)
  }

  return (
    <div className="app">
      <aside className="side">
        <header className="brand">
          <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
            <rect width="32" height="32" rx="7" fill="#f2a900" />
            <path d="M6 23 L16 8 L26 23 Z" fill="#1b232c" />
          </svg>
          <div>
            <h1>SafeHaul</h1>
            <p>Route by weather and by what you are hauling</p>
          </div>
        </header>

        <PlannerForm form={form} setForm={setForm} onSubmit={() => run(form)} loading={loading} />

        {error && <div className="notice danger" role="alert">{error}</div>}

        {result && (
          <section className="panel results">
            <nav className="tabs" role="tablist">
              {TABS.map(([key, name]) => (
                <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{name}</button>
              ))}
            </nav>
            {tab === 'routes' && (
              <RouteCards result={result} selectedId={selectedId} onSelect={(id) => { setSelectedId(id); setCpIndex(null) }} onShowHotspot={showHotspot} />
            )}
            {tab === 'checkpoint' && (
              <CheckpointPanel route={selected} cpIndex={cpIndex} mode={mode} hour={hour} hourLabel={hourLabel} onPick={setCpIndex} />
            )}
            {tab === 'departure' && <DeparturePanel key={result.meta.departure} advisor={result.advisor} onApply={applyDeparture} loading={loading} />}
            {tab === 'load' && <LoadPanel matrix={result.load_matrix} routes={result.routes} />}
          </section>
        )}

        {!result && !loading && (
          <section className="panel intro">
            <h2>What makes this different</h2>
            <ul>
              <li>Weather is read at the time your truck reaches each checkpoint, not at the time you press the button.</li>
              <li>Your load weight changes the ratings, and the app shows which miles are rated worse because of it.</li>
              <li>If every route is too dangerous, it says so instead of picking the least bad one.</li>
            </ul>
          </section>
        )}
        <footer className="credits">Routes by OSRM and OpenStreetMap contributors. Weather by Open-Meteo.</footer>
      </aside>

      <main className="stage">
        <MapView
          result={result}
          selectedId={selectedId}
          cpIndex={cpIndex}
          mode={mode}
          hour={hour}
          showHeat={showHeat}
          onSelectRoute={(id) => { setSelectedId(id); setCpIndex(null) }}
          onSelectCp={selectCp}
        />
        {loading && (
          <div className="overlay" role="status">
            <div className="spinner" />
            <p>Finding routes and reading the forecast at each arrival time…</p>
          </div>
        )}
        {!result && !loading && <div className="map-hint">Choose a trip on the left, or try one of the sample trips.</div>}
        {result && (
          <>
            <div className="legend map-legend">
              {LEVELS.map((l) => (
                <span key={l.name}><i style={{ background: l.color }} />{l.name}</span>
              ))}
              <span><i style={{ background: '#8b97a3' }} />No data</span>
            </div>
            <TimelineBar
              route={selected}
              baseHour={result.meta.base_hour}
              mode={mode}
              setMode={setMode}
              hour={hour}
              setHour={setHour}
              playing={playing}
              setPlaying={setPlaying}
              showHeat={showHeat}
              setShowHeat={setShowHeat}
            />
          </>
        )}
      </main>
    </div>
  )
}
