# GridFlow WMS — Backend API (`wms-api`)

Django REST Framework API for the 5×5 automated-shuttle Warehouse Management System.

- **UI Repository:** `https://github.com/<your-username>/wms-ui` *(update with your public repository URL)*
- **Supported Python Version:** Python 3.11 – 3.14 (verified on Python 3.14.6)

---

## Setup & Local Execution

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Required Environment Variables for Demo Seeding

Set all six `EVAL_*` variables in your shell (no default passwords are stored in code):

```bash
export EVAL_ADMIN_USERNAME=demo_admin
export EVAL_ADMIN_PASSWORD=<disposable-admin-password>
export EVAL_AUDITOR_USERNAME=demo_auditor
export EVAL_AUDITOR_PASSWORD=<disposable-auditor-password>
export EVAL_TECHNICIAN_USERNAME=demo_technician
export EVAL_TECHNICIAN_PASSWORD=<disposable-technician-password>
```

Optional local variables (see `.env.example`):

- `SQLITE_PATH` — path to SQLite database file (defaults to `./db.sqlite3`)
- `DJANGO_ALLOWED_HOSTS` — comma-separated hostnames (defaults to `127.0.0.1,localhost`)
- `CORS_ALLOWED_ORIGINS` — comma-separated frontend origins (defaults to `http://127.0.0.1:5173,http://localhost:5173`)
- `CSRF_TRUSTED_ORIGINS` — comma-separated trusted origins
- `DATABASE_URL` — PostgreSQL connection string for hosted environments (overrides `SQLITE_PATH`)

### Migrate, Seed, and Run

```bash
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000 --noreload
```

`GET /health/` returns `200 OK` (`{"status": "ok", "service": "wms-api"}`) without authentication after verifying database connectivity.

### Idempotent Seeding Behavior

`python manage.py seed_demo`:
1. Creates or updates only the three demo accounts defined by `EVAL_*` environment variables, leaving any non-demo user accounts untouched.
2. Ensures the 25 grid locations (`A1` transfer point + 24 storage slots `A2..E5`) and the default shuttle (`SHT-01`) exist.
3. Seeds 8 initial sample pallets, matching movement logs, and 6 prior days of historical occupancy snapshots **only once** (tracked via `SeedMarker`), so re-running setup does not duplicate accounts or overwrite live warehouse state.

---

## API Overview

| Endpoint | Method | Access | Purpose |
| --- | --- | --- | --- |
| `/health/` | `GET` | Public | Database-backed readiness check |
| `/api/auth/login/` | `POST` | Public | Obtain JWT access/refresh tokens + user profile |
| `/api/auth/refresh/` | `POST` | Public | Refresh access token (checks `is_active` and `token_version`) |
| `/api/auth/me/` | `GET` | Authenticated | Current user profile |
| `/api/warehouse/map/` | `GET` | Authenticated | 5×5 grid state and occupied/free counts |
| `/api/warehouse/load/` | `POST` | Technician, Admin | Load pallet at `A1` and transfer to a free storage slot |
| `/api/warehouse/unload/` | `POST` | Technician, Admin | Return pallet from storage slot to `A1` and remove from stock |
| `/api/shuttle/` | `GET` | Authenticated | Shuttle identifier, status, battery %, last location |
| `/api/auditor/dashboard/` | `GET` | Auditor, Admin | Live capacity, 7-day history, stored pallets, transfer logs |
| `/api/users/` | `GET`, `POST` | Admin | List users or create new account |
| `/api/users/<id>/` | `PATCH`, `DELETE` | Admin | Update role/active status or remove user access |
| `/api/users/<id>/reset-password/` | `POST` | Admin | Set/reset user password and revoke existing tokens |

---

## Local vs. Hosted Differences

- **Database:** Local evaluation uses SQLite (`SQLITE_PATH`) with a 20-second lock timeout. Hosted deployment uses a managed PostgreSQL database via `DATABASE_URL` so persistent warehouse and account state never relies on an ephemeral container filesystem.
- **WSGI Server:** Local runs Django's `runserver --noreload`; production runs `gunicorn config.wsgi:application` with `DJANGO_DEBUG=false`, `WhiteNoise`, and a production `DJANGO_SECRET_KEY`.

---

## Running Backend Unit Tests

```bash
python manage.py test
```
