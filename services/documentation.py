"""Русская документация OpenAPI; вычисления и HTTP-контракты не меняются."""
from fastapi.openapi.utils import get_openapi
from fastapi.routing import APIRoute

UUID = '00000000-0000-0000-0000-000000000001'
ROOM = {'floor_area':20,'ceiling_area':20,'walls_area':48.6,'gross_walls_area':48.6,'perimeter':18,'record_id':UUID}
MATERIAL = {'material_type':'laminate','area':20,'required_area':22,'packages':9,'purchased_area':22.5,'leftover_area':2.5,'record_id':UUID}
COST = {'packages':9,'materials_before_discount':10800,'discount_amount':540,'materials_cost':10260,'labor_cost':0,'delivery_cost':0,'total':10260,'budget':None,'budget_remaining':None,'within_budget':None,'record_id':UUID}
DETAILS = {
 'calculate':('Выполнить самостоятельный расчёт','Не обращается к другим микросервисам. Успешный результат сохраняется в собственной базе SQLite.'),
 'calculations':('Получить список сохранённых расчётов','Возвращает до 100 последних записей собственной базы, начиная с новых.'),
 'calculation':('Получить сохранённый расчёт по UUID','Возвращает исходные параметры и результат. Несуществующий UUID: 404; неверный формат UUID: 422.'),
 'from_saved':('Рассчитать по сохранённым данным другого сервиса','Передайте UUID существующего расчёта. Сервер сам получает площадь или количество упаковок через HTTP; повторный ввод этих значений не нужен.'),
 'from_room':('Получить площадь и рассчитать материалы','Сервис 2 обращается к сервису 1 с размерами помещения и округляет количество упаковок вверх.'),
 'from_materials':('Получить количество материала и рассчитать стоимость','Сервис 3 запрашивает сервис 2 по готовой площади, затем применяет скидку, работы и доставку.'),
 'estimate':('Рассчитать смету по размерам комнаты','Последовательность запросов: сервис 3 → сервис 2 → сервис 1. Возвращает геометрию, материалы и стоимость.'),
 'glass_calculate':('Рассчитать площадь и массу стекла','Размеры без рам. Площадь материала учитывает число стёкол; площадь остекления — только размер и количество окон.'),
 'thermal':('Рассчитать теплопередачу с учётом погоды','Q = U × площадь остекления × разность температур. Open-Meteo вызывается сервером. Кэш 10 минут. Резерв используется только при явно заданном fallback_temperature.'),
 'locations':('Найти город через Open-Meteo','Поиск по названию на русском языке; возвращает регион, страну и координаты. Минимум две буквы.'),
 'glazing_estimate':('Рассчитать стоимость замены стекла','Сервис 1 рассчитывает площадь и обращается к сервису 3, который получает количество листов у сервиса 2. Раскрой не оптимизируется.'),
 'quotes':('Запросить список смет у сервиса 3','Первый сервис загружает сохранённые сметы третьего сервиса через HTTP.'),
 'quote':('Запросить готовую смету у сервиса 3','Первый сервис получает результат по UUID, без повторного ввода цен и количества.'),
 'geometry_records':('Запросить список геометрии у сервиса 1','Сервис 2 загружает результаты сервиса 1.'),
 'geometry_record':('Запросить геометрию у сервиса 1 по UUID','Возвращает запись первого сервиса с исходными параметрами и рассчитанными площадями.'),
 'material_records':('Запросить список материалов у сервиса 2','Сервис 3 загружает готовые расчёты материалов.'),
 'material_record':('Запросить материалы у сервиса 2 по UUID','Возвращает запись второго сервиса с рассчитанным количеством упаковок.'),
 'health':('Проверить работоспособность','Проверяет только текущий процесс; не подтверждает доступность других сервисов или Open-Meteo.')
}
FIELDS = dict(length='Длина комнаты, м',width='Ширина комнаты или стекла, м',height='Высота комнаты или стекла, м',openings_area='Суммарная площадь проёмов в стенах, м²',area='Площадь поверхности, м²',coverage_per_package='Площадь покрытия одной упаковки или листа, м²',waste_percent='Запас материала, %',material_type='Материал: ламинат, плитка, обои, краска или стекло',price_per_package='Цена упаковки или листа, ₽',discount_percent='Скидка только на материал, %',labor_cost='Стоимость работ, ₽',delivery_cost='Стоимость доставки, ₽',budget='Бюджет, ₽; null отключает сравнение',packages='Количество упаковок или листов',geometry_id='UUID сохранённого результата сервиса геометрии',materials_id='UUID сохранённого результата сервиса материалов',surface='Поверхность: пол, потолок, стены или стекло',count='Количество одинаковых окон, шт.',panes='Количество стёкол в каждом окне, не камер',thickness_mm='Толщина одного стекла, мм',density_kg_m3='Плотность стекла, кг/м³',latitude='Широта, градусы',longitude='Долгота, градусы',outdoor_temperature='Наружная температура при ручном вводе, °C',fallback_temperature='Явно заданная резервная температура при ошибке API, °C',indoor_temperature='Температура внутри, °C',u_value='Коэффициент U всей конструкции, Вт/(м²·К)',source='Источник наружной температуры: Open-Meteo или ручной ввод',glass='Параметры остекления',windows='Группы окон одинаковых размеров',weather='Настройки получения температуры',room='Размеры помещения',materials='Параметры расчёта материалов')

def shape(value):
    if isinstance(value,dict):return {'type':'object','properties':{k:shape(v) for k,v in value.items()}}
    if isinstance(value,list):return {'type':'array','items':shape(value[0]) if value else {}}
    if value is None:return {'anyOf':[{'type':'number'},{'type':'null'}]}
    return {'type':'boolean' if isinstance(value,bool) else 'integer' if isinstance(value,int) else 'number' if isinstance(value,float) else 'string'}

def configure(app, service):
    app.description = ('RoomPlan — учебный калькулятор ремонта и остекления. Все величины задаются в метрах, площади — в м², цены — в рублях. '
        'У каждого сервиса отдельный интерфейс и SQLite. Зависимости вызываются через HTTP. Для Try it out используйте существующие UUID из списка расчётов. '
        'Методы POST создают сохранённые расчёты. Для облачного размещения используйте адрес из Servers: префикс прокси добавляется к пути операции.')
    app.swagger_ui_parameters={'displayRequestDuration':True,'docExpansion':'list','defaultModelsExpandDepth':1,'filter':True,'persistAuthorization':False}
    sample={'geometry':ROOM,'materials':MATERIAL,'cost':COST}[service]
    for route in app.routes:
        if not isinstance(route,APIRoute) or not route.include_in_schema:continue
        summary,description=DETAILS.get(route.name,(route.name,'Операция сервиса RoomPlan.'))
        route.summary=summary;route.description=description;route.tags=[service if route.name!='health' else 'Состояние']
        route.responses.update({404:{'description':'Сохранённый расчёт не найден'},422:{'description':'Параметры не прошли проверку'},502:{'description':'Некорректный ответ зависимого сервиса'},503:{'description':'Зависимый сервис или Open-Meteo недоступен'}} if route.name!='health' else {})
        if route.name=='calculate':example=sample
        elif route.name=='health':example={'status':'ok','service':app.title.removeprefix('RoomPlan — '),'version':'2.1.0'}
        elif route.name=='from_saved':example={'geometry':ROOM,'materials':MATERIAL,'source_id':UUID,'source_title':'Комната 5 × 4 × 2.7 м','trace':['2 → 1: загрузка сохранённого расчёта площади']} if service=='materials' else {'materials':MATERIAL,'cost':COST,'source_id':UUID,'source_title':'Ламинат — 9 упаковок','trace':['3 → 2: загрузка сохранённого количества материала']}
        else:continue
        route.responses[200]={'description':'Успешный результат; UUID в примере условный','content':{'application/json':{'schema':shape(example),'example':example}}}
    def schema():
        if app.openapi_schema:return app.openapi_schema
        result=get_openapi(title=app.title,version=app.version,description=app.description,routes=app.routes,servers=app.servers)
        for model in result.get('components',{}).get('schemas',{}).values():
            for name,prop in model.get('properties',{}).items():
                if name in FIELDS:prop['description']=FIELDS[name]
        for path,item in result['paths'].items():
            for op in item.values():
                for param in op.get('parameters',[]):param['description']='Поисковое название города (от 2 до 100 символов)' if param['name']=='q' else 'UUID существующего сохранённого расчёта'
        app.openapi_schema=result
        return result
    app.openapi=schema
