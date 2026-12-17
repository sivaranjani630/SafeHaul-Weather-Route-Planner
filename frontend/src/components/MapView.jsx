
import { useEffect, useMemo, useRef } from 'react'
import '../leafletSetup'
import 'leaflet.heat'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polyline,
  TileLayer,
  Tooltip,
  useMap,
} from 'react-leaflet'

import {
  ROUTE_COLORS,
  cpLevel,
  fmtTime,
  levelColor,
  levelName,
} from '../util'

const HEAT_WEIGHT = [0.12, 0.4, 0.65, 0.85, 1]

function FitBounds({ routes, token }) {
  const map = useMap()

  useEffect(() => {
    if (!routes.length) return

    const pts = routes.flatMap((route) =>
      route.geometry.filter((_, index) => index % 10 === 0)
    )

    if (pts.length) {
      map.fitBounds(L.latLngBounds(pts), {
        padding: [40, 40],
      })
    }
  }, [token, map, routes])

  return null
}

function FocusPoint({ point }) {
  const map = useMap()

  useEffect(() => {
    if (point) {
      map.panTo(point, { animate: false })
    }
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
      gradient: {
        0.0: '#2f9e44',
        0.3: '#e8b800',
        0.55: '#f08c00',
        0.8: '#e03131',
        1.0: '#7b2cbf',
      },
    })

    layer.addTo(map)
    layerRef.current = layer

    return () => {
      map.removeLayer(layer)
      layerRef.current = null
    }
  }, [map])

  useEffect(() => {
    if (layerRef.current) {
      layerRef.current.setLatLngs(visible ? points : [])
    }
  }, [points, visible])

  return null
}

const pin = (text, cls) =>
  L.divIcon({
    className: '',
    html: `<span class="pin ${cls}">${text}</span>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  })

export default function MapView({
  result,
  selectedId,
  cpIndex,
  mode,
  hour,
  showHeat,
  onSelectRoute,
  onSelectCp,
}) {
  const routes = result?.routes || []

  const selected = useMemo(
    () => routes.find((route) => route.id === selectedId),
    [routes, selectedId]
  )

  // Calculate heatmap independently of the selected route.
  const heatPoints = useMemo(() => {
    const pts = []

    for (const route of routes) {
      for (const cp of route.checkpoints) {
        const level = cpLevel(cp, mode, hour)

        if (level < 0) continue

        const [start, end] = cp.seg
        const span = Math.max(1, end - start)
        const count = Math.min(6, span)

        for (let k = 0; k <= count; k++) {
          const index = start + Math.round((k * span) / count)
          const point = route.geometry[index]

          if (point) {
            pts.push([
              point[0],
              point[1],
              HEAT_WEIGHT[level],
            ])
          }
        }
      }
    }

    return pts
  }, [routes, mode, hour])

  // Only calculate detailed segments for the selected route.
  const segments = useMemo(() => {
    if (!selected) return []

    return selected.checkpoints.map((cp) => ({
      cp,
      positions: selected.geometry.slice(
        cp.seg[0],
        cp.seg[1] + 1
      ),
      color: levelColor(cpLevel(cp, mode, hour)),
    }))
  }, [selected, mode, hour])

  const focus = useMemo(() => {
    if (
      !selected ||
      cpIndex == null ||
      !selected.checkpoints[cpIndex]
    ) {
      return null
    }

    const cp = selected.checkpoints[cpIndex]
    return [cp.lat, cp.lon]
  }, [selected, cpIndex])

  const start = selected?.geometry[0]
  const end = selected?.geometry[selected.geometry.length - 1]

  const fitToken = result
    ? `${result.meta.departure}-${routes
        .map((route) => route.id)
        .join('-')}`
    : ''

  return (
    <MapContainer
      center={[39.5, -98.35]}
      zoom={4}
      className="map"
      preferCanvas
    >
      <TileLayer
        attribution="Tiles &copy; Esri, HERE, Garmin, OpenStreetMap contributors"
        url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
      />

      {routes.length > 0 && (
        <FitBounds
          routes={routes}
          token={fitToken}
        />
      )}

      <HeatLayer
        points={heatPoints}
        visible={showHeat}
      />

      <FocusPoint point={focus} />

      {/* Alternative routes: keep lines clickable, without their checkpoint markers. */}
      {routes
        .filter((route) => route.id !== selectedId)
        .map((route) => (
          <Polyline
            key={route.id}
            positions={route.geometry}
            pathOptions={{
              color: ROUTE_COLORS[route.id],
              weight: 5,
              opacity: 0.6,
              dashArray: '1 9',
              lineCap: 'round',
            }}
            eventHandlers={{
              click: () => onSelectRoute(route.id),
            }}
          >
            <Tooltip sticky>
              {route.label} · {route.verdict}. Click to select
            </Tooltip>
          </Polyline>
        ))}

      {/* Highlight selected route. */}
      {selected && (
        <Polyline
          positions={selected.geometry}
          pathOptions={{
            color: '#ffffff',
            weight: 11,
            opacity: 0.95,
            interactive: false,
          }}
        />
      )}

      {/* Selected route weather segments. */}
      {segments.map(({ cp, positions, color }) => (
        <Polyline
          key={cp.i}
          positions={positions}
          pathOptions={{
            color,
            weight: 6,
            opacity: 1,
            lineCap: 'butt',
            dashArray:
              cpLevel(cp, mode, hour) < 0
                ? '4 6'
                : undefined,
          }}
          eventHandlers={{
            click: () => onSelectCp(cp.i),
          }}
        />
      ))}

      {/* Checkpoint markers only for the selected route. */}
      {selected &&
        selected.checkpoints.map((cp) => {
          const level = cpLevel(cp, mode, hour)
          const active = cp.i === cpIndex

          return (
            <CircleMarker
              key={cp.i}
              center={[cp.lat, cp.lon]}
              radius={active ? 10 : 6}
              pathOptions={{
                color: active ? '#1b232c' : '#ffffff',
                weight: active ? 3 : 2,
                fillColor: levelColor(level),
                fillOpacity: 1,
              }}
              eventHandlers={{
                click: () => onSelectCp(cp.i),
              }}
            >
              <Tooltip direction="top">
                Mile {cp.mile} · {levelName(level)}
                {mode === 'eta'
                  ? ` · ${fmtTime(cp.eta)}`
                  : ''}
              </Tooltip>
            </CircleMarker>
          )
        })}

      {/* Start and destination markers. */}
      {start && (
        <Marker
          position={start}
          icon={pin('A', 'start')}
          interactive={false}
        />
      )}

      {end && (
        <Marker
          position={end}
          icon={pin('B', 'end')}
          interactive={false}
        />
      )}
    </MapContainer>
  )
}
