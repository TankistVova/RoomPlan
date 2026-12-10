from decimal import Decimal, ROUND_CEILING
from fastapi import HTTPException
from uuid import UUID
from .common import MaterialRequest, FromRoom, SavedGeometry, call, create_app, mount_frontend
from . import storage

app = create_app('Расчёт материалов')

@app.post('/materials/calculate')
def calculate(data: MaterialRequest):
    area = Decimal(str(data.area))
    required = area * (1 + Decimal(str(data.waste_percent)) / 100)
    coverage = Decimal(str(data.coverage_per_package))
    packages = int((required / coverage).to_integral_value(rounding=ROUND_CEILING))
    result = {'material_type': data.material_type, 'area': data.area, 'required_area': float(required),
            'packages': packages, 'purchased_area': float(packages * coverage),
            'leftover_area': float(packages * coverage - area)}
    labels = {'laminate':'Ламинат','tile':'Плитка','wallpaper':'Обои','paint':'Краска','glass':'Стекло'}
    title = f'{labels[data.material_type]} — {packages} уп./лист., {data.area:g} м²'
    result['record_id'] = storage.save('materials', 'materials', title, data.model_dump(), result)
    return result

@app.get('/materials/calculations')
def calculations():
    return {'records': storage.list_records('materials')}

@app.get('/materials/calculations/{record_id}')
def calculation(record_id: UUID):
    return storage.get('materials', record_id)

@app.get('/materials/geometry')
async def geometry_records():
    return await call('geometry', '/geometry/calculations')

@app.get('/materials/geometry/{record_id}')
async def geometry_record(record_id: UUID):
    return await call('geometry', f'/geometry/calculations/{record_id}')

@app.post('/materials/from-saved')
async def from_saved(data: SavedGeometry):
    record = await call('geometry', f'/geometry/calculations/{data.geometry_id}')
    is_glass = record['kind'] == 'glass'
    if (data.surface == 'glass') != is_glass:
        raise HTTPException(422, 'Выбранная поверхность не соответствует расчёту. Для остекления выберите стекло.')
    if is_glass and data.material_type != 'glass':
        raise HTTPException(422, 'Для сохранённого остекления выберите материал «Листовое стекло».')
    result = record['result']
    area = result['glass_area'] if is_glass else result[data.surface + '_area']
    materials = calculate(MaterialRequest(**data.model_dump(exclude={'geometry_id','surface'}), area=area))
    return {'glass' if is_glass else 'geometry': result, 'materials': materials,
            'source_id': record['id'], 'source_title': record['title'],
            'trace': ['2 → 1: загрузка сохранённого расчёта площади']}

@app.post('/materials/from-room')
async def from_room(data: FromRoom):
    geometry = await call('geometry', '/geometry/calculate', data.room.model_dump())
    request = MaterialRequest(**data.model_dump(exclude={'room','surface'}), area=geometry[data.surface + '_area'])
    return {'geometry': geometry, 'materials': calculate(request), 'trace': ['2 → 1: площадь помещения']}

mount_frontend(app, 'materials')
