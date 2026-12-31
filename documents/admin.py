from django.contrib import admin

from .models import Document, DocumentShare


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "created_at", "updated_at")
    list_filter = ("created_at", "updated_at")
    search_fields = ("title", "owner__username", "owner__email")
    readonly_fields = ("created_at", "updated_at")


@admin.register(DocumentShare)
class DocumentShareAdmin(admin.ModelAdmin):
    list_display = ("document", "shared_with", "created_at")
    list_filter = ("created_at",)
    search_fields = (
        "document__title",
        "shared_with__username",
        "shared_with__email",
    )
    readonly_fields = ("created_at",)
