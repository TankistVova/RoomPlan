from fastapi import HTTPException, Query
from uuid import UUID
from .common import Room, Glass, Thermal, GlazingEstimate, call, create_app, mount_frontend
from . import weather
from . import storage

app = create_app('Геометрия помещения')

@app.post('/geometry/calculate')
def calculate(room: Room):
    perimeter = 2 * (room.length + room.width)
    result = {'floor_area': room.length * room.width, 'ceiling_area': room.length * room.width,
            'walls_area': perimeter * room.height - room.openings_area,
            'gross_walls_area': perimeter * room.height, 'perimeter': perimeter}
    title = f'Комната {room.length:g} × {room.width:g} × {room.height:g} м'
    result['record_id'] = storage.save('geometry', 'room', title, room.model_dump(), result)
    return result

@app.post('/geometry/glass')
def glass_calculate(data: Glass):
    glazing_area = sum(w.width * w.height * w.count for w in data.windows)
    glass_area = sum(w.width * w.height * w.count * w.panes for w in data.windows)
    volume = sum(w.width * w.height * w.count * w.panes * w.thickness_mm / 1000 for w in data.windows)
    result = {'glazing_area': glazing_area, 'glass_area': glass_area, 'glass_volume': volume,
            'glass_mass_kg': volume * data.density_kg_m3, 'windows_count': sum(w.count for w in data.windows),
            'note': 'Размеры стеклянной части, без рам. Площадь стекла учитывает число стёкол, площадь остекления — нет.'}
    result['record_id'] = storage.save('geometry', 'glass', f'Остекление — {glass_area:g} м² стекла', data.model_dump(), result)
    return result

@app.get('/geometry/calculations')
def calculations():
    return {'records': storage.list_records('geometry')}

@app.get('/geometry/calculations/{record_id}')
def calculation(record_id: UUID):
    return storage.get('geometry', record_id)

@app.get('/geometry/quotes')
async def quotes():
    return await call('cost', '/cost/calculations')

@app.get('/geometry/quotes/{record_id}')
async def quote(record_id: UUID):
    record = await call('cost', f'/cost/calculations/{record_id}')
    return {'cost': record['result'], 'record_id': record['id'], 'source_title': record['title'],
            'trace': ['1 → 3: получение сохранённой сметы']}

@app.get('/geometry/locations')
async def locations(q: str = Query(min_length=2, max_length=100)):
    if len(q.strip()) < 2:
        raise HTTPException(422, 'Введите хотя бы две буквы города')
    return {'locations': await weather.cities(q.strip())}

@app.post('/geometry/thermal')
async def thermal(data: Thermal):
    glass = glass_calculate(data.glass)
    conditions = await weather.temperature(data.weather)
    delta = data.indoor_temperature - conditions['temperature']
    transfer = data.u_value * glass['glazing_area'] * delta
    return {'glass': glass, 'weather': conditions, 'indoor_temperature': data.indoor_temperature,
            'u_value': data.u_value, 'temperature_difference': delta, 'heat_loss_w': max(0, transfer),
            'heat_gain_w': max(0, -transfer), 'signed_heat_transfer_w': transfer,
            'formula': 'Q = U × площадь остекления × (T внутри − T снаружи)',
            'trace': ['1 → Open-Meteo: температура'] if conditions['source'] != 'manual' else [],
            'note': 'Учебная оценка теплопередачи через остекление при выбранных температурах. Без вентиляции, рам и солнечного нагрева. U задаётся для всей конструкции; число стёкол повторно не умножается.'}

@app.post('/geometry/glazing-estimate')
async def glazing_estimate(data: GlazingEstimate):
    glass = glass_calculate(data.glass)
    payload = data.model_dump(exclude={'glass', 'coverage_per_package', 'waste_percent'})
    payload['materials'] = {'area': glass['glass_area'], 'material_type': 'glass',
                            'coverage_per_package': data.coverage_per_package, 'waste_percent': data.waste_percent}
    result = await call('cost', '/cost/from-materials', payload)
    return {'glass': glass, 'materials': result['materials'], 'cost': result['cost'],
            'trace': ['1 → 3: стоимость остекления по готовой площади', *result.get('trace', [])],
            'note': 'Листы рассчитаны по площади с запасом. Раскрой, размеры заготовок и технологические отходы отдельно не оптимизируются.'}

mount_frontend(app, 'geometry')
