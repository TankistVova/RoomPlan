# Руководство по Swagger UI

FastAPI автоматически формирует OpenAPI. Набор маршрутов у каждого из трёх сервисов отдельный; документация первого сервиса не объединяет остальные.

## Настройка

В `services/common.py` создаётся FastAPI. Вызов `configure(app, service)` из `services/documentation.py` выполняется после регистрации API-маршрутов. Он задаёт русские заголовки и описания, теги, пояснения ошибок, схемы и примеры основных ответов. Модели Pydantic автоматически передают типы, обязательные поля, ограничения и вложенные структуры в OpenAPI. Описания свойств дополняются на русском языке при генерации схемы; вычислительный код не меняется.

Параметры Swagger UI: `displayRequestDuration=True`, `filter=True`, `docExpansion=list`, `defaultModelsExpandDepth=1`. Схема кэшируется FastAPI после первого обращения. Публичный путь за прокси задаётся через `--root-path`, чтобы Try it out использовал правильный адрес.

## Проверка

1. Запустите три сервиса и откройте http://127.0.0.1:8001/docs.
2. Раскройте POST `/geometry/calculate`. Проверьте русское описание, Request body, Responses и модель Room в разделе Schemas.
3. Нажмите Try it out, введите `{"length":5,"width":4,"height":2.7}` и Execute. Ответ: HTTP 200, площадь 20 м² и UUID нового расчёта.
4. Скопируйте record_id. В http://127.0.0.1:8002/docs вызовите POST `/materials/from-saved`, передав этот UUID, surface=floor, coverage_per_package=2.5, waste_percent=10. Должно получиться 9 упаковок.
5. Передайте UUID материалов в POST `/cost/from-saved` третьего сервиса с price_per_package=1200 и discount_percent=5. Получится 10 260 ₽.
6. Проверьте отрицательную длину: POST `/geometry/calculate` с `{"length":-1,"width":4}` возвращает 422 и detail.

Examples в Responses показывают иллюстрацию контракта, а не последний ответ сервера. UUID в примерах не являются существующими записями. Реальный ответ появляется в Server response после Execute. POST создаёт запись в базе.

## Схемы без запущенного сервера

В `docs/openapi-geometry.json`, `openapi-materials.json`, `openapi-cost.json` находятся экспортированные схемы из текущего кода. Их можно импортировать в совместимый просмотрщик OpenAPI. Для исполнения запросов всё равно нужен работающий сервер.
