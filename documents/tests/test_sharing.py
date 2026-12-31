import json

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from documents.models import Document, DocumentShare

User = get_user_model()


class SharingAndPermissionTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password="StrongPassword123!"
        )
        self.bob = User.objects.create_user(
            username="bob", email="bob@example.com", password="StrongPassword123!"
        )
        self.charlie = User.objects.create_user(
            username="charlie", email="charlie@example.com", password="StrongPassword123!"
        )
        self.doc = Document.objects.create(
            owner=self.alice,
            title="Alice Roadmap",
            content={"ops": [{"insert": "Initial roadmap\n"}]},
        )

    def test_owner_can_grant_share_and_shared_user_sees_and_edits(self):
        self.client.force_login(self.alice)
        grant_url = reverse("documents:share_grant", kwargs={"document_id": self.doc.pk})
        resp = self.client.post(
            grant_url,
            data=json.dumps({"email": "BOB@EXAMPLE.COM"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(
            DocumentShare.objects.filter(document=self.doc, shared_with=self.bob).exists()
        )

        # Bob sees doc in Shared With Me, can view and edit content
        self.client.force_login(self.bob)
        dash = self.client.get(reverse("documents:dashboard"), {"section": "shared"})
        self.assertContains(dash, self.doc.title)

        editor = self.client.get(
            reverse("documents:editor", kwargs={"document_id": self.doc.pk})
        )
        self.assertEqual(editor.status_code, 200)
        self.assertFalse(editor.context["is_owner"])

        updated_delta = {"ops": [{"insert": "Updated by Bob\n"}]}
        save_resp = self.client.post(
            reverse("documents:save", kwargs={"document_id": self.doc.pk}),
            data=json.dumps({"content": updated_delta}),
            content_type="application/json",
        )
        self.assertEqual(save_resp.status_code, 200)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.content, updated_delta)

    def test_shared_user_cannot_rename_delete_or_manage_sharing(self):
        share = DocumentShare.objects.create(document=self.doc, shared_with=self.bob)
        self.client.force_login(self.bob)

        rename_resp = self.client.post(
            reverse("documents:rename", kwargs={"document_id": self.doc.pk}),
            data=json.dumps({"title": "Hijacked Title"}),
            content_type="application/json",
        )
        self.assertEqual(rename_resp.status_code, 403)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.title, "Alice Roadmap")

        delete_resp = self.client.post(
            reverse("documents:delete", kwargs={"document_id": self.doc.pk})
        )
        self.assertEqual(delete_resp.status_code, 403)
        self.assertTrue(Document.objects.filter(pk=self.doc.pk).exists())

        list_resp = self.client.get(
            reverse("documents:shares_list", kwargs={"document_id": self.doc.pk})
        )
        self.assertEqual(list_resp.status_code, 403)

        grant_resp = self.client.post(
            reverse("documents:share_grant", kwargs={"document_id": self.doc.pk}),
            data=json.dumps({"email": self.charlie.email}),
            content_type="application/json",
        )
        self.assertEqual(grant_resp.status_code, 403)
        self.assertFalse(
            DocumentShare.objects.filter(
                document=self.doc, shared_with=self.charlie
            ).exists()
        )

        revoke_resp = self.client.post(
            reverse(
                "documents:share_revoke",
                kwargs={"document_id": self.doc.pk, "share_id": share.pk},
            )
        )
        self.assertEqual(revoke_resp.status_code, 403)
        self.assertTrue(DocumentShare.objects.filter(pk=share.pk).exists())

    def test_unauthorized_user_cannot_view_or_modify_document(self):
        DocumentShare.objects.create(document=self.doc, shared_with=self.bob)
        self.client.force_login(self.charlie)

        # Does not appear in Charlie's dashboard
        dash_owned = self.client.get(reverse("documents:dashboard"))
        dash_shared = self.client.get(
            reverse("documents:dashboard"), {"section": "shared"}
        )
        self.assertNotContains(dash_owned, self.doc.title)
        self.assertNotContains(dash_shared, self.doc.title)

        # IDOR attempts all return 404
        self.assertEqual(
            self.client.get(
                reverse("documents:editor", kwargs={"document_id": self.doc.pk})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("documents:save", kwargs={"document_id": self.doc.pk}),
                data=json.dumps({"content": {"ops": [{"insert": "Hacked\n"}]}}),
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("documents:rename", kwargs={"document_id": self.doc.pk}),
                data=json.dumps({"title": "Hacked"}),
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("documents:delete", kwargs={"document_id": self.doc.pk})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("documents:share_grant", kwargs={"document_id": self.doc.pk}),
                data=json.dumps({"email": self.charlie.email}),
                content_type="application/json",
            ).status_code,
            404,
        )
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.title, "Alice Roadmap")
        self.assertEqual(self.doc.content, {"ops": [{"insert": "Initial roadmap\n"}]})

    def test_duplicate_self_invalid_and_missing_user_shares_rejected(self):
        self.client.force_login(self.alice)
        grant_url = reverse("documents:share_grant", kwargs={"document_id": self.doc.pk})

        # Invalid email
        bad_email = self.client.post(
            grant_url,
            data=json.dumps({"email": "not-an-email"}),
            content_type="application/json",
        )
        self.assertEqual(bad_email.status_code, 400)

        # Non-existent user
        missing = self.client.post(
            grant_url,
            data=json.dumps({"email": "nobody@example.com"}),
            content_type="application/json",
        )
        self.assertEqual(missing.status_code, 400)

        # Self-sharing rejected
        self_share = self.client.post(
            grant_url,
            data=json.dumps({"email": self.alice.email}),
            content_type="application/json",
        )
        self.assertEqual(self_share.status_code, 400)

        # Valid share then duplicate rejected
        first = self.client.post(
            grant_url,
            data=json.dumps({"email": self.bob.email}),
            content_type="application/json",
        )
        self.assertEqual(first.status_code, 201)

        dup = self.client.post(
            grant_url,
            data=json.dumps({"email": self.bob.email}),
            content_type="application/json",
        )
        self.assertEqual(dup.status_code, 400)
        self.assertEqual(DocumentShare.objects.filter(document=self.doc).count(), 1)

        # Database unique constraint also blocks duplicates
        with self.assertRaises(IntegrityError):
            DocumentShare.objects.create(document=self.doc, shared_with=self.bob)

    def test_revoked_user_loses_access_immediately(self):
        share = DocumentShare.objects.create(document=self.doc, shared_with=self.bob)

        self.client.force_login(self.alice)
        revoke_resp = self.client.post(
            reverse(
                "documents:share_revoke",
                kwargs={"document_id": self.doc.pk, "share_id": share.pk},
            ),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(revoke_resp.status_code, 200)
        self.assertFalse(DocumentShare.objects.filter(pk=share.pk).exists())

        self.client.force_login(self.bob)
        self.assertEqual(
            self.client.get(
                reverse("documents:editor", kwargs={"document_id": self.doc.pk})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("documents:save", kwargs={"document_id": self.doc.pk}),
                data=json.dumps({"content": {"ops": [{"insert": "Late edit\n"}]}}),
                content_type="application/json",
            ).status_code,
            404,
        )
        dash = self.client.get(reverse("documents:dashboard"), {"section": "shared"})
        self.assertNotContains(dash, self.doc.title)

    def test_cross_document_revoke_rejected(self):
        other_doc = Document.objects.create(owner=self.alice, title="Other Doc")
        other_share = DocumentShare.objects.create(
            document=other_doc, shared_with=self.bob
        )

        self.client.force_login(self.alice)
        resp = self.client.post(
            reverse(
                "documents:share_revoke",
                kwargs={"document_id": self.doc.pk, "share_id": other_share.pk},
            ),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(DocumentShare.objects.filter(pk=other_share.pk).exists())
