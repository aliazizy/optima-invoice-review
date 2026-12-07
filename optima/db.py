from contextlib import contextmanager
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
from optima.models import Invoice

@contextmanager
def connect():
    path = Path(os.getenv('OPTIMA_DB', 'data/optima.db'))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('''CREATE TABLE IF NOT EXISTS invoices (
        id TEXT PRIMARY KEY, created_at TEXT NOT NULL, request_key TEXT UNIQUE,
        payload TEXT NOT NULL)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS line_items (
        invoice_id TEXT NOT NULL REFERENCES invoices(id), position INTEGER NOT NULL,
        description TEXT NOT NULL, quantity TEXT NOT NULL, unit_price TEXT NOT NULL,
        amount TEXT NOT NULL, PRIMARY KEY(invoice_id, position))''')
    try:
        with conn:
            yield conn
    finally:
        conn.close()

def save(invoice: Invoice, key: str | None):
    payload = invoice.model_dump_json()
    with connect() as conn:
        if key:
            row = conn.execute('SELECT * FROM invoices WHERE request_key=?', (key,)).fetchone()
            if row:
                if json.loads(row['payload']) != json.loads(payload):
                    raise ValueError('Idempotency key already used for different invoice data')
                return decode(row)
        identifier = str(uuid4())
        created = datetime.now(timezone.utc).isoformat()
        try:
            conn.execute('INSERT INTO invoices VALUES (?, ?, ?, ?)', (identifier, created, key, payload))
            conn.executemany('INSERT INTO line_items VALUES (?, ?, ?, ?, ?, ?)', [
                (identifier, i, x.description, str(x.quantity), str(x.unit_price), str(x.amount))
                for i, x in enumerate(invoice.items)])
        except sqlite3.IntegrityError:
            if key:
                row = conn.execute('SELECT * FROM invoices WHERE request_key=?', (key,)).fetchone()
                if row and json.loads(row['payload']) == json.loads(payload):
                    return decode(row)
            raise ValueError('Conflicting invoice submission')
    return dict(id=identifier, created_at=created, **invoice.model_dump(mode='json'))

def decode(row):
    return dict(id=row['id'], created_at=row['created_at'], **json.loads(row['payload']))

def list_invoices(limit=100, offset=0, search='', vendor='', currency='', date_from=None,
                  date_to=None, min_total=None, max_total=None, sort_by='created_at', direction='desc'):
    columns = {'created_at': 'created_at', 'vendor': "json_extract(payload, '$.vendor') COLLATE NOCASE",
               'invoice_number': "json_extract(payload, '$.invoice_number') COLLATE NOCASE",
               'invoice_date': "json_extract(payload, '$.invoice_date')",
               'total': "CAST(json_extract(payload, '$.total') AS NUMERIC)"}
    order = columns.get(sort_by, columns['created_at'])
    clauses, args = [], []
    def contains(value):
        return '%' + value.replace('!', '!!').replace('%', '!%').replace('_', '!_') + '%'
    if search:
        clauses.append("(payload LIKE ? ESCAPE '!' OR id LIKE ? ESCAPE '!')")
        args.extend([contains(search)] * 2)
    if vendor:
        clauses.append("json_extract(payload, '$.vendor') LIKE ? ESCAPE '!'")
        args.append(contains(vendor))
    if currency:
        clauses.append("json_extract(payload, '$.currency') = ?")
        args.append(currency.upper())
    for value, op in [(date_from, '>='), (date_to, '<=')]:
        if value is not None:
            clauses.append(f"json_extract(payload, '$.invoice_date') {op} ?")
            args.append(str(value))
    for value, op in [(min_total, '>='), (max_total, '<=')]:
        if value is not None:
            clauses.append(f"CAST(json_extract(payload, '$.total') AS NUMERIC) {op} ?")
            args.append(str(value))
            clauses[-1] = clauses[-1].replace(f'{op} ?', f'{op} CAST(? AS NUMERIC)')
    where = (' WHERE ' + ' AND '.join(clauses)) if clauses else ''
    ordering = 'ASC' if direction == 'asc' else 'DESC'
    with connect() as conn:
        return [decode(r) for r in conn.execute(
            f'SELECT * FROM invoices{where} ORDER BY {order} {ordering}, id ASC LIMIT ? OFFSET ?',
            [*args, limit, offset])]

def get_invoice(identifier):
    with connect() as conn:
        row = conn.execute('SELECT * FROM invoices WHERE id=?', (identifier,)).fetchone()
        return decode(row) if row else None
