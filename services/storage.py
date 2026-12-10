"""Each service owns its SQLite file. Other services read records through HTTP."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4
from contextlib import contextmanager
from fastapi import HTTPException

@contextmanager
def connect(service):
    root = Path(os.environ.get('ROOMPLAN_DATA_DIR', Path(__file__).resolve().parents[1] / '.data'))
    root.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(root / f'{service}.sqlite3', timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute('CREATE TABLE IF NOT EXISTS calculations (id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL, result TEXT NOT NULL)')
    try:
        with connection:
            yield connection
    finally:
        connection.close()

def save(service, kind, title, payload, result):
    record_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with connect(service) as connection:
        connection.execute('INSERT INTO calculations VALUES (?,?,?,?,?,?)',
                           (record_id, kind, title, created_at, json.dumps(payload, ensure_ascii=False), json.dumps(result, ensure_ascii=False, allow_nan=False)))
    return record_id

def list_records(service):
    with connect(service) as connection:
        rows = connection.execute('SELECT id,kind,title,created_at FROM calculations ORDER BY created_at DESC LIMIT 100').fetchall()
    return [dict(row) for row in rows]

def get(service, record_id):
    with connect(service) as connection:
        row = connection.execute('SELECT * FROM calculations WHERE id=?', (str(record_id),)).fetchone()
    if row is None:
        raise HTTPException(404, 'Расчёт не найден. Обновите список и выберите существующий расчёт.')
    return {**{key: row[key] for key in ('id', 'kind', 'title', 'created_at')},
            'input': json.loads(row['payload']), 'result': json.loads(row['result'])}
