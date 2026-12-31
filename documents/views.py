"""Views for dashboard, document CRUD, editor persistence, sharing, and TXT import."""

import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import formats, timezone
from django.views.decorators.http import require_GET, require_POST

from .forms import DocumentImportForm, DocumentRenameForm, DocumentShareForm
from .models import Document, DocumentShare
from .permissions import get_accessible_document_or_404, get_owned_document_or_denied
from .services import (
    DocumentServiceError,
    create_document,
    grant_share,
    import_txt_document,
    rename_document,
    revoke_share,
    save_document_content,
)

logger = logging.getLogger("documents")


def _wants_json(request) -> bool:
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
        or request.content_type == "application/json"
    )


def _display_name(user) -> str:
    full_name = user.get_full_name().strip()
    return full_name or user.get_username()


def _serialize_share(share: DocumentShare) -> dict:
    return {
        "id": share.pk,
        "username": share.shared_with.get_username(),
        "display_name": _display_name(share.shared_with),
        "email": share.shared_with.email,
        "created_at": formats.date_format(
            timezone.localtime(share.created_at), "M j, Y"
        ),
        "revoke_url": reverse(
            "documents:share_revoke",
            kwargs={"document_id": share.document_id, "share_id": share.pk},
        ),
    }


def _parse_json_body(request):
    try:
        return json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DocumentServiceError("Invalid JSON request body.") from exc


@login_required
@require_GET
def dashboard(request):
    """Display the authenticated user's owned or shared documents."""
    section = request.GET.get("section", "owned").strip().lower()
    if section not in ("owned", "shared"):
        section = "owned"

    search_query = request.GET.get("q", "").strip()

    owned_qs = Document.objects.filter(owner=request.user).select_related("owner")
    shared_qs = (
        Document.objects.filter(shares__shared_with=request.user)
        .select_related("owner")
        .distinct()
    )

    owned_count = owned_qs.count()
    shared_count = shared_qs.count()

    active_qs = owned_qs if section == "owned" else shared_qs
    if search_query:
        active_qs = active_qs.filter(title__icontains=search_query)

    documents = list(active_qs.order_by("-updated_at"))

    context = {
        "section": section,
        "search_query": search_query,
        "documents": documents,
        "owned_count": owned_count,
        "shared_count": shared_count,
    }
    return render(request, "documents/dashboard.html", context)


@login_required
@require_POST
def document_create(request):
    """Create a blank document with default title 'Untitled document'."""
    document = create_document(owner=request.user, title="Untitled document")
    messages.success(request, "Created a new document.")
    return redirect("documents:editor", document_id=document.pk)


@login_required
@require_GET
def document_editor(request, document_id):
    """Render the Quill.js rich-text editor for an owned or shared document."""
    document, is_owner = get_accessible_document_or_404(request.user, document_id)

    shares = []
    if is_owner:
        share_qs = document.shares.select_related("shared_with").order_by("created_at")
        shares = [_serialize_share(s) for s in share_qs]

    editor_config = {
        "documentId": document.pk,
        "isOwner": is_owner,
        "saveUrl": reverse("documents:save", kwargs={"document_id": document.pk}),
        "renameUrl": (
            reverse("documents:rename", kwargs={"document_id": document.pk})
            if is_owner
            else None
        ),
        "sharesListUrl": (
            reverse("documents:shares_list", kwargs={"document_id": document.pk})
            if is_owner
            else None
        ),
        "shareGrantUrl": (
            reverse("documents:share_grant", kwargs={"document_id": document.pk})
            if is_owner
            else None
        ),
        "initialTitle": document.title,
        "initialUpdatedAt": formats.date_format(
            timezone.localtime(document.updated_at), "M j, Y, g:i A"
        ),
        "autosaveDelayMs": 2000,
    }

    context = {
        "document": document,
        "is_owner": is_owner,
        "owner_display_name": _display_name(document.owner),
        "initial_content": document.content,
        "initial_shares": shares,
        "editor_config": editor_config,
    }
    return render(request, "documents/editor.html", context)


@login_required
@require_POST
def document_save(request, document_id):
    """Validate and save Quill Delta JSON content (owner or shared editor)."""
    document, _ = get_accessible_document_or_404(request.user, document_id)

    try:
        payload = _parse_json_body(request)
    except DocumentServiceError as exc:
        return JsonResponse({"status": "error", "error": str(exc)}, status=400)

    if not isinstance(payload, dict) or "content" not in payload:
        return JsonResponse(
            {"status": "error", "error": "Request must include a 'content' Delta object."},
            status=400,
        )

    try:
        document = save_document_content(document, payload["content"])
    except DocumentServiceError as exc:
        return JsonResponse({"status": "error", "error": str(exc)}, status=400)

    return JsonResponse(
        {
            "status": "ok",
            "message": "Saved",
            "updated_at": document.updated_at.isoformat(),
            "updated_at_display": formats.date_format(
                timezone.localtime(document.updated_at), "M j, Y, g:i A"
            ),
        }
    )


@login_required
@require_POST
def document_rename(request, document_id):
    """Rename a document (owner only)."""
    document = get_owned_document_or_denied(request.user, document_id)

    if request.content_type == "application/json":
        try:
            payload = _parse_json_body(request)
        except DocumentServiceError as exc:
            return JsonResponse({"status": "error", "error": str(exc)}, status=400)
        raw_title = payload.get("title") if isinstance(payload, dict) else None
    else:
        form = DocumentRenameForm(request.POST)
        if not form.is_valid():
            error_msg = next(iter(form.errors.values()))[0]
            if _wants_json(request):
                return JsonResponse({"status": "error", "error": error_msg}, status=400)
            messages.error(request, error_msg)
            return redirect("documents:dashboard")
        raw_title = form.cleaned_data["title"]

    try:
        document = rename_document(document, raw_title)
    except DocumentServiceError as exc:
        if _wants_json(request):
            return JsonResponse({"status": "error", "error": str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect("documents:dashboard")

    if _wants_json(request):
        return JsonResponse(
            {
                "status": "ok",
                "title": document.title,
                "message": "Document renamed.",
                "updated_at_display": formats.date_format(
                    timezone.localtime(document.updated_at), "M j, Y, g:i A"
                ),
            }
        )

    messages.success(request, f'Renamed document to "{document.title}".')
    return redirect("documents:dashboard")


@login_required
@require_POST
def document_delete(request, document_id):
    """Delete a document (owner only)."""
    document = get_owned_document_or_denied(request.user, document_id)
    title = document.title
    document_pk = document.pk
    document.delete()
    logger.info("Document deleted id=%s owner=%s", document_pk, request.user.get_username())

    if _wants_json(request):
        return JsonResponse({"status": "ok", "message": f'Deleted "{title}".'})

    messages.success(request, f'Deleted "{title}".')
    return redirect("documents:dashboard")


@login_required
@require_GET
def document_shares_list(request, document_id):
    """Return users with access to a document (owner only)."""
    document = get_owned_document_or_denied(request.user, document_id)
    shares = document.shares.select_related("shared_with").order_by("created_at")
    return JsonResponse({"shares": [_serialize_share(s) for s in shares]})


@login_required
@require_POST
def document_share_grant(request, document_id):
    """Grant edit access to an existing user by email (owner only)."""
    document = get_owned_document_or_denied(request.user, document_id)

    if request.content_type == "application/json":
        try:
            payload = _parse_json_body(request)
        except DocumentServiceError as exc:
            return JsonResponse({"status": "error", "error": str(exc)}, status=400)
        raw_email = payload.get("email") if isinstance(payload, dict) else None
    else:
        form = DocumentShareForm(request.POST)
        if not form.is_valid():
            error_msg = next(iter(form.errors.values()))[0]
            if _wants_json(request):
                return JsonResponse({"status": "error", "error": error_msg}, status=400)
            messages.error(request, error_msg)
            return redirect("documents:editor", document_id=document.pk)
        raw_email = form.cleaned_data["email"]

    try:
        share = grant_share(document, raw_email)
    except DocumentServiceError as exc:
        if _wants_json(request):
            return JsonResponse({"status": "error", "error": str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect("documents:editor", document_id=document.pk)

    if _wants_json(request):
        return JsonResponse(
            {
                "status": "ok",
                "message": f"Shared with {share.shared_with.email}.",
                "share": _serialize_share(share),
            },
            status=201,
        )

    messages.success(request, f"Shared with {share.shared_with.email}.")
    return redirect("documents:editor", document_id=document.pk)


@login_required
@require_POST
def document_share_revoke(request, document_id, share_id):
    """Revoke a user's access to a document (owner only)."""
    document = get_owned_document_or_denied(request.user, document_id)

    try:
        share = revoke_share(document, share_id)
    except DocumentServiceError as exc:
        if _wants_json(request):
            return JsonResponse({"status": "error", "error": str(exc)}, status=404)
        messages.error(request, str(exc))
        return redirect("documents:editor", document_id=document.pk)

    message = f"Removed access for {share.shared_with.email}."
    if _wants_json(request):
        return JsonResponse({"status": "ok", "message": message})

    messages.success(request, message)
    return redirect("documents:editor", document_id=document.pk)


@login_required
@require_POST
def document_import(request):
    """Import a .txt file into a new editable document without persisting the file."""
    form = DocumentImportForm(request.POST, request.FILES)
    if not form.is_valid():
        error_msg = next(iter(form.errors.values()))[0]
        if _wants_json(request):
            return JsonResponse({"status": "error", "error": error_msg}, status=400)
        messages.error(request, error_msg)
        return redirect("documents:dashboard")

    try:
        document = import_txt_document(request.user, form.cleaned_data["file"])
    except DocumentServiceError as exc:
        if _wants_json(request):
            return JsonResponse({"status": "error", "error": str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect("documents:dashboard")

    redirect_url = reverse("documents:editor", kwargs={"document_id": document.pk})
    if _wants_json(request):
        return JsonResponse(
            {
                "status": "ok",
                "document_id": document.pk,
                "title": document.title,
                "redirect_url": redirect_url,
            },
            status=201,
        )

    messages.success(request, f'Imported "{document.title}".')
    return redirect(redirect_url)
