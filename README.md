# Breathe ESG — Emissions Ingestion & Review Platform

Django REST + React prototype for ingesting, normalising, and reviewing emissions data from three source types: SAP flat-file exports, utility portal CSVs, and corporate travel CSVs (Concur style).

## Quick start (local)

```bash
pip install -r requirements.txt
python manage.py migrate
python seed.py          # creates demo users + tenant
python load_sample.py   # loads sample data for all 3 sources
python manage.py runserver
```

Open http://localhost:8000 — login with `analyst / analyst123`.

## API endpoints

| Method | URL | Purpose |
|--------|-----|---------|
| POST | /api/token/ | Get JWT tokens |
| GET  | /api/me/ | Current user |
| POST | /api/upload/ | Upload a source file |
| GET  | /api/batches/ | List ingestion batches |
| GET  | /api/batches/{id}/errors/ | Parse errors for a batch |
| GET  | /api/rows/ | List emission rows (filterable) |
| POST | /api/rows/{id}/approve/ | Approve a row |
| POST | /api/rows/{id}/reject/ | Reject a row |
| POST | /api/rows/{id}/flag/ | Flag a row |
| POST | /api/rows/bulk_approve/ | Bulk approve |
| POST | /api/rows/bulk_reject/ | Bulk reject |
| GET  | /api/dashboard/ | Summary statistics |

## Deploy (Render)

1. Connect GitHub repo to Render
2. New Web Service → Python → Build: `pip install -r requirements.txt && cd frontend && npm install && npm run build && cd .. && python manage.py collectstatic --noinput && python manage.py migrate`
3. Start: `gunicorn config.wsgi --bind 0.0.0.0:$PORT`
4. Set env vars: `SECRET_KEY`, `DEBUG=False`
5. After first deploy: `python seed.py` via Render shell

## Docs
- `MODEL.md` — data model design and rationale
- `DECISIONS.md` — ambiguities resolved per source
- `TRADEOFFS.md` — three things deliberately not built
- `SOURCES.md` — research on each real-world format

## Demo credentials
- analyst / analyst123
- admin / admin123
