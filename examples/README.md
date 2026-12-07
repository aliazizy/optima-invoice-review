# Synthetic examples

All files contain fictional data and require no payment.

- `receipt.txt` and `invoice.html`: supported upload examples.
- `invoice.json`: a valid confirmed invoice payload for `POST /invoices` and optional record seeding.

Demo extraction returns the application's fixed `Demo shop` draft, regardless of the uploaded content. The JSON payload is an independent example, not a claimed model result. Use your own valid Gemini credential only when intentionally testing real extraction.

Seed a local running API once:

```sh
python scripts/seed_demo.py
```

The script only accepts a loopback HTTP API, uses a stable idempotency key, and never calls `/extract` or Gemini. It does not load customer invoices.
