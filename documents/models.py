from django.conf import settings
from django.db import models


def default_document_content():
    """Return a valid empty Quill Delta structure."""
    return {"ops": [{"insert": "\n"}]}


class Document(models.Model):
    """A rich-text document whose content is stored as a validated Quill Delta."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_documents",
    )
    title = models.CharField(max_length=255, default="Untitled document")
    content = models.JSONField(default=default_document_content)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["owner", "-updated_at"], name="doc_owner_updated_idx"),
            models.Index(fields=["-updated_at"], name="doc_updated_idx"),
        ]

    def __str__(self):
        return f"{self.title} ({self.owner.get_username()})"


class DocumentShare(models.Model):
    """Grants a specific user edit access to a document owned by someone else."""

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="shares",
    )
    shared_with = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="shared_documents",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "shared_with"],
                name="unique_document_share",
            )
        ]
        indexes = [
            models.Index(
                fields=["shared_with", "document"],
                name="docshare_user_doc_idx",
            ),
        ]

    def __str__(self):
        return f"{self.document.title} -> {self.shared_with.get_username()}"
