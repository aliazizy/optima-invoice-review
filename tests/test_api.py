import sqlite3
import io
from docx import Document
import pytest
from fastapi.testclient import TestClient
from optima.api import app
from optima.extraction import document_part

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('OPTIMA_DB', str(tmp_path / 'test.db'))
    monkeypatch.setenv('OPTIMA_DEMO', 'true')
    return TestClient(app)

PAYLOAD = {'vendor':'Shop', 'total':'12.00', 'items':[
    {'description':'Coffee','quantity':'2','unit_price':'6.00','amount':'12.00'}]}

def test_save_list_detail_and_retry(client):
    headers = {'Idempotency-Key':'one'}
    r = client.post('/invoices', json=PAYLOAD, headers=headers)
    assert r.status_code == 201
    invoice = r.json()
    assert client.post('/invoices', json=PAYLOAD, headers=headers).json()['id'] == invoice['id']
    assert len(client.get('/invoices').json()) == 1
    assert client.get('/invoices/' + invoice['id']).json()['items'][0]['amount'] == '12.00'
    assert client.post('/invoices', json={**PAYLOAD, 'vendor':'Other'}, headers=headers).status_code == 409
    assert client.get('/invoices/missing').status_code == 404

def test_invalid_invoice(client):
    assert client.post('/invoices', json={**PAYLOAD, 'total':'-1'}).status_code == 422
    assert client.post('/invoices', json={'currency':'bad'}).status_code == 422
    assert client.get('/invoices?limit=999999').status_code == 422

def test_extract_does_not_save(client):
    r = client.post('/extract', files={'file':('receipt.txt', b'Coffee 12.00', 'text/plain')})
    assert r.status_code == 200
    assert r.json()['vendor'] == 'Demo shop'
    assert client.get('/invoices').json() == []
    assert client.post('/extract', files={'file':('x.exe', b'bad')}).status_code == 422
    assert client.post('/extract', files={'file':('x.txt', b'')}).status_code == 422

def test_docx_and_utf8():
    doc = Document()
    doc.add_paragraph('Invoice 123')
    table = doc.add_table(rows=1, cols=2)
    table.cell(0,0).text = 'Coffee'
    table.cell(0,1).text = '12.00'
    output = io.BytesIO()
    doc.save(output)
    assert 'Coffee | 12.00' in document_part('x.docx', output.getvalue()).text
    assert document_part('x.txt', b'\xef\xbb\xbfReceipt').text == 'Receipt'

def test_gemini_structured_response(monkeypatch):
    from types import SimpleNamespace
    from optima import extraction
    monkeypatch.setenv('OPTIMA_DEMO', 'false')
    monkeypatch.setenv('GEMINI_API_KEY', 'test-only')
    captured = {}
    class FakeClient:
        def __init__(self, **kwargs):
            self.models = self
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def generate_content(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(text='{"vendor":"Extracted shop","total":"12.00"}')
    monkeypatch.setattr(extraction.genai, 'Client', FakeClient)
    result = extraction.extract('invoice.txt', b'Invoice total 12.00')
    assert result.vendor == 'Extracted shop'
    assert captured['config'].response_schema is extraction.ExtractedInvoice

def test_search_filters_and_global_sort(client):
    for vendor, total, date, currency in [('Zebra', '9', '2026-01-01', 'GBP'),
                                           ('Alpha', '100', '2026-02-01', 'GBP'),
                                           ('Beta', '20', '2026-03-01', 'EUR')]:
        assert client.post('/invoices', json={**PAYLOAD, 'vendor':vendor, 'total':total,
            'invoice_date':date,'currency':currency}).status_code == 201
    assert client.get('/invoices?search=coffee').json().__len__() == 3
    assert client.get('/invoices?search=alpha').json()[0]['vendor'] == 'Alpha'
    assert client.get('/invoices?search=%25').json() == []
    assert [r['vendor'] for r in client.get('/invoices?sort_by=total&direction=asc&limit=2').json()] == ['Zebra','Beta']
    assert client.get('/invoices?sort_by=total&direction=asc&limit=2&offset=2').json()[0]['vendor'] == 'Alpha'
    assert len(client.get('/invoices?currency=GBP&min_total=10&max_total=150').json()) == 1
    assert client.get('/invoices?vendor=alp&date_from=2026-02-01&date_to=2026-02-28').json()[0]['vendor'] == 'Alpha'
    assert client.get('/invoices?min_total=100&max_total=1').status_code == 422
    assert client.get('/invoices?sort_by=payload').status_code == 422

@pytest.mark.parametrize('extension', ['html', 'htm', 'HTML'])
def test_html_extract(client, extension):
    data = b'''<!doctype html><html><head><title>Not invoice content</title>
    <style>body { color: red; }</style></head><body><h1>Shop &amp; Co</h1>
    <script>SECRET_SCRIPT</script><iframe src="https://example.invalid">FRAME</iframe>
    <table><tr><th>Item</th><th>Qty</th><th>Amount</th></tr>
    <tr><td>Coffee</td><td>2</td><td>12.00</td></tr></table><p>Total GBP 12.00</p></body></html>'''
    part = document_part('invoice.' + extension, data)
    assert 'Shop & Co' in part.text
    assert 'Coffee | 2 | 12.00' in part.text
    assert 'SECRET_SCRIPT' not in part.text and 'FRAME' not in part.text
    assert 'Not invoice content' not in part.text and 'color: red' not in part.text
    assert client.post('/extract', files={'file':('invoice.'+extension, data, 'text/html')}).status_code == 200
    assert client.get('/invoices').json() == []

def test_html_encoding_and_empty(client):
    text = '<html><head><meta charset="windows-1252"></head><body><p>Caf\u00e9 total \u00a312.00</p></body></html>'
    assert 'Caf\u00e9 total \u00a312.00' in document_part('invoice.htm', text.encode('cp1252')).text
    for content in [b'<html><head><script>bad()</script></head><body></body></html>', b'<html><body><img src="https://example.invalid/invoice.png"></body></html>']:
        response = client.post('/extract', files={'file':('invoice.html',content,'text/html')})
        assert response.status_code == 422
        assert 'no readable text' in response.json()['detail']

def test_checked_in_synthetic_html_fixture():
    from pathlib import Path
    files = list(Path('examples').glob('*.html'))
    assert files, 'The public demonstration must ship a synthetic HTML fixture'
    for file in files:
        text = document_part(file.name, file.read_bytes()).text
        assert 'SYNTHETIC INVOICE' in text and 'TOTAL GBP' in text
        assert 'NOT FOR PAYMENT' in text
        assert 'font:' not in text


def test_synthetic_invoice_payload(client):
    import json
    from pathlib import Path
    payload = json.loads(Path('examples/invoice.json').read_text())
    headers = {'Idempotency-Key': 'checked-in-sample'}
    first = client.post('/invoices', json=payload, headers=headers)
    assert first.status_code == 201
    assert first.json()['total'] == '12.00'
    assert client.post('/invoices', json=payload, headers=headers).json()['id'] == first.json()['id']
