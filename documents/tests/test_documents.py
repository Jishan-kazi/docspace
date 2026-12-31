import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from documents.models import Document, DocumentShare

User = get_user_model()


class DocumentCrudTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password="StrongPassword123!"
        )
        self.bob = User.objects.create_user(
            username="bob", email="bob@example.com", password="StrongPassword123!"
        )
        self.client.force_login(self.alice)

    def test_authenticated_user_can_create_document(self):
        response = self.client.post(reverse("documents:create"))
        self.assertEqual(Document.objects.count(), 1)
        doc = Document.objects.first()
        self.assertEqual(doc.owner, self.alice)
        self.assertEqual(doc.title, "Untitled document")
        self.assertEqual(doc.content, {"ops": [{"insert": "\n"}]})
        self.assertRedirects(
            response, reverse("documents:editor", kwargs={"document_id": doc.pk})
        )

    def test_rich_text_content_saved_and_retrieved_correctly(self):
        doc = Document.objects.create(owner=self.alice, title="Formatted Doc")
        delta = {
            "ops": [
                {"insert": "Heading"},
                {"insert": "\n", "attributes": {"header": 1}},
                {"insert": "Bold", "attributes": {"bold": True}},
                {"insert": " and "},
                {"insert": "italic", "attributes": {"italic": True}},
                {"insert": " and "},
                {"insert": "underlined", "attributes": {"underline": True}},
                {"insert": " and "},
                {"insert": "struck", "attributes": {"strike": True}},
                {"insert": "\n"},
                {"insert": "Big", "attributes": {"size": "large"}},
                {"insert": "\n", "attributes": {"align": "center"}},
                {"insert": "Item one"},
                {"insert": "\n", "attributes": {"list": "ordered"}},
                {"insert": "Bullet one"},
                {"insert": "\n", "attributes": {"list": "bullet"}},
            ]
        }

        save_resp = self.client.post(
            reverse("documents:save", kwargs={"document_id": doc.pk}),
            data=json.dumps({"content": delta}),
            content_type="application/json",
        )
        self.assertEqual(save_resp.status_code, 200)
        self.assertEqual(save_resp.json()["status"], "ok")

        doc.refresh_from_db()
        self.assertEqual(doc.content, delta)

        editor_resp = self.client.get(
            reverse("documents:editor", kwargs={"document_id": doc.pk})
        )
        self.assertEqual(editor_resp.status_code, 200)
        self.assertContains(editor_resp, 'id="initial-delta"')
        self.assertEqual(editor_resp.context["initial_content"], delta)

    def test_owner_can_rename_document_and_invalid_titles_rejected(self):
        doc = Document.objects.create(owner=self.alice, title="Original Title")
        rename_url = reverse("documents:rename", kwargs={"document_id": doc.pk})

        # Valid rename via JSON
        resp = self.client.post(
            rename_url,
            data=json.dumps({"title": "  Updated Title  "}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        doc.refresh_from_db()
        self.assertEqual(doc.title, "Updated Title")

        # Empty title rejected
        bad_empty = self.client.post(
            rename_url,
            data=json.dumps({"title": "   "}),
            content_type="application/json",
        )
        self.assertEqual(bad_empty.status_code, 400)
        doc.refresh_from_db()
        self.assertEqual(doc.title, "Updated Title")

        # Excessively long title rejected
        bad_long = self.client.post(
            rename_url,
            data=json.dumps({"title": "a" * 256}),
            content_type="application/json",
        )
        self.assertEqual(bad_long.status_code, 400)
        doc.refresh_from_db()
        self.assertEqual(doc.title, "Updated Title")

    def test_owner_can_delete_document(self):
        doc = Document.objects.create(owner=self.alice, title="Disposable")
        delete_url = reverse("documents:delete", kwargs={"document_id": doc.pk})
        # GET rejected
        self.assertEqual(self.client.get(delete_url).status_code, 405)

        resp = self.client.post(delete_url)
        self.assertRedirects(resp, reverse("documents:dashboard"))
        self.assertFalse(Document.objects.filter(pk=doc.pk).exists())

    def test_dashboard_filtering_and_search(self):
        d1 = Document.objects.create(owner=self.alice, title="Quarterly Report")
        d2 = Document.objects.create(owner=self.alice, title="Meeting Agenda")
        bob_doc = Document.objects.create(owner=self.bob, title="Shared Strategy")
        bob_private = Document.objects.create(owner=self.bob, title="Bob Private")
        DocumentShare.objects.create(document=bob_doc, shared_with=self.alice)

        # Owned section shows only Alice's docs
        owned_resp = self.client.get(reverse("documents:dashboard"))
        self.assertContains(owned_resp, d1.title)
        self.assertContains(owned_resp, d2.title)
        self.assertNotContains(owned_resp, bob_doc.title)
        self.assertNotContains(owned_resp, bob_private.title)

        # Search narrows by title
        search_resp = self.client.get(
            reverse("documents:dashboard"), {"section": "owned", "q": "quarter"}
        )
        self.assertContains(search_resp, d1.title)
        self.assertNotContains(search_resp, d2.title)

        # Shared section shows only shared docs
        shared_resp = self.client.get(
            reverse("documents:dashboard"), {"section": "shared"}
        )
        self.assertContains(shared_resp, bob_doc.title)
        self.assertNotContains(shared_resp, bob_private.title)
        self.assertNotContains(shared_resp, d1.title)
