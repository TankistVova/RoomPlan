"""Open-Meteo requests run only on the geometry server, never in the browser."""
import math
import time
import httpx
from fastapi import HTTPException
from .common import Weather

GEOCODING = 'https://geocoding-api.open-meteo.com/v1/search'
FORECAST = 'https://api.open-meteo.com/v1/forecast'
_cache = {}

async def external_json(url, params):
    key = (url, tuple(sorted(params.items())))
    cached = _cache.get(key)
    if cached and time.monotonic() - cached[0] < 600:
        return cached[1], True
    try:
        async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
            response = await client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or payload.get('error'):
            raise ValueError('Invalid weather response')
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, 'Open-Meteo недоступен. Повторите запрос или выберите ручной ввод температуры.') from exc
    if len(_cache) >= 128:
        _cache.pop(next(iter(_cache)))
    _cache[key] = (time.monotonic(), payload)
    return payload, False

async def cities(query):
    data, _ = await external_json(GEOCODING, {'name': query, 'count': 8, 'language': 'ru', 'format': 'json'})
    try:
        return [{'name': row['name'], 'country': row.get('country', ''), 'region': row.get('admin1', ''),
                 'latitude': float(row['latitude']), 'longitude': float(row['longitude'])}
                for row in data.get('results', [])]
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(502, 'Open-Meteo вернул некорректный список городов') from exc

async def temperature(settings: Weather):
    if settings.source == 'manual':
        return {'temperature': settings.outdoor_temperature, 'source': 'manual', 'observed_at': None, 'cached': False, 'warning': None}
    try:
        data, cached = await external_json(FORECAST, {'latitude': settings.latitude, 'longitude': settings.longitude,
                                                    'current': 'temperature_2m', 'temperature_unit': 'celsius', 'timezone': 'auto'})
        current = data['current']
        value = float(current['temperature_2m'])
        if not math.isfinite(value) or not -100 <= value <= 100:
            raise ValueError('Invalid temperature')
        return {'temperature': value, 'source': 'open-meteo', 'observed_at': current['time'],
                'timezone': data.get('timezone'), 'cached': cached, 'warning': None,
                'latitude': settings.latitude, 'longitude': settings.longitude}
    except (KeyError, TypeError, ValueError, HTTPException) as exc:
        if settings.fallback_temperature is not None:
            return {'temperature': settings.fallback_temperature, 'source': 'manual-fallback', 'observed_at': None,
                    'cached': False, 'warning': 'Open-Meteo не ответил корректно. Использована заданная резервная температура.'}
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(502, 'Open-Meteo вернул некорректную температуру. Выберите ручной ввод.') from exc
