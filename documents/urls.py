from django.urls import path

from . import views

app_name = "documents"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("documents/create/", views.document_create, name="create"),
    path("documents/import/", views.document_import, name="import"),
    path("documents/<int:document_id>/", views.document_editor, name="editor"),
    path("documents/<int:document_id>/save/", views.document_save, name="save"),
    path("documents/<int:document_id>/rename/", views.document_rename, name="rename"),
    path("documents/<int:document_id>/delete/", views.document_delete, name="delete"),
    path(
        "documents/<int:document_id>/shares/",
        views.document_shares_list,
        name="shares_list",
    ),
    path(
        "documents/<int:document_id>/share/",
        views.document_share_grant,
        name="share_grant",
    ),
    path(
        "documents/<int:document_id>/shares/<int:share_id>/revoke/",
        views.document_share_revoke,
        name="share_revoke",
    ),
]
