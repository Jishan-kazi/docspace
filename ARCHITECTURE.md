# DocSpace — Architecture & Design Decisions

DocSpace uses a **modular monolithic Django architecture** optimized for clarity, maintainability, security, and fast delivery within a 4–6 hour MVP timebox.

---

## 1. System Architecture

```mermaid
flowchart LR
    Browser["Browser<br/>(Bootstrap 5 + Vanilla JS + Quill 2.x)"]
    WSGI["Gunicorn WSGI Server"]
    WhiteNoise["WhiteNoise<br/>(Static Files)"]
    Django["Django Application"]
    Accounts["accounts app<br/>(Session Auth)"]
    Documents["documents app<br/>(Views · Services · Permissions)"]
    DB["Database<br/>(SQLite local / PostgreSQL prod)"]

    Browser -- "HTTPS / HTTP + CSRF" --> WSGI
    WSGI --> WhiteNoise
    WSGI --> Django
    Django --> Accounts
    Django --> Documents
    Accounts --> DB
    Documents --> DB
```

### Key Layers
- **`config/`**: Environment-driven settings (`python-decouple`), database routing (`dj-database-url`), security headers, WhiteNoise static storage, logging, and `/health/` DB readiness probe.
- **`accounts/`**: Thin wrappers around Django's built-in `LoginView` and POST-only `LogoutView` with Bootstrap-styled forms.
- **`documents/`**:
  - `models.py`: Data schema, constraints, and indexes.
  - `permissions.py`: Centralized server-side authorization and IDOR protection helpers.
  - `services.py`: Domain logic (title validation, Quill Delta allowlist validation, sharing rules, TXT-to-Delta import).
  - `views.py`: Thin HTTP controllers delegating validation and business rules to `services.py` and `permissions.py`.
  - `forms.py`: Django form validation for rename, share, and TXT import uploads.

---

## 2. Database Design

```mermaid
erDiagram
    AUTH_USER ||--o{ DOCUMENT : owns
    AUTH_USER ||--o{ DOCUMENT_SHARE : receives
    DOCUMENT ||--o{ DOCUMENT_SHARE : shared_via

    AUTH_USER {
        int id PK
        string username UK
        string email
        string first_name
        string last_name
        string password
    }

    DOCUMENT {
        bigint id PK
        int owner_id FK
        varchar(255) title
        json content
        datetime created_at
        datetime updated_at
    }

    DOCUMENT_SHARE {
        bigint id PK
        bigint document_id FK
        int shared_with_id FK
        datetime created_at
    }
```

### Constraints & Indexes
- `Document.content` uses a **callable default** (`default_document_content`) returning `{"ops": [{"insert": "\n"}]}` to avoid shared mutable state across instances.
- `DocumentShare` enforces a **database-level `UniqueConstraint`** on `(document, shared_with)` named `unique_document_share`.
- Indexes on `Document(owner, -updated_at)`, `Document(-updated_at)`, and `DocumentShare(shared_with, document)` keep dashboard queries and permission checks fast.
- Foreign keys use `on_delete=models.CASCADE` so deleting a user or document cleanly removes dependent records.

---

## 3. Document Creation & Editing Flow

1. User clicks **New Document** (`POST /documents/create/` with CSRF token).
2. Backend creates a `Document` titled `"Untitled document"` with empty Quill Delta JSON and redirects to `/documents/<id>/`.
3. Editor view serializes `initial_content` and `editor_config` using Django's `json_script` tag.
4. `editor.js` initializes Quill.js 2.x with a restricted format allowlist and loads the Delta using source `"silent"` so initial hydration does not mark the document dirty.
5. On user edits:
   - Dirty flag & revision counter increment.
   - Status pill switches to **Unsaved changes**.
   - A 2-second debounced autosave timer is scheduled (and reset on each keystroke).
6. On save (manual button, `Ctrl+S`/`Cmd+S`, or autosave):
   - Single in-flight guard (`isSaving` + `pendingFollowUpSave`) prevents overlapping HTTP requests.
   - Owner title changes call `POST /documents/<id>/rename/` (owner-only).
   - Content changes call `POST /documents/<id>/save/` (owner or shared user).
   - Dirty state clears **only** if the server returns HTTP 200 `{status: "ok"}` **and** the revision counter has not advanced during the request.
   - On failure, an error banner is shown, local edits stay intact, and the pill shows **Save failed**.

---

## 4. Quill Delta Persistence Strategy

DocSpace stores structured **Quill Delta JSON** rather than raw HTML:
- Prevents stored XSS classes associated with persisting and re-rendering arbitrary HTML.
- Backend `validate_delta()` enforces:
  - Top-level `dict` containing only `"ops"` (list, max 50,000 ops).
  - Serialized UTF-8 size <= 2 MB.
  - Only `insert` operations with string values (rejects `retain`, `delete`, images, videos, and custom embed objects).
  - Formatting attributes strictly matched against an allowlist (`bold`, `italic`, `underline`, `strike`, `header` ∈ {1, 2, 3}, `size` ∈ {`small`, `large`, `huge`}, `list` ∈ {`ordered`, `bullet`}, `align` ∈ {`center`, `right`, `justify`}).
- Frontend Quill config sets the identical `formats` allowlist as defense-in-depth when pasting formatted text.

---

## 5. Authentication & Authorization Approach

- **Session Authentication**: Django's standard database-backed sessions with `HttpOnly` and `SameSite=Lax` cookies (`Secure` when `DEBUG=False`).
- **Centralized Permission Gate** (`documents/permissions.py`):
  - `get_accessible_document_or_404(user, id)` checks owner or share membership; unauthorized requests return **404** to avoid leaking valid document IDs (IDOR prevention).
  - `get_owned_document_or_denied(user, id)` returns **404** for unauthorized users and **403 PermissionDenied** for shared editors attempting owner-only actions (rename, delete, share management).
- **Separate Endpoints**: Splitting `/save/` (content, owner or shared) from `/rename/` (title, owner-only) prevents shared editors from modifying titles by injecting extra fields into a save payload.

---

## 6. Sharing Workflow

1. Owner opens the Share modal on the editor page (`GET /documents/<id>/shares/` refreshes current access list).
2. Owner enters a collaborator's email (`POST /documents/<id>/share/`).
3. `services.grant_share()` validates email syntax, locates the user case-insensitively, blocks self-sharing, checks for duplicates, and creates `DocumentShare` inside `transaction.atomic()` catching `IntegrityError`.
4. The document immediately appears in the recipient's **Shared With Me** dashboard.
5. Owner revokes access via `POST /documents/<id>/shares/<share_id>/revoke/`, scoped strictly to `document=document` to prevent cross-document revocation.

---

## 7. File Import Workflow

1. User selects a `.txt` file in the Import modal (`POST /documents/import/`).
2. `DocumentImportForm` (`allow_empty_file=True`) passes the file to `services.import_txt_document()`.
3. Service validates:
   - Extension is strictly `.txt`.
   - Size <= 1 MB (`1,048,576` bytes), verified both on metadata and after reading capped bytes into memory.
   - No null bytes (`\x00`).
   - Strict UTF-8 decoding with `utf-8-sig` (handles BOM cleanly).
   - No non-printable binary control characters (tab, CR, LF allowed).
4. Plain text is normalized to LF line endings, converted to a Quill Delta, run through `validate_delta()`, and saved as a new `Document` titled with the sanitized filename stem.
5. Uploaded files are **never written to permanent disk storage**.

---

## 8. Security Considerations

- CSRF protection on all state-changing POST endpoints (`@require_POST`).
- `json_script` for passing DB JSON into frontend JS (no raw inline interpolation).
- Safe DOM rendering in `editor.js` and `dashboard.js` (`textContent` / `createElement`, no `innerHTML` with user-controlled strings).
- Environment-based secrets and production flags (`SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT`, HSTS, `X_FRAME_OPTIONS=DENY`, `SECURE_CONTENT_TYPE_NOSNIFF`).
- Custom `404.html` and self-contained `500.html` templates (never exposing tracebacks in production).

---

## 9. Technology Rationale & Tradeoffs

| Decision | Rationale | Tradeoff |
| --- | --- | --- |
| Monolithic Django + Templates | Fast to build, cohesive security model, minimal operational overhead | Less dynamic than a SPA for complex real-time UI |
| Quill Delta JSON over HTML | Eliminates raw HTML sanitization bugs and pairs naturally with Quill | Restricts supported formats to the explicit allowlist |
| Last-write-wins saving | Simple, reliable persistence within MVP scope | Concurrent edits by two users overwrite each other |
| CDN assets for Bootstrap/Quill | Zero Node build pipeline required | Requires internet access unless vendored locally |
| `404` for unauthorized IDs | Prevents IDOR enumeration | Slightly less explicit than `403` for unshared users |

---

## 10. Intentionally Deprioritized & Next Improvements

**Intentionally deprioritized for MVP:** WebSockets / real-time co-editing, CRDT/OT, comments, version history, email invitations, AI generation, complex RBAC, microservices, Docker/Redis/Celery.

**With another 2–4 hours:**
1. Optimistic concurrency control (`updated_at` / version token check on `/save/`) to warn users instead of silently overwriting concurrent edits.
2. Document version snapshots (last N revisions stored on explicit save).
3. Vendor Bootstrap, Bootstrap Icons, and Quill locally for full offline/self-contained serving via WhiteNoise.
4. Automated browser E2E tests (Playwright) covering Quill formatting round-trips, autosave retry, and modal workflows.
5. Rate limiting on login and upload endpoints for hardened public deployment.
