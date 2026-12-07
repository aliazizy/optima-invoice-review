# Optional Azure demonstration hosting

This directory contains a generic startup/gateway arrangement, not an automatic deployment script.

- Start with `python -m deployment.start` after installing the project dependencies.
- `OPTIMA_ROLE=elite` runs the upload Streamlit app. Set `OPTIMA_API_URL` to your own API.
- `OPTIMA_ROLE=records` runs the records gateway with FastAPI mounted under `/api`.
- `OPTIMA_HTTP_PORT` defaults to 8000; `OPTIMA_UI_PORT` defaults to 8501.
- Set `OPTIMA_DB` to an absolute persistent-volume path for the records process.
- Keep `OPTIMA_DEMO=true` for a credential-free demonstration; live extraction requires your own server-side Gemini key.

No personal resource names, production API URL or credentials are supplied. The API has no authentication. This single-instance demonstration needs appropriate access controls, HTTPS, rate limits and backups before any public/client deployment. The native local API does not use the `/api` prefix.
