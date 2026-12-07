import hashlib
import json
import os

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title='Optima Records', page_icon='📚', layout='wide')
API = os.getenv('OPTIMA_API_URL', 'http://localhost:8000').rstrip('/')
st.title('Invoice records')
st.caption('Search your invoices and click a row to view its details.')
search_col, refresh_col = st.columns([5, 1])
search = search_col.text_input('Search invoices', placeholder='Vendor, invoice number, item description or notes…')
refresh_col.button('Refresh', width='stretch')
with st.expander('Filters and sorting', expanded=True):
    a, b, c, d = st.columns(4)
    vendor = a.text_input('Vendor contains')
    currency = b.text_input('Currency', placeholder='e.g. GBP', max_chars=3).strip().upper()
    date_from = c.date_input('Invoice date from', value=None)
    date_to = d.date_input('Invoice date to', value=None)
    a, b, c, d = st.columns(4)
    minimum = a.number_input('Minimum total', min_value=0.0, value=None, step=10.0)
    maximum = b.number_input('Maximum total', min_value=0.0, value=None, step=10.0)
    sort_options = {'Newest saved': 'created_at', 'Vendor': 'vendor', 'Invoice number': 'invoice_number',
                    'Invoice date': 'invoice_date', 'Total': 'total'}
    sort_by = sort_options[c.selectbox('Sort by', list(sort_options))]
    direction = 'desc' if d.selectbox('Order', ['Descending', 'Ascending']) == 'Descending' else 'asc'
params = dict(search=search.strip(), vendor=vendor.strip(), currency=currency, sort_by=sort_by, direction=direction)
for key, value in [('date_from', date_from), ('date_to', date_to), ('min_total', minimum), ('max_total', maximum)]:
    if value is not None:
        params[key] = str(value)
signature = json.dumps(params, sort_keys=True)
if st.session_state.get('filter_signature') != signature:
    st.session_state.filter_signature = signature
    st.session_state.records_page = 1
page = st.number_input('Page', min_value=1, step=1, key='records_page')
try:
    response = requests.get(API + '/invoices', params={**params, 'limit': 51, 'offset': (page-1)*50}, timeout=15)
    if not response.ok:
        raise ValueError(response.json().get('detail', response.text))
    fetched = response.json()
    rows = fetched[:50]
    if not rows:
        st.info('No invoices match these filters.' if page == 1 else 'No more invoices. Go back a page or adjust the filters.')
    else:
        st.caption(f'Showing {(page-1)*50+1}–{(page-1)*50+len(rows)} invoices. '
                   + ('More results are available on the next page.' if len(fetched) > 50 else 'Last page.'))
        frame = pd.DataFrame([{k:r[k] for k in ['id','vendor','invoice_number','invoice_date','currency','total','created_at']} for r in rows])
        frame['total'] = pd.to_numeric(frame['total'])
        # Reset selection whenever the displayed row order changes, avoiding stale row indexes.
        table_key = 'invoice_cells_' + hashlib.sha256((signature + '|'.join(r['id'] for r in rows)).encode()).hexdigest()[:16]
        event = st.dataframe(frame, hide_index=True, width='stretch', on_select='rerun',
            selection_mode='single-cell', key=table_key,
            column_config={'id': st.column_config.TextColumn('Record ID'), 'vendor': 'Vendor',
                'invoice_number': 'Invoice number', 'invoice_date': 'Invoice date',
                'currency': 'Currency', 'total': 'Total', 'created_at': 'Saved at'})
        selected = [cell[0] for cell in event.selection.cells]
        if selected and selected[0] < len(rows):
            invoice = rows[selected[0]]
            st.divider()
            st.subheader(invoice['vendor'] or 'Unnamed vendor')
            st.caption(f"Invoice {invoice['invoice_number'] or '—'} · {invoice['invoice_date'] or 'No date'} · Record {invoice['id']}")
            a, b, c = st.columns(3)
            a.metric('Subtotal', f"{invoice['currency']} {invoice['subtotal']}")
            b.metric('Tax', f"{invoice['currency']} {invoice['tax']}")
            c.metric('Total', f"{invoice['currency']} {invoice['total']}")
            st.markdown('**Line items**')
            if invoice['items']:
                st.dataframe(invoice['items'], hide_index=True, width='stretch')
            else:
                st.info('This invoice has no line items.')
            if invoice['notes']:
                st.info(invoice['notes'])
            st.download_button('Download JSON', json.dumps(invoice, indent=2), f"invoice-{invoice['id']}.json", 'application/json')
        else:
            st.info('Click an invoice row above to view its line items and details here.')
except (requests.RequestException, ValueError) as exc:
    st.error(f'Cannot load invoices: {exc}')
