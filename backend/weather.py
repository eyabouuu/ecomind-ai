"""Météo en direct via Open-Meteo (gratuit, sans clé API)."""
import time
import httpx
from config import (DEFAULT_TEMP_C, WEATHER_CACHE_SECONDS, TEMP_REF_C, TEMP_SLOPE,
                    TEMP_FACTOR_MIN, TEMP_FACTOR_MAX)

_cache: dict[tuple, tuple[float, float]] = {}


def get_temperature(lat: float, lon: float) -> float:
    """Température actuelle (°C). Cache 10 min. Valeur par défaut si l'API échoue."""
    key = (round(lat, 2), round(lon, 2))
    now = time.time()
    if key in _cache and now - _cache[key][0] < WEATHER_CACHE_SECONDS:
        return _cache[key][1]
    try:
        r = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lon, "current": "temperature_2m"},
            timeout=2.5,
        )
        r.raise_for_status()
        t = float(r.json()["current"]["temperature_2m"])
    except Exception:
        t = DEFAULT_TEMP_C
    _cache[key] = (now, t)
    return t


def water_factor(temp_c: float) -> float:
    """Heuristique : plus il fait chaud, plus l'eau de refroidissement 'Site' augmente."""
    f = 1.0 + TEMP_SLOPE * (temp_c - TEMP_REF_C)
    return max(TEMP_FACTOR_MIN, min(TEMP_FACTOR_MAX, f))