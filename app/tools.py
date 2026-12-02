"""Open-Meteo weather helper (no API key). Heuristic trigger + geocode + forecast."""

from __future__ import annotations

import re
from typing import Optional

import httpx

WEATHER_KEYWORDS = re.compile(
    r"\b("
    r"weather|forecast|rain|rainfall|rainy|storm|humid|humidity|"
    r"frost|freeze|drought|heatwave|temperature|wind|cloudy|sunshine|"
    r"spray|spraying|irrigate|irrigation|watering|"
    r"tomorrow|today|tonight|weekend"
    r")\b",
    re.I,
)

# "in Nashik", "at Pune district", "near Indore"
LOCATION_PATTERNS = [
    re.compile(
        r"\b(?:in|at|near|around|for)\s+([A-Za-z][A-Za-z\s\-']{1,40}?)(?=[,.?!]|$|\s+(?:tomorrow|today|tonight|should|can|will|and|or|for|on|to)\b)",
        re.I,
    ),
    re.compile(r"\blocation\s*[:=]\s*([A-Za-z][A-Za-z\s\-']{1,40})", re.I),
]


def needs_weather(text: str) -> bool:
    return bool(WEATHER_KEYWORDS.search(text or ""))


def extract_location(text: str) -> Optional[str]:
    for pattern in LOCATION_PATTERNS:
        match = pattern.search(text or "")
        if match:
            place = re.sub(r"\s+", " ", match.group(1)).strip(" -'")
            if len(place) >= 2:
                return place
    return None


def _geocode(place: str, client: httpx.Client) -> Optional[tuple[float, float, str]]:
    resp = client.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": place, "count": 1, "language": "en", "format": "json"},
    )
    resp.raise_for_status()
    results = (resp.json() or {}).get("results") or []
    if not results:
        return None
    r0 = results[0]
    label_parts = [r0.get("name"), r0.get("admin1"), r0.get("country")]
    label = ", ".join(p for p in label_parts if p)
    return float(r0["latitude"]), float(r0["longitude"]), label


def _forecast(lat: float, lon: float, client: httpx.Client) -> str:
    resp = client.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,windspeed_10m_max",
            "forecast_days": 3,
            "timezone": "auto",
        },
    )
    resp.raise_for_status()
    daily = (resp.json() or {}).get("daily") or {}
    dates = daily.get("time") or []
    lines = []
    for i, date in enumerate(dates):
        tmax = (daily.get("temperature_2m_max") or [None])[i]
        tmin = (daily.get("temperature_2m_min") or [None])[i]
        rain = (daily.get("precipitation_sum") or [None])[i]
        prob = (daily.get("precipitation_probability_max") or [None])[i]
        wind = (daily.get("windspeed_10m_max") or [None])[i]
        lines.append(
            f"- {date}: max {tmax}°C, min {tmin}°C, rain {rain} mm "
            f"(prob {prob}%), wind max {wind} km/h"
        )
    return "\n".join(lines) if lines else "No daily forecast returned."


def fetch_weather_context(user_message: str, timeout: float = 8.0) -> Optional[str]:
    """If message looks weather-dependent and has a place, return forecast text."""
    if not needs_weather(user_message):
        return None
    place = extract_location(user_message)
    if not place:
        return None
    try:
        with httpx.Client(timeout=timeout) as client:
            geo = _geocode(place, client)
            if not geo:
                return f"Could not find location '{place}' on the map."
            lat, lon, label = geo
            forecast = _forecast(lat, lon, client)
            return f"Location: {label} ({lat:.2f}, {lon:.2f})\nNext 3 days:\n{forecast}"
    except Exception:  # noqa: BLE001 — weather is best-effort
        return None
