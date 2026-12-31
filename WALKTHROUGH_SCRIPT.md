# DocSpace — 3–5 Minute Walkthrough Script

**Target Duration:** ~4 minutes  
**Pre-recording Checklist:**
- Run `python manage.py migrate && python manage.py seed_demo && python manage.py runserver`.
- Have a sample `.txt` file ready (e.g., `quarterly-notes.txt` with a few lines of UTF-8 text) and optionally a fake `.pdf` or invalid file to demonstrate rejection.
- Use two browser profiles or one normal + one incognito window so switching between `alice`, `bob`, and `charlie` is effortless.

---

## 0:00 – 0:25 | Introduction
- Greet reviewer and introduce **DocSpace**, a lightweight collaborative document editor inspired by Google Docs and Notion.
- State the stack briefly: Django 6, Django Templates, Bootstrap 5, vanilla JS, Quill.js 2.x, SQLite locally / PostgreSQL via `DATABASE_URL` in production, WhiteNoise, and Gunicorn.

## 0:25 – 0:55 | Login & Dashboard (Alice)
- Open `http://127.0.0.1:8000` (note automatic redirect to `/accounts/login/` when unauthenticated).
- Sign in as **`alice`** (`DocSpaceDemo123!`).
- Highlight the dashboard: DocSpace branding, sidebar navigation (`My Documents` / `Shared With Me`), title search, document cards sorted by most recently updated, Owned/Shared badges, owner actions, and clean empty states.

## 0:55 – 1:35 | Creating & Editing a Rich-Text Document
- Click **New Document** → lands on `"Untitled document"`.
- Rename the title inline (e.g., `Sprint Kickoff`).
- Type a short document demonstrating formatting: Heading 1, bold/italic/underline/strikethrough, font size change, ordered/bullet list, alignment, undo/redo, and clear formatting.
- Point out the **Unsaved changes** pill and mention that autosave fires ~2 seconds after stopping edits (plus manual **Save** / `Ctrl+S` and `beforeunload` warning).

## 1:35 – 1:55 | Saving & Reopening (Persistence)
- Wait for the pill to switch to **Saved** (or press `Ctrl+S`).
- Return to the dashboard and reopen `Sprint Kickoff` (refresh the browser too).
- Confirm all headings, lists, alignment, and text formatting persist identically because they are stored as validated **Quill Delta JSON** rather than raw HTML.

## 1:55 – 2:25 | TXT File Import
- Return to the dashboard and click **Import TXT**.
- Highlight the stated limits in the modal (`.txt` only, UTF-8 / UTF-8 BOM, max 1 MB, files not stored permanently on disk).
- Quickly try uploading a non-`.txt` file to show the inline validation error.
- Upload your valid `quarterly-notes.txt` → show it opens immediately with filename stem as title and editable content.

## 2:25 – 3:00 | Sharing Between Alice & Bob
- Open `Q1 Product Roadmap Brief` (or the newly created `Sprint Kickoff`) as Alice.
- Click **Share**, point out Bob already listed (or grant access to `bob@example.com`).
- Switch to incognito window, sign in as **`bob`**.
- Open **Shared With Me** → open Alice's shared document.
- Edit a line and save to confirm edit access works.
- Note that Bob does **not** see the title input, Share button, or delete controls — and those restrictions are enforced server-side (`403` on rename/delete/share endpoints).

## 3:00 – 3:25 | Unauthorized Access Prevention (Charlie)
- Copy the document URL (e.g., `/documents/1/`).
- Sign in as **`charlie`**.
- Confirm Alice's document does **not** appear in either `My Documents` or `Shared With Me`.
- Paste the direct URL into the address bar → show it is blocked with `404` (preventing IDOR document ID enumeration).
- Mention that revoking Bob's access from Alice's Share modal immediately removes Bob's access as well.

## 3:25 – 3:55 | Architecture & Automated Tests
- Briefly show project structure (`config/`, `accounts/`, `documents/services.py`, `documents/permissions.py`).
- Highlight key decisions: modular monolith, Quill Delta JSON allowlist validation (no image/video embeds), strict backend authorization, `json_script` + `textContent` XSS safety, and last-write-wins concurrency limitation.
- Show terminal output of `python manage.py test` passing all 26 tests (covering auth, CRUD, sharing, IDOR, Delta validation, and TXT import).

## 3:55 – 4:25 | AI-Assisted Workflow & Excluded Scope
- Summarize how AI accelerated scaffolding, Delta validation, autosave state machine, tests, and documentation.
- Share one concrete bug caught by automated testing (`FileField` rejecting 0-byte `.txt` files until `allow_empty_file=True` was added).
- Mention intentionally excluded MVP features: real-time WebSocket editing, CRDT/OT, comments, version history, email invites, AI generation, and microservices.
- Close with deployment readiness (`Procfile`, `railway.json`, `DATABASE_URL`, WhiteNoise, `/health/`).
