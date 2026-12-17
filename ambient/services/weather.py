"""Weather service: Open-Meteo (free, no API key) + geocoding."""
from __future__ import annotations

import threading
from datetime import datetime

import requests
from PySide6.QtCore import QObject, Signal, Qt

from ..core.config import config, CACHE_DIR


class WeatherService(QObject):
    """Fetches weather off-thread; emits `forecast_ready` on the UI thread."""

    forecast_ready = Signal(object)

    def __init__(self):
        super().__init__()
        self._cache = {}

    def get_forecast(self, callback, city: str = None):
        city = city or config.get("weather", "city") or ""
        units = config.get("weather", "units") or "metric"
        self.forecast_ready.connect(callback, Qt.ConnectionType.UniqueConnection)
        threading.Thread(target=self._fetch, args=(city, units), daemon=True).start()

    def _fetch(self, city, units):
        try:
            if city:
                geoc = requests.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": city, "count": 1}, timeout=6).json()
                results = geoc.get("results")
                if not results:
                    self.forecast_ready.emit(None)
                    return
                lat, lon = results[0]["latitude"], results[0]["longitude"]
                city_name = results[0]["name"]
            else:
                loc = self._ip_location()
                if not loc:
                    self.forecast_ready.emit(None)
                    return
                lat, lon, city_name = loc
            params = {
                "latitude": lat, "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,weather_code",
                "daily": "temperature_2m_max,temperature_2m_min",
                "timezone": "auto",
            }
            if units == "imperial":
                params["temperature_unit"] = "fahrenheit"
            data = requests.get("https://api.open-meteo.com/v1/forecast", params=params, timeout=6).json()
            code = data["current"]["weather_code"]
            out = {
                "city": city_name,
                "temp": data["current"]["temperature_2m"],
                "humidity": data["current"]["relative_humidity_2m"],
                "condition": _code_to_text(code),
                "hi": data["daily"]["temperature_2m_max"][0],
                "lo": data["daily"]["temperature_2m_min"][0],
            }
            self._cache[city_name] = out
            self.forecast_ready.emit(out)
        except Exception:
            self.forecast_ready.emit(None)

    @staticmethod
    def _ip_location():
        try:
            r = requests.get("https://ipapi.co/json/", timeout=6).json()
            if r.get("latitude"):
                return r["latitude"], r["longitude"], r.get("city") or "My Location"
        except Exception:
            pass
        return None


def _code_to_text(code: int) -> str:
    if code == 0:
        return "Clear sky"
    if code <= 2:
        return "Partly cloudy" if code == 1 else "Cloudy"
    if code == 3:
        return "Overcast"
    if code in (45, 48):
        return "Fog"
    if 51 <= code <= 57:
        return "Drizzle"
    if 61 <= code <= 67:
        return "Rain"
    if 71 <= code <= 77:
        return "Snow"
    if 80 <= code <= 82:
        return "Showers"
    if 95 <= code <= 99:
        return "Thunderstorm"
    return "Unknown"
