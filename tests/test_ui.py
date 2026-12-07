from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_sample_review_requires_submit(monkeypatch):
    import requests
    from optima.models import Invoice
    calls = []
    sample = Invoice(vendor='Demo shop', total='12', notes='Synthetic demo', items=[]).model_dump(mode='json')
    class Response:
        ok = True
        status_code = 200
        def __init__(self, data): self.data = data
        def json(self): return self.data
    def post(url, **kwargs):
        calls.append((url, kwargs))
        return Response(sample if url.endswith('/extract') else {'id': 'synthetic-saved-id', **kwargs['json']})
    monkeypatch.setenv('OPTIMA_DEMO', 'true')
    monkeypatch.setattr(requests, 'post', post)
    app = AppTest.from_file(str(Path('apps/elite.py').resolve()), default_timeout=15).run()
    assert not app.exception
    next(b for b in app.button if b.label == 'Load sample invoice').click().run()
    assert not app.exception
    assert len(calls) == 1 and calls[0][0].endswith('/extract')
    next(t for t in app.text_input if t.label == 'Vendor').set_value('Reviewed demo vendor')
    next(b for b in app.button if b.label == 'Submit confirmed invoice').click().run()
    assert not app.exception
    assert len(calls) == 2 and calls[1][0].endswith('/invoices')
    assert calls[1][1]['json']['vendor'] == 'Reviewed demo vendor'
    assert calls[1][1]['headers']['Idempotency-Key']
    assert app.success


def test_cancel_sample_does_not_save(monkeypatch):
    import requests
    from optima.models import Invoice
    calls = []
    class Response:
        ok = True
        def json(self): return Invoice(vendor='Demo shop', total='12').model_dump(mode='json')
    def post(url, **kwargs):
        calls.append(url)
        return Response()
    monkeypatch.setenv('OPTIMA_DEMO', 'true')
    monkeypatch.setattr(requests, 'post', post)
    app = AppTest.from_file(str(Path('apps/elite.py').resolve()), default_timeout=15).run()
    next(b for b in app.button if b.label == 'Load sample invoice').click().run()
    next(b for b in app.button if b.label == 'Cancel').click().run()
    assert not app.exception
    assert len(calls) == 1 and calls[0].endswith('/extract')
    assert 'draft' not in app.session_state
