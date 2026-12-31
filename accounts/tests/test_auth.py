from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from documents.models import Document, DocumentShare

User = get_user_model()


class AuthenticationAndAccessTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password="StrongPassword123!"
        )
        self.doc = Document.objects.create(owner=self.alice, title="Alice Secret")

    def test_unauthenticated_users_cannot_access_protected_routes(self):
        login_url = reverse("accounts:login")
        protected_get = [
            reverse("documents:dashboard"),
            reverse("documents:editor", kwargs={"document_id": self.doc.pk}),
            reverse("documents:shares_list", kwargs={"document_id": self.doc.pk}),
        ]
        for url in protected_get:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, f"Expected redirect for GET {url}")
            self.assertTrue(response["Location"].startswith(login_url))

        protected_post = [
            reverse("documents:create"),
            reverse("documents:import"),
            reverse("documents:save", kwargs={"document_id": self.doc.pk}),
            reverse("documents:rename", kwargs={"document_id": self.doc.pk}),
            reverse("documents:delete", kwargs={"document_id": self.doc.pk}),
            reverse("documents:share_grant", kwargs={"document_id": self.doc.pk}),
            reverse(
                "documents:share_revoke",
                kwargs={"document_id": self.doc.pk, "share_id": 1},
            ),
        ]
        for url in protected_post:
            response = self.client.post(url, {})
            self.assertEqual(response.status_code, 302, f"Expected redirect for POST {url}")
            self.assertTrue(response["Location"].startswith(login_url))

    def test_login_and_logout_flow(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "alice", "password": "StrongPassword123!"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "alice")
        self.assertContains(response, "My Documents")

        # GET logout must be rejected (POST-only).
        get_logout = self.client.get(reverse("accounts:logout"))
        self.assertEqual(get_logout.status_code, 405)

        post_logout = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(post_logout, reverse("accounts:login"))

    def test_health_endpoint(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "connected"})

    def test_seed_demo_command_is_idempotent(self):
        User.objects.all().delete()
        call_command("seed_demo", verbosity=0)
        user_count_1 = User.objects.count()
        doc_count_1 = Document.objects.count()
        share_count_1 = DocumentShare.objects.count()

        call_command("seed_demo", verbosity=0)
        self.assertEqual(User.objects.count(), user_count_1)
        self.assertEqual(Document.objects.count(), doc_count_1)
        self.assertEqual(DocumentShare.objects.count(), share_count_1)

        alice = User.objects.get(username="alice")
        bob = User.objects.get(username="bob")
        charlie = User.objects.get(username="charlie")

        self.assertTrue(
            DocumentShare.objects.filter(document__owner=alice, shared_with=bob).exists()
        )
        self.assertFalse(
            DocumentShare.objects.filter(document__owner=alice, shared_with=charlie).exists()
        )
