import LocationInput from './LocationInput'

const PRESETS = [
  {
    name: 'Dallas to Denver',
    origin: { label: 'Dallas, Texas, US', lat: 32.7831, lon: -96.8067 },
    destination: { label: 'Denver, Colorado, US', lat: 39.7392, lon: -104.9847 },
    load: 52000,
  },
  {
    name: 'Chicago to Minneapolis',
    origin: { label: 'Chicago, Illinois, US', lat: 41.85, lon: -87.65 },
    destination: { label: 'Minneapolis, Minnesota, US', lat: 44.97, lon: -93.26 },
    load: 38000,
  },
  {
    name: 'Denver to Salt Lake City',
    origin: { label: 'Denver, Colorado, US', lat: 39.7392, lon: -104.9847 },
    destination: { label: 'Salt Lake City, Utah, US', lat: 40.76, lon: -111.89 },
    load: 44000,
  },
]

function loadRuleNote(load) {
  if (load > 40000) return 'Over 40,000 lb: wind of 35–44 mph counts as Severe, and 45–54 mph as No Travel.'
  if (load > 30000) return 'Over 30,000 lb: wind of 45–54 mph counts as No Travel.'
  return 'Up to 30,000 lb: only the standard wind, rain and snow thresholds apply.'
}

export default function PlannerForm({ form, setForm, onSubmit, loading }) {
  const set = (patch) => setForm((f) => ({ ...f, ...patch }))
  const ready = form.origin && form.destination && form.departure

  return (
    <form
      className="panel planner"
      onSubmit={(e) => {
        e.preventDefault()
        if (ready) onSubmit()
      }}
    >
      <div className="presets" aria-label="Sample trips">
        {PRESETS.map((p) => (
          <button
            type="button"
            key={p.name}
            className="chip"
            onClick={() => set({ origin: p.origin, destination: p.destination, load: p.load })}
          >
            {p.name}
          </button>
        ))}
      </div>

      <LocationInput label="From" placeholder="City, or lat, lon" value={form.origin} onChange={(v) => set({ origin: v })} />
      <LocationInput label="To" placeholder="City, or lat, lon" value={form.destination} onChange={(v) => set({ destination: v })} />

      <div className="field">
        <label htmlFor="departure">Departure</label>
        <input id="departure" type="datetime-local" value={form.departure} onChange={(e) => set({ departure: e.target.value })} />
      </div>

      <div className="field">
        <label htmlFor="load">
          Load weight <strong className="big">{Number(form.load).toLocaleString()} lb</strong>
        </label>
        <input
          id="load"
          type="range"
          min="5000"
          max="80000"
          step="1000"
          value={form.load}
          onChange={(e) => set({ load: Number(e.target.value) })}
        />
        <p className="hint">{loadRuleNote(form.load)}</p>
      </div>

      <div className="row2">
        <div className="field">
          <span className="lbl">Checkpoint every</span>
          <div className="seg" role="group" aria-label="Checkpoint interval">
            {[10, 25, 50].map((n) => (
              <button type="button" key={n} aria-pressed={form.interval === n} onClick={() => set({ interval: n })}>
                {n} mi
              </button>
            ))}
          </div>
        </div>
        <div className="field">
          <span className="lbl">Wind measure</span>
          <div className="seg" role="group" aria-label="Wind measure">
            <button type="button" aria-pressed={form.basis === 'sustained'} onClick={() => set({ basis: 'sustained' })}>
              Sustained
            </button>
            <button type="button" aria-pressed={form.basis === 'gust'} onClick={() => set({ basis: 'gust' })}>
              Gusts
            </button>
          </div>
        </div>
      </div>

      <button className="primary" type="submit" disabled={!ready || loading}>
        {loading ? 'Reading the forecast…' : 'Find the safest route'}
      </button>
      {!ready && <p className="hint">Pick both places from the suggestions to continue.</p>}
    </form>
  )
}
