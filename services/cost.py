from decimal import Decimal, ROUND_HALF_UP, localcontext
from uuid import UUID
from .common import CostRequest, CostMaterials, Estimate, SavedMaterials, call, create_app, mount_frontend
from . import storage

app = create_app('Расчёт стоимости')

def money(value):
    return float(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

@app.post('/cost/calculate')
def calculate(data: CostRequest):
    with localcontext() as context:
        context.prec = 60
        result = calculate_cost(data)
        result['record_id'] = storage.save('cost', 'cost', f'Смета — {result["total"]:g} ₽, {data.packages} уп./лист.', data.model_dump(), result)
        return result

@app.get('/cost/calculations')
def calculations():
    return {'records': storage.list_records('cost')}

@app.get('/cost/calculations/{record_id}')
def calculation(record_id: UUID):
    return storage.get('cost', record_id)

@app.get('/cost/materials')
async def material_records():
    return await call('materials', '/materials/calculations')

@app.get('/cost/materials/{record_id}')
async def material_record(record_id: UUID):
    return await call('materials', f'/materials/calculations/{record_id}')

@app.post('/cost/from-saved')
async def from_saved(data: SavedMaterials):
    record = await call('materials', f'/materials/calculations/{data.materials_id}')
    materials = record['result']
    cost = calculate(CostRequest(**data.model_dump(exclude={'materials_id'}), packages=materials['packages']))
    return {'materials': materials, 'cost': cost, 'source_id': record['id'], 'source_title': record['title'],
            'trace': ['3 → 2: загрузка сохранённого количества материала']}

def calculate_cost(data: CostRequest):
    gross = (Decimal(data.packages) * Decimal(str(data.price_per_package))).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    discount = (gross * Decimal(str(data.discount_percent)) / 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    material = gross - discount
    labor = Decimal(str(data.labor_cost)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    delivery = Decimal(str(data.delivery_cost)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    total = material + labor + delivery
    remaining = None if data.budget is None else Decimal(str(data.budget)) - total
    return {'packages': data.packages, 'materials_before_discount': money(gross), 'discount_amount': money(discount),
            'materials_cost': money(material), 'labor_cost': money(labor), 'delivery_cost': money(delivery),
            'total': money(total), 'budget': data.budget, 'budget_remaining': None if remaining is None else money(remaining),
            'within_budget': None if remaining is None else remaining >= 0}

@app.post('/cost/from-materials')
async def from_materials(data: CostMaterials):
    materials = await call('materials', '/materials/calculate', data.materials.model_dump())
    cost = calculate(CostRequest(**data.model_dump(exclude={'materials'}), packages=materials['packages']))
    return {'materials': materials, 'cost': cost, 'trace': ['3 → 2: количество материала по готовой площади']}

@app.post('/cost/estimate')
async def estimate(data: Estimate):
    result = await call('materials', '/materials/from-room', data.materials.model_dump())
    result['cost'] = calculate(CostRequest(**data.model_dump(exclude={'materials'}), packages=result['materials']['packages']))
    result['trace'] = ['3 → 2: количество материала по размерам комнаты', *result.get('trace', [])]
    return result

mount_frontend(app, 'cost')
