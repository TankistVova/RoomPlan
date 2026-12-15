# RoomPlan — Геометрия и окна

## Назначение

Микросервис рассчитывает: площадь пола, потолка и стен, периметр, площадь и масса стекла, теплопередача и стоимость остекления. Целевая аудитория: пользователи, вводящие размеры помещения или окон.

## Доступ

- Интерфейс: http://31.57.20.165/geometry/
- Swagger: http://31.57.20.165/geometry/docs
- OpenAPI: http://31.57.20.165/geometry/openapi.json

## Ответственность и интеграция

Сервис 2 запрашивает у этого сервиса геометрию. Этот сервис получает готовую смету у сервиса 3 и температуру у Open-Meteo. Другие сервисы не читают его базу напрямую.

## Технологии

Python 3.11+, FastAPI, Pydantic, Uvicorn, HTTPX; основной модуль `services/geometry.py`. Данные в SQLite `geometry.sqlite3`: по умолчанию в `.data`, на VPS — в `/var/lib/roomplan/geometry`. Фронтенд — `web/geometry` и общие файлы `web/shared`.

## Маршруты

| Метод | Внутренний путь | Назначение |
|---|---|---|
| GET | `/health` | Проверить работоспособность |
| POST | `/geometry/calculate` | Выполнить самостоятельный расчёт |
| POST | `/geometry/glass` | Рассчитать площадь и массу стекла |
| GET | `/geometry/calculations` | Получить список сохранённых расчётов |
| GET | `/geometry/calculations/{record_id}` | Получить сохранённый расчёт по UUID |
| GET | `/geometry/quotes` | Запросить список смет у сервиса 3 |
| GET | `/geometry/quotes/{record_id}` | Запросить готовую смету у сервиса 3 |
| GET | `/geometry/locations` | Найти город через Open-Meteo |
| POST | `/geometry/thermal` | Рассчитать теплопередачу с учётом погоды |
| POST | `/geometry/glazing-estimate` | Рассчитать стоимость замены стекла |

Публичный адрес состоит из префикса `/geometry` и внутреннего пути: например, `http://31.57.20.165/geometry/geometry/calculate`. В Swagger этот префикс добавляется автоматически.

## Пример самостоятельного расчёта

POST `/geometry/calculate`:
```json
{"length":6,"width":4,"height":2.7,"openings_area":3}
```
HTTP 200: floor_area=24; walls_area=51; perimeter=20; record_id — UUID новой записи.

## Запуск

Из корня репозитория один раз установите зависимости: Windows — `Setup.cmd`, macOS/Linux — `sh Setup-macOS.sh`.
Затем Windows: `.venv\Scripts\python.exe run.py geometry`; macOS/Linux: `.venv/bin/python run.py geometry`.
Процесс слушает порт 8001. Для совместных режимов запускайте все три сервиса через `Start.cmd` или `sh Start-macOS.sh`. Для собственных формул достаточно этого сервиса.

## Конфигурация

`ROOMPLAN_DATA_DIR` — каталог своей базы; `ROOMPLAN_BASE_PATH=/geometry` — префикс фронтенда на сервере; Uvicorn `--root-path /geometry` — префикс Swagger. `GEOMETRY_URL`, `MATERIALS_URL`, `COST_URL` задают адреса зависимостей.

## Ошибки и ограничения

422 — некорректные параметры, 404 — отсутствующая запись; 503/502 в совместных режимах — недоступная зависимость/неверный ответ. `/health` проверяет только текущий сервис. Учебная оценка не заменяет спецификацию производителя.

## Проверки

Контрольный сценарий: комната 6 × 4 × 2,7 м, проёмы 3 м² → 24 м² пола → 11 упаковок → смета 18 240 ₽ с работами и доставкой. Подробный протокол находится в отчёте ПР6.

[Общий запуск проекта](../../README.md) · [Swagger и формат запросов](../SWAGGER.md)
