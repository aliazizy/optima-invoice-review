import logging
from typing import Annotated, Literal
from datetime import date
from decimal import Decimal
from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile, HTTPException, Header, Query
from optima import db
from optima.models import Invoice
from optima.extraction import extract, MAX_BYTES

load_dotenv()
app = FastAPI(title='Optima Invoice API', version='0.1.0')
logger = logging.getLogger(__name__)

@app.get('/health')
def health():
    return {'status': 'ok'}

@app.post('/extract', response_model=Invoice)
def extract_invoice(file: UploadFile = File(...)):
    try:
        data = file.file.read(MAX_BYTES + 1)
        return extract(file.filename or '', data)
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        logger.exception('Invoice extraction failed')
        raise HTTPException(502, 'Extraction failed. Check file format and server configuration, then retry.') from exc

@app.post('/invoices', status_code=201)
def create_invoice(invoice: Invoice, idempotency_key: Annotated[str | None, Header(max_length=200)] = None):
    try:
        return db.save(invoice, idempotency_key)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

@app.get('/invoices')
def invoices(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
             search: str = Query('', max_length=500), vendor: str = Query('', max_length=500),
             currency: str = Query('', max_length=3), date_from: date | None = None,
             date_to: date | None = None, min_total: Decimal | None = Query(None, ge=0),
             max_total: Decimal | None = Query(None, ge=0),
             sort_by: Literal['created_at', 'vendor', 'invoice_number', 'invoice_date', 'total'] = 'created_at',
             direction: Literal['asc', 'desc'] = 'desc'):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, 'Start date must be before end date')
    if min_total is not None and max_total is not None and min_total > max_total:
        raise HTTPException(422, 'Minimum total must not exceed maximum total')
    return db.list_invoices(limit, offset, search, vendor, currency, date_from, date_to,
                            min_total, max_total, sort_by, direction)

@app.get('/invoices/{identifier}')
def invoice(identifier: str):
    result = db.get_invoice(identifier)
    if result is None:
        raise HTTPException(404, 'Invoice not found')
    return result
