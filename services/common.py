import os
from pathlib import Path
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
from uuid import UUID

class Model(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra='forbid')

class Room(Model):
    length: float = Field(gt=0, le=10000)
    width: float = Field(gt=0, le=10000)
    height: float = Field(default=2.7, gt=0, le=1000)
    openings_area: float = Field(default=0, ge=0)

    @model_validator(mode='after')
    def check_openings(self):
        if self.openings_area > 2 * (self.length + self.width) * self.height:
            raise ValueError('Площадь проёмов превышает площадь стен')
        return self

class Material(Model):
    material_type: Literal['laminate', 'tile', 'wallpaper', 'paint', 'glass'] = 'laminate'
    coverage_per_package: float = Field(default=2.5, ge=0.0001, le=1e6)
    waste_percent: float = Field(default=10, ge=0, le=100)

class MaterialRequest(Material):
    area: float = Field(ge=0, le=1e12)

class FromRoom(Material):
    room: Room
    surface: Literal['floor', 'ceiling', 'walls'] = 'floor'

class Pricing(Model):
    price_per_package: float = Field(default=1200, ge=0, le=1e12)
    discount_percent: float = Field(default=0, ge=0, le=100)
    labor_cost: float = Field(default=0, ge=0, le=1e12)
    delivery_cost: float = Field(default=0, ge=0, le=1e12)
    budget: float | None = Field(default=None, ge=0, le=1e15)

class CostRequest(Pricing):
    packages: int = Field(ge=0, le=10**18)

class CostMaterials(Pricing):
    materials: MaterialRequest

class Estimate(Pricing):
    materials: FromRoom

class SavedGeometry(Material):
    geometry_id: UUID
    surface: Literal['floor', 'ceiling', 'walls', 'glass'] = 'floor'

class SavedMaterials(Pricing):
    materials_id: UUID

class GlassPane(Model):
    width: float = Field(gt=0, le=100)
    height: float = Field(gt=0, le=100)
    count: int = Field(default=1, ge=1, le=10000)
    panes: int = Field(default=1, ge=1, le=10)
    thickness_mm: float = Field(default=4, gt=0, le=100)

class Glass(Model):
    windows: list[GlassPane] = Field(min_length=1, max_length=100)
    density_kg_m3: float = Field(default=2500, gt=0, le=30000)

class Weather(Model):
    source: Literal['open-meteo', 'manual'] = 'open-meteo'
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    outdoor_temperature: float | None = Field(default=None, ge=-100, le=100)
    fallback_temperature: float | None = Field(default=None, ge=-100, le=100)

    @model_validator(mode='after')
    def required_weather(self):
        if self.source == 'open-meteo' and (self.latitude is None or self.longitude is None):
            raise ValueError('Выберите город из найденного списка')
        if self.source == 'manual' and self.outdoor_temperature is None:
            raise ValueError('Введите наружную температуру')
        return self

class Thermal(Model):
    glass: Glass
    weather: Weather
    indoor_temperature: float = Field(default=22, ge=-50, le=100)
    u_value: float = Field(default=1.4, gt=0, le=20)

class GlazingEstimate(Pricing):
    glass: Glass
    coverage_per_package: float = Field(default=3, ge=0.0001, le=1e6)
    waste_percent: float = Field(default=10, ge=0, le=100)

URLS = {name: os.getenv(name.upper() + '_URL', f'http://127.0.0.1:{port}')
        for name, port in [('geometry', 8001), ('materials', 8002), ('cost', 8003)]}

def create_app(name):
    app = FastAPI(title=f'RoomPlan — {name}', version='2.1.0')
    app.add_middleware(CORSMiddleware, allow_origins=[f'http://{host}:{port}' for host in ['localhost','127.0.0.1'] for port in [8000,8001,8002,8003]], allow_methods=['GET','POST'], allow_headers=['Content-Type'])
    @app.get('/health')
    def health():
        return {'status': 'ok', 'service': name, 'version': '2.1.0'}
    return app

def mount_frontend(app, service):
    from .documentation import configure
    configure(app, service)
    import json
    from fastapi.responses import HTMLResponse
    from fastapi.staticfiles import StaticFiles
    root = Path(__file__).resolve().parents[1] / 'web'
    app.mount('/static', StaticFiles(directory=root / 'shared'), name='static')
    app.mount('/assets', StaticFiles(directory=root / service), name='assets')
    @app.get('/', include_in_schema=False)
    def index():
        base = os.environ.get('ROOMPLAN_BASE_PATH', '').rstrip('/')
        html = (root / service / 'index.html').read_text(encoding='utf-8')
        html = html.replace('href="/static/', f'href="{base}/static/').replace('src="/static/', f'src="{base}/static/').replace('src="/assets/', f'src="{base}/assets/')
        config = '<script>window.ROOMPLAN_BASE_PATH=' + json.dumps(base) + ';</script>'
        return HTMLResponse(html.replace('</head>', config + '</head>'))

async def call(service, path, payload=None):
    try:
        async with httpx.AsyncClient(timeout=8, trust_env=False) as client:
            if payload is None:
                response = await client.get(URLS[service] + path)
            else:
                response = await client.post(URLS[service] + path, json=payload)
        if response.status_code in (404, 422, 503, 502):
            raise HTTPException(response.status_code, response.json().get('detail', 'Ошибка зависимого сервиса'))
        response.raise_for_status()
        return response.json()
    except httpx.RequestError as exc:
        raise HTTPException(503, f'Сервис {service} недоступен. Запустите его и повторите расчёт.') from exc
    except (httpx.HTTPStatusError, ValueError) as exc:
        raise HTTPException(502, f'Ошибка ответа сервиса {service}') from exc
