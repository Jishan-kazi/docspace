# DocSpace — Collaborative Document Editor

DocSpace is a lightweight, secure collaborative document editor built with **Django**, **Bootstrap 5**, and **Quill.js 2.x** for the Ajaia AI-Native Full Stack Developer technical assignment.

---

## Features

- **Session-Based Authentication**: Login, POST-only logout, protected dashboard and document operations, and automatic redirects for unauthenticated users.
- **Document Dashboard**: Clean SaaS-style card grid with sidebar navigation (`My Documents` and `Shared With Me`), title search, sorting by most recently updated, owner/shared labels, empty states, and quick owner actions (rename/delete with confirmation).
- **Rich-Text Editing (Quill.js 2.x)**: Supports bold, italic, underline, strikethrough, headings (H1–H3), font sizes (`small`, normal, `large`, `huge`), ordered and bullet lists, text alignment, undo/redo, and clear formatting. Persisted strictly as validated **Quill Delta JSON** (no arbitrary HTML or image/video embeds).
- **Manual Save & Debounced Autosave**: Manual `Save` button and `Ctrl+S` / `Cmd+S` shortcut plus debounced autosave (~2 seconds after stopping edits). Prevents overlapping save requests, handles errors without false success indicators, and warns before leaving with unsaved changes.
- **Document Sharing & Authorization**: Owners can grant/revoke editing access by email, view current collaborators, and manage sharing from a modal. All permissions are strictly enforced server-side against IDOR vulnerabilities.
- **Plain-Text (`.txt`) Import**: Upload a UTF-8 or UTF-8 BOM `.txt` file (max 1 MB) to immediately create and open an editable document titled after the filename stem. Uploaded files are validated in memory and not stored permanently on disk.
- **Deployment Ready**: Configured for Railway with Gunicorn, WhiteNoise, `DATABASE_URL` PostgreSQL support (SQLite locally), `python-decouple` environment settings, and a `/health/` readiness endpoint.

---

## Technology Stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.14 (compatible with Python 3.12+), Django 6.0 |
| Frontend | Django Templates, Bootstrap 5.3, Bootstrap Icons, HTML, CSS, vanilla JS |
| Rich-Text Editor | Quill.js 2.0.3 (Delta JSON format) |
| Local Database | SQLite |
| Production Database | PostgreSQL (via `dj-database-url` & `psycopg2-binary`) |
| Static Files | WhiteNoise |
| Production Server | Gunicorn |
| Configuration | `python-decouple` |
| Testing | Django `TestCase` |

---

## Screenshots

> Add screenshots after running the app locally and inspecting it in your browser.
>
> - `docs/screenshots/login.png` — Login page *(placeholder)*
> - `docs/screenshots/dashboard.png` — Document dashboard *(placeholder)*
> - `docs/screenshots/editor.png` — Quill rich-text editor *(placeholder)*
> - `docs/screenshots/share-modal.png` — Sharing modal *(placeholder)*

---

## Project Structure

```text
docspace/
├── config/                  # Django project settings, root URLs, WSGI/ASGI, /health/
├── accounts/                # Session login/logout views, forms, URLs, tests
├── documents/
│   ├── management/commands/ # Idempotent seed_demo command
│   ├── migrations/          # Database schema migrations
│   ├── tests/               # CRUD, sharing, TXT import, and Delta validation tests
│   ├── models.py            # Document & DocumentShare models
│   ├── permissions.py       # Server-side authorization & IDOR protection helpers
│   ├── services.py          # Delta validation, sharing rules, TXT import conversion
│   ├── forms.py             # Form validation classes
│   ├── views.py             # Dashboard, editor, save, rename, delete, share, import views
│   └── urls.py              # Document route definitions
├── templates/
│   ├── accounts/            # login.html
│   ├── documents/           # dashboard.html, editor.html, and modal/card partials
│   ├── base.html
│   ├── 404.html
│   └── 500.html
├── static/
│   ├── css/app.css
│   └── js/                  # dashboard.js, editor.js
├── manage.py
├── requirements.txt
├── Procfile
├── railway.json
├── .env.example
├── .gitignore
├── README.md
├── ARCHITECTURE.md
├── AI_WORKFLOW.md
├── SUBMISSION.md
├── WALKTHROUGH_SCRIPT.md
└── WALKTHROUGH_URL.txt
```

---

## Prerequisites

- Python 3.12+ (tested locally with Python 3.14.7)
- `pip` and `venv`
- Git

---

## Local Setup

### Windows (PowerShell)

```powershell
git clone <your-repo-url>
cd docspace

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Optional: copy example environment variables
Copy-Item .env.example .env

# Run migrations and seed demo accounts & sample documents
python manage.py migrate
python manage.py seed_demo

# Run development server
python manage.py runserver
```

### Linux / macOS

```bash
git clone <your-repo-url>
cd docspace

# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Optional: copy example environment variables
cp .env.example .env

# Run migrations and seed demo accounts & sample documents
python manage.py migrate
python manage.py seed_demo

# Run development server
python manage.py runserver
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

---

## Environment Variables

Copy `.env.example` to `.env` for local overrides (never commit `.env`).

| Variable | Description | Default |
| --- | --- | --- |
| `SECRET_KEY` | Cryptographic secret key (must be strong & random in production) | Dev-only insecure fallback |
| `DEBUG` | Enable debug mode (`True` locally, `False` in production) | `True` |
| `ALLOWED_HOSTS` | Comma-separated list of allowed hostnames | `localhost,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated HTTPS origins (e.g. `https://app.up.railway.app`) | Empty |
| `DATABASE_URL` | PostgreSQL connection URL (empty uses SQLite locally) | Empty (SQLite) |
| `DB_SSL_REQUIRE` | Require SSL for PostgreSQL connection | `False` |
| `SECURE_SSL_REDIRECT` | Redirect HTTP to HTTPS when `DEBUG=False` | `True` (when `DEBUG=False`) |
| `SESSION_COOKIE_SECURE` | Send session cookie over HTTPS only when `DEBUG=False` | `True` (when `DEBUG=False`) |
| `CSRF_COOKIE_SECURE` | Send CSRF cookie over HTTPS only when `DEBUG=False` | `True` (when `DEBUG=False`) |

Generate a production `SECRET_KEY`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

---

## Demo Credentials

Created by the idempotent command `python manage.py seed_demo`:

| Username | Email | Password | Role in Demo Scenario |
| --- | --- | --- | --- |
| `alice` | `alice@example.com` | `DocSpaceDemo123!` | Owns two sample documents; shares one with `bob` |
| `bob` | `bob@example.com` | `DocSpaceDemo123!` | Has edit access to Alice's shared roadmap brief; owns his own notes |
| `charlie` | `charlie@example.com` | `DocSpaceDemo123!` | No access to Alice's documents unless explicitly granted |

> **Security notice:** These credentials are strictly for local evaluation and demo seeding. Do not reuse them for admin or real production accounts.

---

## Running Automated Tests

```bash
python manage.py test --verbosity=2
```

Tests cover authentication, idempotent seeding, CRUD, Delta validation, sharing workflows, backend permission enforcement (404 for unauthorized IDOR attempts, 403 for shared users attempting owner-only actions), revocation, and TXT import validation.

---

## Supported File Types (Import)

- **Allowed extension:** `.txt` only
- **Supported encodings:** UTF-8 and UTF-8 with BOM (`utf-8-sig`)
- **Maximum file size:** **1 MB** (`1,048,576` bytes)
- **Rejected inputs:** Non-`.txt` files (`.pdf`, `.docx`, `.exe`, etc.), oversized files, null bytes, invalid UTF-8 sequences, and non-printable binary control characters.
- **Handling:** Empty `.txt` files import cleanly as blank documents. Files are parsed in memory and never stored permanently on disk.

---

## Sharing Permission Matrix

| Action | Owner | Shared User | Unauthorized User |
| --- | :---: | :---: | :---: |
| View document | Yes | Yes | No (`404`) |
| Edit & save content | Yes | Yes | No (`404`) |
| Rename document | Yes | No (`403`) | No (`404`) |
| Delete document | Yes | No (`403`) | No (`404`) |
| List / grant / revoke access | Yes | No (`403`) | No (`404`) |

Returning `404` for completely unauthorized users prevents document ID enumeration (IDOR defense). Returning `403` for shared users explicitly enforces owner-only boundaries.

---

## Deployment on Railway

This repository includes `Procfile` and `railway.json` configured for Railway (Nixpacks).

1. **Create a Railway project** and deploy from your Git repository.
2. **Add a PostgreSQL database service** in the same Railway project.
3. **Configure environment variables** on the web service:
   - `SECRET_KEY` = generated strong random key
   - `DEBUG` = `False`
   - `ALLOWED_HOSTS` = `<your-app>.up.railway.app`
   - `CSRF_TRUSTED_ORIGINS` = `https://<your-app>.up.railway.app`
   - `DATABASE_URL` = reference `${{Postgres.DATABASE_URL}}`
4. **Build / Start command** (already declared in `railway.json`):
   ```bash
   python manage.py collectstatic --noinput && python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --timeout 60
   ```
   *(If deploying with `Procfile` only, run `python manage.py collectstatic --noinput` during build.)*
5. **Health check**: Railway will probe `GET /health/` which verifies DB connectivity and returns `200 {"status": "ok", "database": "connected"}`.
6. **Optional demo seeding** (run once via Railway CLI or service shell):
   ```bash
   python manage.py seed_demo
   ```

> **Note:** This project is **deployment-ready**, not yet deployed to a live URL.

---

## Deployment on Render

This repository also includes [`build.sh`](build.sh) and [`render.yaml`](render.yaml) for Render (Blueprint or manual setup).

### Option A: Blueprint (Recommended)
1. Push this repository to GitHub.
2. In Render, click **New +** → **Blueprint** → select your GitHub repo.
3. Render reads `render.yaml` and automatically provisions the PostgreSQL database (`docspace-db`), generates `SECRET_KEY`, sets `DEBUG=False`, runs `bash build.sh` (install, `collectstatic`, `migrate`), starts Gunicorn, and monitors `/health/`.

### Option B: Manual Web Service + PostgreSQL
1. Create a **PostgreSQL** instance in Render and copy its **Internal Database URL**.
2. Create a **Web Service** connected to your GitHub repo:
   - **Runtime:** Python 3
   - **Build Command:** `bash build.sh`
   - **Start Command:** `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
   - **Health Check Path:** `/health/`
3. Add environment variables:
   - `SECRET_KEY` = generated strong random key
   - `DEBUG` = `False`
   - `DATABASE_URL` = *(Render Internal Database URL)*
   - `DB_SSL_REQUIRE` = `False`
   - `PYTHON_VERSION` = `3.13.3`
   *(Render automatically injects `RENDER_EXTERNAL_HOSTNAME`, which `config/settings.py` adds to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.)*
4. Seed demo accounts once from the Render **Shell** tab (note: free-tier web services do not include shell access—use a local command pointing at the External Database URL with `DB_SSL_REQUIRE=True` if needed):
   ```bash
   python manage.py seed_demo
   ```

---

## Known Limitations

- **Last-write-wins concurrency**: There is no real-time collaborative sync, CRDT, OT, or optimistic locking. If two users edit the same document simultaneously, the last save overwrites earlier edits.
- **No embeds in editor**: Images, videos, links, and embedded objects are intentionally disabled in the MVP.
- **No public registration or password reset emails**: Accounts are provisioned via `seed_demo` or Django admin.
- **No version history, comments, or suggestions**: Out of scope for the MVP timebox.
- **CDN assets**: Bootstrap 5, Bootstrap Icons, Google Fonts, and Quill.js 2.0.3 load from public CDNs; offline environments require vendoring these assets locally.
