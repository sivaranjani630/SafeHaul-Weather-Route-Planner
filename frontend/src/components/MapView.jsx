import { useEffect, useMemo, useRef } from 'react'
import '../leafletSetup'
import 'leaflet.heat'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { CircleMarker, MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { ROUTE_COLORS, cpLevel, fmtTime, levelColor, levelName } from '../util'

const HEAT_WEIGHT = [0.12, 0.4, 0.65, 0.85, 1]

function FitBounds({ routes, token }) {
  const map = useMap()
  useEffect(() => {
    if (!routes.length) return
    const pts = routes.flatMap((r) => r.geometry.filter((_, i) => i % 10 === 0))
    map.fitBounds(L.latLngBounds(pts), { padding: [40, 40] })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])
  return null
}

function FocusPoint({ point }) {
  const map = useMap()
  useEffect(() => {
    if (point) map.panTo(point, { animate: true })
  }, [point, map])
  return null
}

function HeatLayer({ points, visible }) {
  const map = useMap()
  const layerRef = useRef(null)
  useEffect(() => {
    const layer = L.heatLayer([], {
      radius: 20,
      blur: 18,
      maxZoom: 9,
      max: 1,
      minOpacity: 0.3,
      gradient: { 0.0: '#2f9e44', 0.3: '#e8b800', 0.55: '#f08c00', 0.8: '#e03131', 1.0: '#7b2cbf' },
    })
    layer.addTo(map)
    layerRef.current = layer
    return () => {
      map.removeLayer(layer)
      layerRef.current = null
    }
  }, [map])
  useEffect(() => {
    if (layerRef.current) layerRef.current.setLatLngs(visible ? points : [])
  }, [points, visible])
  return null
}

const pin = (text, cls) => L.divIcon({ className: '', html: `<span class="pin ${cls}">${text}</span>`, iconSize: [28, 28], iconAnchor: [14, 14] })

export default function MapView({ result, selectedId, cpIndex, mode, hour, showHeat, onSelectRoute, onSelectCp }) {
  const routes = result?.routes || []
  const selected = routes.find((r) => r.id === selectedId)

  const heatPoints = useMemo(() => {
    const pts = []
    for (const r of routes) {
      for (const cp of r.checkpoints) {
        const lv = cpLevel(cp, mode, hour)
        if (lv < 0) continue
        const [i0, i1] = cp.seg
        const span = Math.max(1, i1 - i0)
        const n = Math.min(6, span)
        for (let k = 0; k <= n; k++) {
          const p = r.geometry[i0 + Math.round((k * span) / n)]
          if (p) pts.push([p[0], p[1], HEAT_WEIGHT[lv]])
        }
      }
    }
    return pts
  }, [routes, mode, hour])

  const segments = useMemo(
    () =>
      selected
        ? selected.checkpoints.map((cp) => ({
            cp,
            positions: selected.geometry.slice(cp.seg[0], cp.seg[1] + 1),
            color: levelColor(cpLevel(cp, mode, hour)),
          }))
        : [],
    [selected, mode, hour],
  )

  const focus = selected && cpIndex != null && selected.checkpoints[cpIndex] ? [selected.checkpoints[cpIndex].lat, selected.checkpoints[cpIndex].lon] : null
  const start = selected?.geometry[0]
  const end = selected?.geometry[selected.geometry.length - 1]

  return (
    <MapContainer center={[39.5, -98.35]} zoom={4} className="map" preferCanvas>
      
      
     <TileLayer
      attribution='Tiles &copy; Esri, HERE, Garmin, OpenStreetMap contributors'
      url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
     />

      {routes.length > 0 && <FitBounds routes={routes} token={result.meta.departure + routes.map((r) => r.distance_mi).join()} />}
      <HeatLayer points={heatPoints} visible={showHeat} />
      <FocusPoint point={focus} />

      {routes
        .filter((r) => r.id !== selectedId)
        .map((r) => (
          <Polyline
            key={r.id}
            positions={r.geometry}
            pathOptions={{ color: ROUTE_COLORS[r.id], weight: 5, opacity: 0.6, dashArray: '1 9', lineCap: 'round' }}
            eventHandlers={{ click: () => onSelectRoute(r.id) }}
          >
            <Tooltip sticky>{r.label} · {r.verdict}. Click to select</Tooltip>
          </Polyline>
        ))}

      {selected && <Polyline positions={selected.geometry} pathOptions={{ color: '#ffffff', weight: 11, opacity: 0.95, interactive: false }} />}
      {segments.map(({ cp, positions, color }) => (
        <Polyline
          key={cp.i}
          positions={positions}
          pathOptions={{ color, weight: 6, opacity: 1, lineCap: 'butt', dashArray: cpLevel(cp, mode, hour) < 0 ? '4 6' : undefined }}
          eventHandlers={{ click: () => onSelectCp(cp.i) }}
        />
      ))}

      {routes
        .filter((r) => r.id !== selectedId)
        .flatMap((r) =>
          r.checkpoints.map((cp) => (
            <CircleMarker
              key={`${r.id}-${cp.i}`}
              center={[cp.lat, cp.lon]}
              radius={3}
              pathOptions={{ color: '#fff', weight: 1, fillColor: levelColor(cpLevel(cp, mode, hour)), fillOpacity: 1 }}
              eventHandlers={{ click: () => onSelectRoute(r.id) }}
            />
          )),
        )}

      {selected &&
        selected.checkpoints.map((cp) => {
          const lv = cpLevel(cp, mode, hour)
          const active = cp.i === cpIndex
          return (
            <CircleMarker
              key={cp.i}
              center={[cp.lat, cp.lon]}
              radius={active ? 10 : 6}
              pathOptions={{ color: active ? '#1b232c' : '#ffffff', weight: active ? 3 : 2, fillColor: levelColor(lv), fillOpacity: 1 }}
              eventHandlers={{ click: () => onSelectCp(cp.i) }}
            >
              <Tooltip direction="top">
                Mile {cp.mile} · {levelName(lv)}
                {mode === 'eta' ? ` · ${fmtTime(cp.eta)}` : ''}
              </Tooltip>
            </CircleMarker>
          )
        })}

      {start && <Marker position={start} icon={pin('A', 'start')} interactive={false} />}
      {end && <Marker position={end} icon={pin('B', 'end')} interactive={false} />}
    </MapContainer>
  )
}
