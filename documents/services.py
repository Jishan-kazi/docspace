"""Reusable domain services for validation, persistence, sharing, and TXT import."""

import json
import logging
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction

from .models import Document, DocumentShare, default_document_content

logger = logging.getLogger("documents")

User = get_user_model()

# Explicit allowlist matching the Quill.js 2.x editor toolbar configuration.
ALLOWED_OP_KEYS = frozenset({"insert", "attributes"})
ALLOWED_BOOL_ATTRIBUTES = frozenset({"bold", "italic", "underline", "strike"})
ALLOWED_HEADER_VALUES = frozenset({1, 2, 3})
ALLOWED_SIZE_VALUES = frozenset({"small", "large", "huge"})
ALLOWED_LIST_VALUES = frozenset({"ordered", "bullet"})
ALLOWED_ALIGN_VALUES = frozenset({"center", "right", "justify"})
MAX_DELTA_OPS = 50000
MAX_TITLE_LENGTH = 255


class DocumentServiceError(Exception):
    """Domain validation error safe to display directly to end users."""


def validate_title(raw_title) -> str:
    """Validate and normalize a document title."""
    if not isinstance(raw_title, str):
        raise DocumentServiceError("Document title must be text.")

    title = raw_title.strip()
    if not title:
        raise DocumentServiceError("Document title cannot be empty.")

    if len(title) > MAX_TITLE_LENGTH:
        raise DocumentServiceError(
            f"Document title cannot exceed {MAX_TITLE_LENGTH} characters."
        )

    if any(ord(ch) < 32 or ord(ch) == 127 for ch in title):
        raise DocumentServiceError("Document title contains invalid control characters.")

    return title


def _validate_attributes(attributes) -> dict:
    """Validate Quill Delta formatting attributes against the explicit allowlist."""
    if not isinstance(attributes, dict):
        raise DocumentServiceError("Formatting attributes must be an object.")

    cleaned = {}
    for key, value in attributes.items():
        if key in ALLOWED_BOOL_ATTRIBUTES:
            if not isinstance(value, bool):
                raise DocumentServiceError(
                    f"Formatting attribute '{key}' must be a boolean."
                )
            if value:
                cleaned[key] = True
        elif key == "header":
            if isinstance(value, bool) or not isinstance(value, int):
                raise DocumentServiceError("Heading level must be an integer (1-3).")
            if value not in ALLOWED_HEADER_VALUES:
                raise DocumentServiceError("Unsupported heading level. Allowed: 1, 2, 3.")
            cleaned[key] = value
        elif key == "size":
            if not isinstance(value, str) or value not in ALLOWED_SIZE_VALUES:
                raise DocumentServiceError(
                    "Unsupported font size. Allowed: small, large, huge."
                )
            cleaned[key] = value
        elif key == "list":
            if not isinstance(value, str) or value not in ALLOWED_LIST_VALUES:
                raise DocumentServiceError(
                    "Unsupported list style. Allowed: ordered, bullet."
                )
            cleaned[key] = value
        elif key == "align":
            if not isinstance(value, str) or value not in ALLOWED_ALIGN_VALUES:
                raise DocumentServiceError(
                    "Unsupported alignment. Allowed: center, right, justify."
                )
            cleaned[key] = value
        else:
            raise DocumentServiceError(f"Unsupported formatting attribute: '{key}'.")

    return cleaned


def validate_delta(payload) -> dict:
    """Validate a Quill Delta JSON object.

    Permits only plain-text `insert` string operations with allowlisted formatting
    attributes. Rejects embeds (images, videos, arbitrary objects), `retain`/`delete`
    operations, unknown keys, and oversized payloads.
    """
    if not isinstance(payload, dict):
        raise DocumentServiceError("Document content must be a valid Delta object.")

    extra_keys = set(payload.keys()) - {"ops"}
    if extra_keys:
        raise DocumentServiceError("Document content contains unexpected top-level keys.")

    ops = payload.get("ops")
    if not isinstance(ops, list):
        raise DocumentServiceError("Document content must include an 'ops' list.")

    if len(ops) > MAX_DELTA_OPS:
        raise DocumentServiceError("Document contains too many formatting operations.")

    max_bytes = getattr(settings, "DOCSPACE_MAX_DELTA_BYTES", 2 * 1024 * 1024)
    try:
        serialized_size = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise DocumentServiceError("Document content could not be serialized.") from exc

    if serialized_size > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise DocumentServiceError(
            f"Document content exceeds the maximum allowed size ({max_mb} MB)."
        )

    cleaned_ops = []
    for op in ops:
        if not isinstance(op, dict):
            raise DocumentServiceError("Each Delta operation must be an object.")

        if not set(op.keys()).issubset(ALLOWED_OP_KEYS):
            raise DocumentServiceError(
                "Only 'insert' operations with supported formatting are permitted."
            )

        if "insert" not in op:
            raise DocumentServiceError("Each Delta operation must contain 'insert'.")

        insert_value = op["insert"]
        if not isinstance(insert_value, str):
            raise DocumentServiceError(
                "Embedded objects (such as images or videos) are not supported."
            )

        cleaned_op = {"insert": insert_value}
        if "attributes" in op:
            cleaned_attrs = _validate_attributes(op["attributes"])
            if cleaned_attrs:
                cleaned_op["attributes"] = cleaned_attrs

        cleaned_ops.append(cleaned_op)

    if not cleaned_ops:
        return default_document_content()

    return {"ops": cleaned_ops}


def create_document(owner, title="Untitled document", content=None) -> Document:
    """Create a new document for the given owner."""
    validated_title = validate_title(title)
    validated_content = (
        validate_delta(content) if content is not None else default_document_content()
    )
    document = Document.objects.create(
        owner=owner,
        title=validated_title,
        content=validated_content,
    )
    logger.info("Document created id=%s owner=%s", document.pk, owner.get_username())
    return document


def rename_document(document: Document, raw_title: str) -> Document:
    """Rename a document after validating the title."""
    document.title = validate_title(raw_title)
    document.save(update_fields=["title", "updated_at"])
    logger.info("Document renamed id=%s", document.pk)
    return document


def save_document_content(document: Document, delta_payload) -> Document:
    """Validate and persist Quill Delta content."""
    validated_content = validate_delta(delta_payload)
    document.content = validated_content
    document.save(update_fields=["content", "updated_at"])
    logger.info("Document saved id=%s", document.pk)
    return document


def grant_share(document: Document, raw_email: str) -> DocumentShare:
    """Grant edit access on a document to an existing user identified by email."""
    if not isinstance(raw_email, str):
        raise DocumentServiceError("Please enter a valid email address.")

    email = raw_email.strip().lower()
    try:
        validate_email(email)
    except ValidationError as exc:
        raise DocumentServiceError("Please enter a valid email address.") from exc

    target_user = User.objects.filter(email__iexact=email).first()
    if target_user is None:
        raise DocumentServiceError("No user account found with that email address.")

    if target_user.pk == document.owner_id:
        raise DocumentServiceError("You cannot share a document with yourself.")

    if DocumentShare.objects.filter(
        document=document, shared_with=target_user
    ).exists():
        raise DocumentServiceError("This document is already shared with that user.")

    try:
        with transaction.atomic():
            share = DocumentShare.objects.create(
                document=document,
                shared_with=target_user,
            )
    except IntegrityError as exc:
        raise DocumentServiceError(
            "This document is already shared with that user."
        ) from exc

    logger.info(
        "Document shared id=%s with_user=%s",
        document.pk,
        target_user.get_username(),
    )
    return share


def revoke_share(document: Document, share_id: int) -> DocumentShare:
    """Revoke an existing share record belonging to the given document."""
    share = (
        DocumentShare.objects.select_related("shared_with")
        .filter(pk=share_id, document=document)
        .first()
    )
    if share is None:
        raise DocumentServiceError("Sharing record not found.")

    revoked_username = share.shared_with.get_username()
    share.delete()
    logger.info("Document share revoked id=%s user=%s", document.pk, revoked_username)
    return share


def text_to_delta(text: str) -> dict:
    """Convert normalized plain text into a valid Quill Delta structure."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized:
        return default_document_content()
    if not normalized.endswith("\n"):
        normalized = f"{normalized}\n"
    return validate_delta({"ops": [{"insert": normalized}]})


def _extract_title_from_filename(filename: str) -> str:
    """Extract a safe document title from an uploaded filename stem."""
    basename = Path(filename).name
    stem = Path(basename).stem
    cleaned = "".join(ch for ch in stem if ord(ch) >= 32 and ord(ch) != 127).strip()
    if not cleaned:
        return "Imported document"
    return cleaned[:MAX_TITLE_LENGTH]


def import_txt_document(owner, uploaded_file) -> Document:
    """Validate an uploaded .txt file and create a new Document without storing the file."""
    if uploaded_file is None:
        raise DocumentServiceError("Please select a .txt file to import.")

    original_name = getattr(uploaded_file, "name", "") or ""
    if not original_name or Path(original_name).suffix.lower() != ".txt":
        raise DocumentServiceError("Only plain-text (.txt) files are supported.")

    max_bytes = getattr(settings, "DOCSPACE_MAX_IMPORT_BYTES", 1 * 1024 * 1024)
    if uploaded_file.size > max_bytes:
        raise DocumentServiceError("File size exceeds the 1 MB maximum limit.")

    # Read once into memory; never persist the uploaded file on disk.
    raw_bytes = uploaded_file.read(max_bytes + 1)
    if len(raw_bytes) > max_bytes:
        raise DocumentServiceError("File size exceeds the 1 MB maximum limit.")

    if b"\x00" in raw_bytes:
        raise DocumentServiceError(
            "Invalid file content. Binary files are not allowed."
        )

    try:
        decoded_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentServiceError(
            "Unable to decode file. Please upload a valid UTF-8 encoded .txt file."
        ) from exc

    # Reject binary/non-printable control characters while allowing tab, CR, and LF.
    if any(
        (ord(ch) < 32 and ch not in ("\t", "\n", "\r")) or ord(ch) == 127
        for ch in decoded_text
    ):
        raise DocumentServiceError(
            "Invalid file content. Only plain-text UTF-8 files are supported."
        )

    title = _extract_title_from_filename(original_name)
    delta_content = text_to_delta(decoded_text)
    document = create_document(owner=owner, title=title, content=delta_content)
    logger.info("Document imported from TXT id=%s owner=%s", document.pk, owner.get_username())
    return document
