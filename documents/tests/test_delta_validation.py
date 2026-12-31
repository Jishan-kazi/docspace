import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from documents.models import Document
from documents.services import DocumentServiceError, validate_delta

User = get_user_model()


class DeltaValidationTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password="StrongPassword123!"
        )
        self.doc = Document.objects.create(
            owner=self.alice,
            title="Validation Target",
            content={"ops": [{"insert": "Original safe content\n"}]},
        )
        self.client.force_login(self.alice)

    def test_rejects_invalid_structures_and_embeds(self):
        invalid_payloads = [
            "not a dict",
            ["ops"],
            {},
            {"ops": "not a list"},
            {"ops": [], "extra": True},
            {"ops": ["not a dict"]},
            {"ops": [{"retain": 5}]},
            {"ops": [{"delete": 2}]},
            {"ops": [{"insert": "hi", "extra": 1}]},
            {"ops": [{"insert": {"image": "https://evil.example/a.png"}}]},
            {"ops": [{"insert": {"video": "https://evil.example/v.mp4"}}]},
            {"ops": [{"insert": "text", "attributes": {"color": "red"}}]},
            {"ops": [{"insert": "text", "attributes": {"onclick": "alert(1)"}}]},
            {"ops": [{"insert": "text", "attributes": {"bold": "true"}}]},
            {"ops": [{"insert": "\n", "attributes": {"header": 4}}]},
            {"ops": [{"insert": "\n", "attributes": {"header": True}}]},
            {"ops": [{"insert": "text", "attributes": {"size": "massive"}}]},
            {"ops": [{"insert": "\n", "attributes": {"list": "check"}}]},
            {"ops": [{"insert": "\n", "attributes": {"align": "diagonal"}}]},
        ]
        for payload in invalid_payloads:
            with self.assertRaises(
                DocumentServiceError, msg=f"Should reject payload: {payload!r}"
            ):
                validate_delta(payload)

    def test_rejects_oversized_delta(self):
        huge = {"ops": [{"insert": "x" * (2 * 1024 * 1024 + 10)}]}
        with self.assertRaises(DocumentServiceError):
            validate_delta(huge)

    def test_save_endpoint_rejects_invalid_delta_and_preserves_existing(self):
        resp = self.client.post(
            reverse("documents:save", kwargs={"document_id": self.doc.pk}),
            data=json.dumps(
                {"content": {"ops": [{"insert": {"image": "javascript:alert(1)"}}]}}
            ),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)
        self.doc.refresh_from_db()
        self.assertEqual(
            self.doc.content, {"ops": [{"insert": "Original safe content\n"}]}
        )

    def test_accepts_all_supported_formats(self):
        valid = {
            "ops": [
                {"insert": "Title"},
                {"insert": "\n", "attributes": {"header": 2}},
                {
                    "insert": "Styled",
                    "attributes": {
                        "bold": True,
                        "italic": True,
                        "underline": True,
                        "strike": True,
                        "size": "huge",
                    },
                },
                {"insert": "\n", "attributes": {"align": "justify"}},
                {"insert": "First"},
                {"insert": "\n", "attributes": {"list": "ordered"}},
                {"insert": "Second"},
                {"insert": "\n", "attributes": {"list": "bullet"}},
            ]
        }
        cleaned = validate_delta(valid)
        self.assertEqual(cleaned, valid)
