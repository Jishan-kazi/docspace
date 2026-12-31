"""Backend authorization helpers for Document and DocumentShare."""

from django.core.exceptions import PermissionDenied
from django.http import Http404

from .models import Document, DocumentShare


def is_document_owner(user, document) -> bool:
    return user.is_authenticated and document.owner_id == user.pk


def is_shared_with_user(user, document) -> bool:
    if not user.is_authenticated:
        return False
    return DocumentShare.objects.filter(
        document=document, shared_with_id=user.pk
    ).exists()


def can_view_document(user, document) -> bool:
    return is_document_owner(user, document) or is_shared_with_user(user, document)


def can_edit_document(user, document) -> bool:
    return is_document_owner(user, document) or is_shared_with_user(user, document)


def can_manage_document(user, document) -> bool:
    """Owner-only actions: rename, delete, grant access, revoke access."""
    return is_document_owner(user, document)


def get_accessible_document_or_404(user, document_id):
    """Fetch a document if the user owns it or has a share; otherwise raise 404.

    Returning 404 for unauthorized users avoids leaking whether an arbitrary ID exists.
    """
    document = (
        Document.objects.select_related("owner")
        .filter(pk=document_id)
        .first()
    )
    if document is None:
        raise Http404("Document not found.")

    if is_document_owner(user, document):
        return document, True
    if is_shared_with_user(user, document):
        return document, False

    raise Http404("Document not found.")


def get_owned_document_or_denied(user, document_id):
    """Fetch a document strictly for owner-only operations.

    - Unauthorized users receive 404 (prevents document ID enumeration).
    - Shared users receive 403 PermissionDenied (explicit owner-only boundary).
    """
    document, is_owner = get_accessible_document_or_404(user, document_id)
    if not is_owner:
        raise PermissionDenied("Only the document owner can perform this action.")
    return document
