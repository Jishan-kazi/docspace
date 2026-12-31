# Submission — DocSpace (Ajaia Technical Assignment)

- **Project Name:** DocSpace — Collaborative Document Editor
- **Assignment:** AI-Native Full Stack Developer Technical Assignment (Ajaia)
- **Live Deployment URL:** `<INSERT_LIVE_RAILWAY_URL_HERE>` *(not yet deployed)*
- **Walkthrough Video URL:** `<INSERT_WALKTHROUGH_VIDEO_URL_HERE>` *(see `WALKTHROUGH_URL.txt`)*

---

## 1. Assignment Overview

DocSpace is a lightweight, maintainable collaborative document editor inspired by Google Docs/Notion. It focuses on clean Django monolithic architecture, strict server-side authorization, safe Quill Delta JSON persistence, TXT import, and deployment readiness within a 4–6 hour MVP timebox.

---

## 2. Included Deliverables

- Full Django source code (`config/`, `accounts/`, `documents/`, `templates/`, `static/`)
- Database migrations (`documents/migrations/0001_initial.py`)
- Idempotent demo seeding command (`python manage.py seed_demo`)
- Automated Django `TestCase` test suite (`accounts/tests/`, `documents/tests/` — 26 tests)
- Deployment configuration (`requirements.txt`, `Procfile`, `railway.json`, `.env.example`, `/health/` endpoint)
- Documentation:
  - `README.md`
  - `ARCHITECTURE.md`
  - `AI_WORKFLOW.md`
  - `SUBMISSION.md`
  - `WALKTHROUGH_SCRIPT.md`
  - `WALKTHROUGH_URL.txt`

---

## 3. Completed Functionality

- Session-based login, POST-only logout, auth-protected dashboard and document routes
- Idempotent `seed_demo` command creating `alice`, `bob`, and `charlie`, sample formatted docs, and sharing one of Alice's docs with Bob
- Dashboard with `My Documents` / `Shared With Me` sidebar, title search, sort by most recently updated, document cards, empty states, rename modal, and delete confirmation modal
- Document creation (`Untitled document`), editing, manual save (`Save` button + `Ctrl+S`/`Cmd+S`), debounced autosave (~2s), unsaved changes indicator, error handling without false success, and `beforeunload` warning
- Quill.js 2.x rich-text editor supporting bold, italic, underline, strikethrough, headings (H1–H3), font sizes, ordered/bullet lists, alignment, undo/redo, and clear formatting (no image/video embeds)
- Backend Quill Delta JSON validation with explicit attribute allowlist and 2 MB cap
- Document sharing modal (grant by email, list collaborators, revoke access) with full backend permission matrix (`404` for unauthorized IDOR attempts, `403` for shared users attempting owner-only actions)
- TXT file import (`.txt` only, UTF-8/UTF-8 BOM, max 1 MB, binary/invalid-encoding rejection, graceful empty file handling, filename stem as title, immediate redirect to editor, no permanent file storage)
- Custom `404.html` and `500.html` pages
- Railway deployment configuration (Gunicorn, WhiteNoise, `DATABASE_URL`, `/health/`)

---

## 4. Incomplete / Pending Items (Requires Developer Action)

- **Live deployment:** Not yet deployed to Railway (configuration is ready in `railway.json` and `Procfile`).
- **Browser visual/manual QA:** Automated Django tests pass; manual browser walkthrough (desktop + mobile responsiveness, offline autosave error UI) should be performed before submitting.
- **Screenshots:** Placeholders exist in `README.md`.
- **Walkthrough video & URL:** Script is provided in `WALKTHROUGH_SCRIPT.md`; record video and update `WALKTHROUGH_URL.txt`.
- **Developer observations in `AI_WORKFLOW.md`:** Marked clearly for personal input.

---

## 5. Known Limitations

- **Last-write-wins concurrency** (no real-time collaborative sync, CRDT, or OT)
- No comments, suggestions, or version history
- No public self-registration or email invitations
- No image/video embeds in the editor
- Bootstrap, Bootstrap Icons, Google Fonts, and Quill.js load from public CDNs

---

## 6. Demo Credentials

| Username | Email | Password |
| --- | --- | --- |
| `alice` | `alice@example.com` | `DocSpaceDemo123!` |
| `bob` | `bob@example.com` | `DocSpaceDemo123!` |
| `charlie` | `charlie@example.com` | `DocSpaceDemo123!` |

*(For local evaluation and demonstration only.)*

---

## 7. Local Setup Reference

See full Windows and Linux/macOS instructions in [`README.md`](README.md). Quick start:

```bash
python -m venv .venv
# Activate venv, then:
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py test
python manage.py runserver
```

---

## 8. Future Improvements

- Optimistic concurrency control (version/timestamp mismatch detection on save)
- Document revision history snapshots
- Vendored local static assets instead of CDN links
- Playwright end-to-end browser tests
- Login/upload rate limiting
