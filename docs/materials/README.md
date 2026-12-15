# RoomPlan — Материалы

## Назначение

Микросервис рассчитывает: расход с запасом, число упаковок или листов с округлением вверх, площадь покупки и остаток. Целевая аудитория: пользователи, планирующие закупку отделочных материалов.

## Доступ

- Интерфейс: http://31.57.20.165/materials/
- Swagger: http://31.57.20.165/materials/docs
- OpenAPI: http://31.57.20.165/materials/openapi.json

## Ответственность и интеграция

Получает площадь из сервиса 1 через HTTP; сервис 3 получает здесь готовое количество упаковок. Другие сервисы не читают его базу напрямую.

## Технологии

Python 3.11+, FastAPI, Pydantic, Uvicorn, HTTPX; основной модуль `services/materials.py`. Данные в SQLite `materials.sqlite3`: по умолчанию в `.data`, на VPS — в `/var/lib/roomplan/materials`. Фронтенд — `web/materials` и общие файлы `web/shared`.

## Маршруты

| Метод | Внутренний путь | Назначение |
|---|---|---|
| GET | `/health` | Проверить работоспособность |
| POST | `/materials/calculate` | Выполнить самостоятельный расчёт |
| GET | `/materials/calculations` | Получить список сохранённых расчётов |
| GET | `/materials/calculations/{record_id}` | Получить сохранённый расчёт по UUID |
| GET | `/materials/geometry` | Запросить список геометрии у сервиса 1 |
| GET | `/materials/geometry/{record_id}` | Запросить геометрию у сервиса 1 по UUID |
| POST | `/materials/from-saved` | Рассчитать по сохранённым данным другого сервиса |
| POST | `/materials/from-room` | Получить площадь и рассчитать материалы |

Публичный адрес состоит из префикса `/materials` и внутреннего пути: например, `http://31.57.20.165/materials/materials/calculate`. В Swagger этот префикс добавляется автоматически.

## Пример самостоятельного расчёта

POST `/materials/calculate`:
```json
{"area":24,"coverage_per_package":2.5,"waste_percent":10}
```
HTTP 200: required_area=26.4; packages=11; purchased_area=27.5; record_id — UUID новой записи.

## Запуск

Из корня репозитория один раз установите зависимости: Windows — `Setup.cmd`, macOS/Linux — `sh Setup-macOS.sh`.
Затем Windows: `.venv\Scripts\python.exe run.py materials`; macOS/Linux: `.venv/bin/python run.py materials`.
Процесс слушает порт 8002. Для совместных режимов запускайте все три сервиса через `Start.cmd` или `sh Start-macOS.sh`. Для собственных формул достаточно этого сервиса.

## Конфигурация

`ROOMPLAN_DATA_DIR` — каталог своей базы; `ROOMPLAN_BASE_PATH=/materials` — префикс фронтенда на сервере; Uvicorn `--root-path /materials` — префикс Swagger. `GEOMETRY_URL`, `MATERIALS_URL`, `COST_URL` задают адреса зависимостей.

## Ошибки и ограничения

422 — некорректные параметры, 404 — отсутствующая запись; 503/502 в совместных режимах — недоступная зависимость/неверный ответ. `/health` проверяет только текущий сервис. Учебная оценка не заменяет спецификацию производителя.

## Проверки

Контрольный сценарий: комната 6 × 4 × 2,7 м, проёмы 3 м² → 24 м² пола → 11 упаковок → смета 18 240 ₽ с работами и доставкой. Подробный протокол находится в отчёте ПР6.

[Общий запуск проекта](../../README.md) · [Swagger и формат запросов](../SWAGGER.md)
