from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from documents.models import Document

User = get_user_model()


class TxtImportTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password="StrongPassword123!"
        )
        self.client.force_login(self.alice)
        self.import_url = reverse("documents:import")

    def test_valid_utf8_txt_import_creates_editable_document(self):
        upload = SimpleUploadedFile(
            "Meeting Notes.txt",
            "Hello team!\r\nSecond line.".encode("utf-8"),
            content_type="text/plain",
        )
        resp = self.client.post(self.import_url, {"file": upload})
        self.assertEqual(Document.objects.count(), 1)
        doc = Document.objects.first()
        self.assertEqual(doc.title, "Meeting Notes")
        self.assertEqual(doc.content, {"ops": [{"insert": "Hello team!\nSecond line.\n"}]})
        self.assertRedirects(
            resp, reverse("documents:editor", kwargs={"document_id": doc.pk})
        )

    def test_utf8_bom_txt_import_strips_bom(self):
        content_with_bom = "\ufeffQuarterly Highlights\nItem 1".encode("utf-8")
        upload = SimpleUploadedFile(
            "highlights.txt", content_with_bom, content_type="text/plain"
        )
        resp = self.client.post(
            self.import_url,
            {"file": upload},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp.status_code, 201)
        doc = Document.objects.first()
        self.assertEqual(doc.content, {"ops": [{"insert": "Quarterly Highlights\nItem 1\n"}]})

    def test_empty_txt_file_handled_gracefully(self):
        upload = SimpleUploadedFile("blank.txt", b"", content_type="text/plain")
        resp = self.client.post(
            self.import_url,
            {"file": upload},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp.status_code, 201)
        doc = Document.objects.first()
        self.assertEqual(doc.title, "blank")
        self.assertEqual(doc.content, {"ops": [{"insert": "\n"}]})

    def test_invalid_file_extensions_rejected(self):
        for name in ("report.pdf", "notes.docx", "script.exe", "README"):
            upload = SimpleUploadedFile(name, b"hello", content_type="application/octet-stream")
            resp = self.client.post(
                self.import_url,
                {"file": upload},
                HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            )
            self.assertEqual(resp.status_code, 400, f"Expected 400 for {name}")
        self.assertEqual(Document.objects.count(), 0)

    def test_oversized_txt_file_rejected(self):
        oversized = b"a" * (1024 * 1024 + 1)
        upload = SimpleUploadedFile("huge.txt", oversized, content_type="text/plain")
        resp = self.client.post(
            self.import_url,
            {"file": upload},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_binary_and_invalid_encoding_txt_rejected(self):
        binary_upload = SimpleUploadedFile(
            "binary.txt", b"hello\x00world", content_type="text/plain"
        )
        resp_bin = self.client.post(
            self.import_url,
            {"file": binary_upload},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp_bin.status_code, 400)

        bad_utf8 = SimpleUploadedFile(
            "latin1.txt", b"\xff\xfe\xfa\xfb", content_type="text/plain"
        )
        resp_enc = self.client.post(
            self.import_url,
            {"file": bad_utf8},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp_enc.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_script_tag_text_is_safely_escaped(self):
        payload = "<script>alert('xss')</script>"
        upload = SimpleUploadedFile(
            "xss-test.txt", payload.encode("utf-8"), content_type="text/plain"
        )
        self.client.post(self.import_url, {"file": upload})
        doc = Document.objects.first()
        editor = self.client.get(
            reverse("documents:editor", kwargs={"document_id": doc.pk})
        )
        self.assertNotContains(editor, "<script>alert('xss')</script>", html=False)
