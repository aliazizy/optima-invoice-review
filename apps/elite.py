import os
from uuid import uuid4
import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv
from optima.models import Invoice

load_dotenv()
st.set_page_config(page_title='OptimaEllite', page_icon='🧾', layout='wide')
API = os.getenv('OPTIMA_API_URL', 'http://localhost:8000').rstrip('/')
st.title('OptimaEllite')
st.caption('Upload an invoice. Review every detail. Submit when ready.')
if os.getenv('OPTIMA_DEMO', 'false').lower() == 'true':
    st.warning('Demo mode: extraction returns sample data.')
if os.getenv('OPTIMA_DEMO', 'false').lower() == 'true' and 'draft' not in st.session_state:
    if st.button('Load sample invoice', type='secondary'):
        try:
            sample = b'SYNTHETIC RECEIPT - NOT FOR PAYMENT\nDemo Coffee Shop GBP 12.00'
            check_sample = requests.post(
                API + '/extract', files={'file': ('sample.txt', sample, 'text/plain')}, timeout=15)
            if not check_sample.ok:
                raise ValueError(f'API error {check_sample.status_code}')
            st.session_state.draft = check_sample.json()
            st.session_state.request_key = str(uuid4())
            st.rerun()
        except (requests.RequestException, ValueError) as exc:
            st.session_state.pop('draft', None)
            st.error(str(exc))
if 'success' in st.session_state:
    st.success(st.session_state.pop('success'))

def reset():
    for key in list(st.session_state):
        if key.startswith('draft') or key == 'request_key':
            del st.session_state[key]
    st.session_state['upload_version'] = st.session_state.get('upload_version', 0) + 1

def check(response):
    if not response.ok:
        raise ValueError(f'API error {response.status_code}: {response.text[:1000]}')
    return response.json()

upload = st.file_uploader('Receipt or invoice (maximum 15 MB)',
    type=['html', 'htm', 'pdf', 'txt', 'docx', 'png', 'jpg', 'jpeg', 'webp'],
    key=f"upload_{st.session_state.get('upload_version', 0)}", disabled='draft' in st.session_state)
st.caption('HTML files use static text and tables; scripts and external resources are not loaded.')
st.caption('Word files must be .docx. Export legacy .doc files as .docx or PDF.')
if st.button('Extract', disabled=upload is None or 'draft' in st.session_state, type='primary'):
    try:
        with st.spinner('Reading invoice…'):
            if upload.size > 15 * 1024 * 1024:
                raise ValueError('File exceeds 15 MB')
            st.session_state.draft = check(requests.post(API + '/extract',
                files={'file': (upload.name, upload.getvalue(), upload.type)}, timeout=120))
            st.session_state.request_key = str(uuid4())
        st.rerun()
    except (requests.RequestException, ValueError) as exc:
        st.error(str(exc))

if 'draft' in st.session_state:
    d = st.session_state.draft
    st.subheader('Review and edit')
    st.info('Verify the extracted values against the original. Line amounts and totals are editable independently.')
    with st.form('review'):
        left, right = st.columns(2)
        with left:
            vendor = st.text_input('Vendor', d['vendor'])
            number = st.text_input('Invoice number', d['invoice_number'])
            date = st.text_input('Invoice date (YYYY-MM-DD, or blank)', d.get('invoice_date') or '')
        with right:
            currency = st.text_input('Currency (ISO code)', d['currency'])
            subtotal = st.text_input('Subtotal', str(d['subtotal']))
            tax = st.text_input('Tax', str(d['tax']))
            total = st.text_input('Total', str(d['total']))
        frame = pd.DataFrame(d['items'], columns=['description','quantity','unit_price','amount'])
        for col in ['quantity','unit_price','amount']:
            frame[col] = pd.to_numeric(frame[col])
        items = st.data_editor(frame, num_rows='dynamic', hide_index=True, width='stretch')
        notes = st.text_area('Notes / extraction uncertainties', d['notes'])
        submit = st.form_submit_button('Submit confirmed invoice', type='primary')
        cancel = st.form_submit_button('Cancel')
    if cancel:
        reset()
        st.rerun()
    if submit:
        try:
            result = Invoice(vendor=vendor, invoice_number=number, invoice_date=date or None,
                currency=currency.strip().upper(), subtotal=subtotal, tax=tax, total=total,
                notes=notes, items=items.to_dict('records'))
            saved = check(requests.post(API + '/invoices', json=result.model_dump(mode='json'),
                headers={'Idempotency-Key': st.session_state.request_key}, timeout=30))
            reset()
            st.session_state.success = f"Invoice saved: {saved['id']}"
            st.rerun()
        except (ValueError, requests.RequestException) as exc:
            st.error(str(exc))
