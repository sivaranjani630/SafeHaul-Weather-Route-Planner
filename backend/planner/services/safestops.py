
"""SafeStop Intelligence: discover real roadside facilities using OpenStreetMap."""

import requests

from . import config
from .cache import TTLCache


_cache = TTLCache(
    ttl_seconds=config.SAFESTOP_CACHE_TTL,
    max_items=300
)


class SafeStopError(Exception):
    """Raised when roadside facility discovery fails."""


def _facility_category(tags):
    """Identify the type of roadside facility."""

    highway = tags.get("highway", "")
    amenity = tags.get("amenity", "")

    if highway == "rest_area":
        return "Rest Area"

    if highway == "services":
        return "Highway Services"

    if amenity == "parking" and tags.get("hgv") == "yes":
        return "Truck Parking"

    if amenity == "fuel" and tags.get("hgv") == "yes":
        return "Truck Fuel Stop"

    return None


def search_near(lat, lon, radius_m=None):
    """
    Find mapped roadside facilities near a coordinate.

    Returns real OSM locations.
    Does not claim live parking availability.
    """

    radius = (
        radius_m
        if radius_m is not None
        else config.SAFESTOP_SEARCH_RADIUS_M
    )

    # Validate coordinates
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid latitude or longitude.")

    if not isinstance(radius, int) or not 1000 <= radius <= 50000:
        raise ValueError(
            "Search radius must be between 1000 and 50000 metres."
        )

    # Versioned cache key to avoid old empty results
    cache_key = (
        "safestop-v2",
        round(lat, 3),
        round(lon, 3),
        radius
    )

    cached = _cache.get(cache_key)

    if cached is not None:
        return cached

    # Search nodes, ways and relations
    query = f"""
    [out:json][timeout:30];
    (
      node["highway"="rest_area"](around:{radius},{lat},{lon});
      way["highway"="rest_area"](around:{radius},{lat},{lon});
      relation["highway"="rest_area"](around:{radius},{lat},{lon});

      node["highway"="services"](around:{radius},{lat},{lon});
      way["highway"="services"](around:{radius},{lat},{lon});
      relation["highway"="services"](around:{radius},{lat},{lon});

      node["amenity"="parking"]["hgv"="yes"](around:{radius},{lat},{lon});
      way["amenity"="parking"]["hgv"="yes"](around:{radius},{lat},{lon});
      relation["amenity"="parking"]["hgv"="yes"](around:{radius},{lat},{lon});

      node["amenity"="fuel"]["hgv"="yes"](around:{radius},{lat},{lon});
      way["amenity"="fuel"]["hgv"="yes"](around:{radius},{lat},{lon});
      relation["amenity"="fuel"]["hgv"="yes"](around:{radius},{lat},{lon});
    );
    out center tags;
    """

    # Request OpenStreetMap data
    try:
        response = requests.post(
            config.SAFESTOP_OVERPASS_URL,
            data={"data": query},
            timeout=config.HTTP_TIMEOUT,
            headers={
                "User-Agent": config.USER_AGENT,
                "Accept": "application/json",
            },
        )

        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if "json" not in content_type:
            raise SafeStopError(
                "Overpass returned a non-JSON response."
            )

        data = response.json()

        if not isinstance(data, dict):
            raise SafeStopError(
                "Invalid OpenStreetMap response."
            )

        elements = data.get("elements")

        if not isinstance(elements, list):
            raise SafeStopError(
                "OpenStreetMap response has no valid elements list."
            )

    except requests.RequestException as exc:
        raise SafeStopError(
            "Roadside facility discovery is temporarily unavailable."
        ) from exc

    except ValueError as exc:
        raise SafeStopError(
            "Could not parse OpenStreetMap response."
        ) from exc

    facilities = []
    seen = set()

    # Process returned facilities
    for item in elements:

        tags = item.get("tags", {})

        category = _facility_category(tags)

        if not category:
            continue

        # Nodes have direct coordinates.
        # Ways and relations provide center coordinates.
        position = item.get("center", item)

        facility_lat = position.get("lat")
        facility_lon = position.get("lon")

        if facility_lat is None or facility_lon is None:
            continue

        try:
            facility_lat = float(facility_lat)
            facility_lon = float(facility_lon)
        except (TypeError, ValueError):
            continue

        if not (
            -90 <= facility_lat <= 90
            and -180 <= facility_lon <= 180
        ):
            continue

        # Avoid duplicate facilities
        key = (
            round(facility_lat, 5),
            round(facility_lon, 5)
        )

        if key in seen:
            continue

        seen.add(key)

        facilities.append({
            "id": f"osm-{item['type']}-{item['id']}",
            "name": tags.get("name") or category,
            "category": category,
            "lat": facility_lat,
            "lon": facility_lon,
            "hgv": tags.get("hgv", "unknown"),
            "capacity": tags.get("capacity"),
            "toilets": tags.get("toilets"),
            "opening_hours": tags.get("opening_hours"),
            "source": "OpenStreetMap",
            "osm_type": item["type"],
            "osm_id": item["id"],
        })

    # Prioritize truck parking and rest areas
    facilities.sort(
        key=lambda facility: (
            facility["category"] not in (
                "Truck Parking",
                "Rest Area"
            ),
            facility["name"].lower()
        )
    )

    # Limit returned results
    result = facilities[:config.SAFESTOP_MAX_RESULTS]

    # Cache successful responses, including empty results
    _cache.set(cache_key, result)

    return result
