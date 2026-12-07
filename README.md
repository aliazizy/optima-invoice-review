# Optima - AI invoice extraction with human review

[![Tests](https://github.com/aliazizy/optima-invoice-review/actions/workflows/ci.yml/badge.svg)](https://github.com/aliazizy/optima-invoice-review/actions/workflows/ci.yml)

A portfolio project by [Ali Azizi](https://github.com/aliazizy).

A small document-processing application that turns an invoice or receipt into an **editable structured draft**, then saves it only after explicit submission.

**Python, FastAPI, Google Gemini, Streamlit, SQLite and a native Android client.** The project demonstrates the boundary between AI extraction and deterministic validation/persistence: the model proposes fields, the user checks them, and the API validates and stores the confirmed record.

## Screenshots

Actual local runs using synthetic data and mock extraction:

![Editable invoice review](docs/images/invoice-review.jpg)

![Saved invoice records](docs/images/invoice-records.jpg)

These screenshots demonstrate the UI flow, not live Gemini extraction accuracy.

## Contents

- [What it does](#what-it-does)
- [Quick start without an API key](#quick-start-without-an-api-key)
- [Use Gemini extraction](#use-gemini-extraction)
- [Review and save workflow](#review-and-save-workflow)
- [Architecture and project layout](#architecture-and-project-layout)
- [Configuration](#configuration)
- [API reference](#api-reference)
- [Supported documents](#supported-documents)
- [Validation and persistence](#validation-and-persistence)
- [Android client](#android-client)
- [Tests](#tests)
- [Azure hosting](#azure-hosting)
- [Security and limitations](#security-and-limitations)
- [Troubleshooting](#troubleshooting)
- [Licence](#licence)

## What it does

- **OptimaEllite:** upload a receipt/invoice, extract a draft, edit header fields and line items, then submit or cancel.
- **Records:** browse saved invoices; search/filter, sort and paginate on the server; inspect details and download individual records as JSON.
- **FastAPI:** separate extraction and storage endpoints with validation and optional idempotency keys.
- **Android:** take a receipt photo or upload a document, review/edit the draft and submit through the same API.
- **Demo mode:** exercise the workflow using labelled sample extraction without calling Gemini. Submitted demo invoices are still stored.

## Quick start without an API key

The automated setup is tested with **Python 3.12**. Clone this public source release first:

```sh
git clone https://github.com/aliazizy/optima-invoice-review.git
cd optima-invoice-review
```

Then, from the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock.txt
cp .env.example .env
```

On Windows, activate with `.venv\Scripts\Activate.ps1`. Edit `.env` for a credential-free run:

```dotenv
OPTIMA_DEMO=true
OPTIMA_API_URL=http://localhost:8000
OPTIMA_DB=data/optima.db
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
```

Start three terminals at the repository root. Activate the environment in each:

```sh
# Terminal 1: shared API
python -m uvicorn optima.api:app --reload --host 127.0.0.1 --port 8000
```

```sh
# Terminal 2: upload and review UI
python -m streamlit run apps/elite.py --server.port 8501
```

```sh
# Terminal 3: saved records UI
python -m streamlit run apps/records.py --server.port 8502
```

Open:

| Component | Local URL |
| --- | --- |
| Upload/review | http://localhost:8501 |
| Saved records | http://localhost:8502 |
| API docs | http://localhost:8000/docs |
| Health | http://localhost:8000/health |

Select **Load sample invoice** in demo mode, or upload [the included synthetic receipt](examples/receipt.txt) or [HTML invoice](examples/invoice.html). Demo mode returns the same labelled example rather than reading values from that file. It still validates file format/size and requires manual submission to save.

## Use Gemini extraction

Set `OPTIMA_DEMO=false` and a valid `GEMINI_API_KEY` in the API server's `.env` or environment, then restart the API. Set `GEMINI_MODEL` to a model available to your account that supports the document input and structured response used here. The configured default is `gemini-2.5-flash`; this README does not guarantee provider availability or quota.

The server sends a document part and an extraction instruction to Gemini, requests JSON constrained by `ExtractedInvoice`, then validates the response as an `Invoice`. The instruction treats document content as data, asks the model not to invent values, and preserves printed totals. These instructions reduce ambiguity; they do not guarantee correct extraction or defeat every prompt injection.

Live extraction sends uploaded content to Google and can incur charges. The model request has a 90-second SDK timeout; the Streamlit upload client allows 120 seconds for extraction. The offline test suite mocks provider calls.

## Review and save workflow

```mermaid
flowchart LR
    Upload[Upload document] --> Extract[Extract draft]
    Extract --> Review[User edits and checks values]
    Review -->|Cancel| Discard[Discard draft]
    Review -->|Submit| Validate[API validation]
    Validate --> Save[SQLite transaction]
    Save --> Records[Records UI and JSON export]
```

1. Upload a supported file and select **Extract**.
2. Compare the draft against the original, including vendor, invoice number/date, currency, subtotal, tax and total.
3. Correct uncertain fields and use the editable table to add/remove line items.
4. **Cancel** clears the draft without creating an invoice.
5. **Submit confirmed invoice** validates and saves the invoice and line items together.
6. Open Records to find the saved invoice. A failed submission leaves the UI draft available for retry.

Extraction is not approval: it never saves an invoice. The API does not require proof that a human actually reviewed a POST request, so this is an application/UI review workflow, not a server-enforced compliance approval system.

## Architecture and project layout

| Path | Responsibility |
| --- | --- |
| `optima/api.py` | HTTP endpoints, request validation and error mapping |
| `optima/extraction.py` | File preparation, Gemini extraction and demo provider |
| `optima/models.py` | Strict Pydantic invoice and line-item contracts |
| `optima/db.py` | SQLite schema, transactions, querying and idempotency |
| `apps/elite.py` | Upload, edit, submit and cancel UI |
| `apps/records.py` | Filtering, paging, detail inspection and JSON download |
| `android/` | Native Java Android client |
| `tests/test_api.py` | API, format and provider-mocked regression tests |
| `deployment/` | Azure startup/gateway code and hosting notes |
| `scripts/` | Loopback-only synthetic record seeding utility |

See [synthetic examples and seeding](examples/README.md) for reproducible local sample data.

Streamlit and Android call FastAPI. Only the API server calls Gemini. SQLite stores confirmed records; the backend does not archive uploaded source documents. Client widgets and temporary application memory can still hold a file/draft during a session.

## Configuration

The API and Streamlit apps load `.env` using python-dotenv. Start them from the repository root; an existing process environment value takes precedence over `.env` defaults.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | unset | Server-side Google credential; unnecessary in demo mode |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model used for live extraction |
| `OPTIMA_DEMO` | public example: `true`; code fallback: `false` | Exact value `true` (case-insensitive) enables sample extraction |
| `OPTIMA_API_URL` | `http://localhost:8000` | API base for Streamlit; no `/api` prefix in native local mode |
| `OPTIMA_DB` | `data/optima.db` | SQLite path, relative to the API working directory unless absolute |

Configure the database on the API process, not just the frontend. The Azure gateway adds `/api`; local `optima.api:app` does not.

## API reference

The running API's `/docs` and `/openapi.json` are the complete generated reference.

| Method | Endpoint | Result |
| --- | --- | --- |
| `GET` | `/health` | Basic process health, not a Gemini readiness test |
| `POST` | `/extract` | Multipart `file`; returns an unsaved invoice draft |
| `POST` | `/invoices` | Validated invoice JSON; creates or replays a saved record |
| `GET` | `/invoices` | Filtered and paginated array of invoices |
| `GET` | `/invoices/{id}` | Saved invoice including items, or 404 |

Create a synthetic invoice:

```sh
curl -X POST http://localhost:8000/invoices \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-invoice-001' \
  -d '{"vendor":"Demo Coffee Shop","invoice_number":"DEMO-001","currency":"GBP","subtotal":"10.00","tax":"2.00","total":"12.00","items":[{"description":"Coffee","quantity":"2","unit_price":"5.00","amount":"10.00"}]}'
```

Repeat an unchanged payload with the same key to get the same saved invoice ID. Reusing that key with changed validated invoice data yields **409 Conflict**. Omit the optional key and each valid POST creates another record; use a new key for a new invoice, not every retry of the same submission. Successful replays also use the endpoint's 201 response status.

Extract a local test file:

```sh
curl -X POST http://localhost:8000/extract -F 'file=@examples/receipt.txt'
```

List filters: `search`, `vendor`, `currency`, `date_from`, `date_to`, `min_total`, `max_total`, `limit` (1-500) and `offset` (0+). `sort_by` accepts `created_at`, `vendor`, `invoice_number`, `invoice_date` or `total`; `direction` accepts `asc` or `desc`. Filtering and ordering happen before pagination.

Extraction errors include 422 for invalid/unsupported files, 503 for missing configuration/no returned invoice data, and 502 for other extraction failures. Invoice validation uses FastAPI's 422 responses. Missing IDs return 404. Invalid ranges or query choices return 422.

## Supported documents

Maximum upload size is **15 MiB (15 x 1024 x 1024 bytes)**; uploads must be non-empty.

| Format | Preparation and limitation |
| --- | --- |
| PDF, PNG, JPEG/JPG, WEBP | Sent as a binary document/image part for live extraction |
| TXT | Decoded as UTF-8, including an optional BOM |
| DOCX | Reads paragraphs and tables; expanded archive content limited to 30 MiB |
| HTML/HTM | Extracts static text/tables; strips scripts, styles, hidden content and embedded frames/resources |
| Legacy DOC | Unsupported; convert to DOCX or PDF |

HTML scripts are not executed and remote resources are not fetched. Image-only or JavaScript-rendered invoices should be exported to PDF. Scanned content embedded in DOCX should also be exported as PDF. File-extension handling is not a full antivirus or untrusted-upload sandbox.

## Validation and persistence

- Amounts use Python `Decimal` in the model and decimal strings in JSON/SQLite storage. API inputs reject negative amounts; quantities must be positive. This initial model is not a credit-note workflow.
- Invoice/line-item models reject unknown fields and enforce field length, numeric precision and item-count limits.
- Printed totals and line amounts remain independent: extraction/review does not silently recompute them or guarantee an arithmetic reconciliation.
- SQLite uses foreign keys and commits invoice plus line-item records in one transaction. Request keys have a uniqueness constraint.
- Filtering/sorting total amounts currently casts values to SQLite numeric types; do not describe this as an arbitrary-precision financial calculation engine.
- `data/optima.db` is created when needed. Back up the database using a consistent SQLite backup procedure; this app does not provide automated backups, migrations or a disaster-recovery service.
- Saved invoices are create/list/read only through this API. There are no invoice update/delete endpoints or accounting ledger postings.

## Android client

Open `android/` in Android Studio, use **JDK 17+** and **Android SDK 35**, sync Gradle and run the `app` configuration. Android 8+ is supported. It uses platform APIs and Java rather than a React Native client.

This public source release defaults to the emulator API `http://10.0.2.2:8000`. It does not migrate installations to a personal cloud service. Set **Connection** to your own API. A release build needs an explicitly configured HTTPS endpoint.

| Development setup | API base |
| --- | --- |
| Device/emulator with `adb reverse tcp:8000 tcp:8000` | `http://127.0.0.1:8000` |
| Standard Android emulator without reverse | `http://10.0.2.2:8000` |
| Physical phone on LAN | Your computer's LAN address; explicitly bind Uvicorn to `0.0.0.0` and restrict access |
| Azure gateway | Your HTTPS records-app URL ending in `/api` |

Release builds require HTTPS; debug builds permit local HTTP. Use **Take receipt photo** or **Upload invoice**, then edit and submit/cancel. Failed submissions retain the draft for retry. Drafts survive normal screen recreation but are not persisted for offline use; avoid rotating or leaving during an active network request in this version.

## Tests

```sh
python -m pytest -q
```

Tests use temporary databases and mocked/sample extraction. Coverage includes extraction without saving, idempotent retries/conflicts, invalid invoices, detail retrieval, pagination, global sorting/filtering, DOCX paragraphs/tables, HTML encoding/sanitisation and mocked Gemini structured output.

The suite does not establish live Gemini accuracy, Android device behavior, Azure availability or production security. Inspect `requirements.lock.txt` for the reproducible dependency set; `requirements.txt` contains supported version ranges. The [GitHub Actions workflow](.github/workflows/ci.yml) installs the locked dependencies and runs offline Python/API/UI tests on Python 3.12. It requires no model credentials. An Android build and live Gemini evaluation are not part of that workflow.

## Azure hosting

See [the hosting guide](deployment/README.md) and `deployment/start.py` for the existing Linux App Service demonstration arrangement:

- An upload app runs Streamlit.
- A records app runs a gateway mounting FastAPI under `/api` alongside its Records UI.
- `OPTIMA_ROLE` selects the process layout; server-side settings provide Gemini credentials and frontend API URLs.
- The hosted SQLite path must be on persistent storage. This remains a single-instance demo with no built-in automatic backup.
- Free-tier CPU, idle shutdown and connection limits affect availability. Gemini charges are separate.

This README does not deploy resources or confirm that existing cloud endpoints are currently online.

## Security and limitations

The API is unauthenticated and has no per-user ownership, tenant isolation or enforced approval roles. Anyone who can reach it may submit extraction requests or read stored invoices. Keep it on a trusted machine/network; use synthetic data for demonstrations.

Before a public or client deployment, implement authentication/authorisation, HTTPS, usage limits, monitoring, backups, upload scanning and an explicit retention/provider-data policy. Do not expose model credentials through Android, frontend code, logs or Git. Keep `.env`, local databases and uploaded customer files out of source control. A `.gitignore` does not remove earlier commits.

Live documents are sent to Google; cancellation cannot undo that transmission. No automated accounting export, VAT compliance certification, bank integration or guaranteed extraction accuracy is claimed.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| No API key configured | Set `OPTIMA_DEMO=true` for local sample extraction, or configure the API server key and restart |
| UI cannot reach API | Check port 8000, `OPTIMA_API_URL` and local-versus-Azure `/api` prefix |
| Extraction gives the same example for every file | Demo mode is enabled; inspect the label/notes |
| Unsupported/empty upload | Check format, encoding and size; convert legacy DOC or image-only HTML to PDF |
| 409 on submission | Same idempotency key was reused with different data; use a new draft/key for an amended invoice |
| Saved records appear to disappear | Confirm `OPTIMA_DB` and the API working directory; relative paths can create separate databases |
| Provider timeout or 502 | Inspect server logs safely, verify account/model/quota and retry with a small non-sensitive fixture |
| Camera device cannot connect to localhost | Use `adb reverse`, emulator host address or the correct LAN/HTTPS endpoint |

## Licence

Released under the [MIT License](LICENSE). Third-party dependencies, Google Gemini and cloud services have their own licences, usage terms and charges.

## Project scope and limitations

**Status:** working local/trusted-use application with an optional Azure demonstration hosting layout. The API intentionally has no authentication. It is not a finished accounting system, a compliance-certified document service or a secure public multi-user platform.
