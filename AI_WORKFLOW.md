# AI-Assisted Development Workflow

This document transparently records how AI assistance was used while building **DocSpace**. Sections requiring personal human review are explicitly marked for the developer to complete.

---

## 1. AI Tools Used

- **Antigravity (AI coding agent)** — used inside the local workspace for architecture planning, Django scaffolding, implementing models/services/views/templates/static JS, writing Django `TestCase` suites, running commands, and drafting documentation.

---

## 2. Where AI Materially Accelerated Development

- Rapidly scaffolding the modular Django layout (`config/`, `accounts/`, `documents/`, `templates/`, `static/`) with Railway-ready settings (`WhiteNoise`, `dj-database-url`, `python-decouple`, `/health/`).
- Implementing the strict server-side Quill Delta validator allowlist (`documents/services.py`) matching the Quill.js 2.x toolbar configuration.
- Writing the `editor.js` autosave state machine (debounce timer, single in-flight guard, revision counters so edits typed during an in-flight request are never prematurely marked clean).
- Generating 26 targeted automated tests covering auth, CRUD, sharing permissions, IDOR resistance, Delta validation, and TXT import validation.
- Drafting structured starter documentation (`README.md`, `ARCHITECTURE.md`, `SUBMISSION.md`, `WALKTHROUGH_SCRIPT.md`).

---

## 3. Issues Caught & Changes Made During Implementation

- **Empty `.txt` upload bug caught by automated tests**: Django's `forms.FileField` rejects 0-byte files by default. Running `manage.py test` caught `test_empty_txt_file_handled_gracefully` failing with HTTP `400`. Fixed by adding `allow_empty_file=True` to `DocumentImportForm.file` in `documents/forms.py`.
- **Sticky editor chrome layout fix**: Originally `.editor-toolbar-wrapper` used a hardcoded `top: 60px` offset below `.editor-header`, which could drift if header content wrapped on narrower screens. Consolidated both into a single sticky `.editor-chrome` container in `templates/documents/editor.html` and `static/css/app.css`.
- **Unused import cleanup**: Removed an unused `PermissionDenied` import and trailing reference from `documents/views.py`.
- **Database SSL default**: Set `DB_SSL_REQUIRE` default to `False` so internal Railway PostgreSQL connections do not fail if SSL isn't enabled on the internal network, while remaining configurable via env var.
- **No fabricated human rejections**: *[Developer: document any AI-generated code, copy, or design decisions you personally changed or rejected during review.]*

---

## 4. Verification Performed by the Agent

- Applied database migrations (`makemigrations documents`, `migrate`) cleanly with SQLite.
- Verified `python manage.py check` reported zero issues.
- Ran `python manage.py seed_demo` twice consecutively to verify idempotency.
- Executed the full automated test suite (`python manage.py test`) — **26/26 passed** (initial run: 25 passed / 1 failed on empty `.txt`; fixed and re-run).
- Verified static file collection via `python manage.py collectstatic --noinput` (`133 static files copied`).

---

## 5. Actual Automated Test Results

- Command: `python manage.py test --verbosity=1`
- Initial run: **26 tests in 10.842s — FAILED (failures=1)** (`test_empty_txt_file_handled_gracefully` due to `FileField` rejecting 0-byte files by default).
- After fix (`allow_empty_file=True` on `DocumentImportForm.file`): **26 tests in 10.805s — OK (0 failures, 0 errors)**.

---

## 6. Security & UX Review Notes (Automated Checks vs. Manual Review Needed)

**Implemented & checked in code/tests:**
- CSRF protection and POST-only state-changing routes.
- Backend permission matrix enforced on every endpoint (`404` for unauthorized IDOR attempts, `403` for shared users attempting owner-only actions).
- `json_script` serialization and `textContent` DOM rendering (no `innerHTML` with user-controlled strings).
- Strict Delta validation (no image/video embeds, no `retain`/`delete`, explicit attribute allowlist, 2 MB cap).
- TXT import validation (`.txt` only, 1 MB cap, UTF-8/BOM decoding, null-byte and control-char rejection, no permanent disk storage).

**Requires manual developer verification before final submission:**
- [ ] Log in as `alice`, `bob`, and `charlie` in a real browser and visually verify layout, spacing, and mobile responsiveness.
- [ ] Test Quill 2.x formatting, undo/redo, copy/paste sanitization, manual save, 2-second debounced autosave, and `beforeunload` warning.
- [ ] Test simulated failed save (e.g., browser DevTools Offline mode) to confirm error banner displays and "Saved" is never falsely shown.
- [ ] Capture screenshots and add them to `README.md`.
- [ ] Deploy to Railway, configure PostgreSQL and environment variables, run `seed_demo`, and verify HTTPS/CSRF/cookie behavior with `DEBUG=False`.
- [ ] Record the 3–5 minute walkthrough video and paste the URL into `WALKTHROUGH_URL.txt` and `SUBMISSION.md`.

---

## 7. Developer Observations *(To Be Completed by You)*

> **[ACTION REQUIRED]** Replace the placeholders below with your own honest observations after reviewing and testing the application.

- **Most helpful AI contribution:** *(Add your note here)*
- **Suggestions you personally modified or rejected:** *(Add your note here)*
- **Anything surprising or buggy you caught manually:** *(Add your note here)*
- **How you would evolve your AI workflow next time:** *(Add your note here)*
