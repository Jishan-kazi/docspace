"""Idempotent management command to seed demo users and sample documents."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from documents.models import Document, DocumentShare
from documents.services import validate_delta

DEMO_PASSWORD = "DocSpaceDemo123!"

DEMO_USERS = [
    {
        "username": "alice",
        "email": "alice@example.com",
        "first_name": "Alice",
        "last_name": "Johnson",
    },
    {
        "username": "bob",
        "email": "bob@example.com",
        "first_name": "Bob",
        "last_name": "Martinez",
    },
    {
        "username": "charlie",
        "email": "charlie@example.com",
        "first_name": "Charlie",
        "last_name": "Chen",
    },
]

ALICE_PRODUCT_BRIEF_DELTA = {
    "ops": [
        {"insert": "Q1 Product Roadmap Brief"},
        {"insert": "\n", "attributes": {"header": 1}},
        {
            "insert": (
                "Welcome to DocSpace! This sample brief demonstrates persisted "
                "rich-text formatting stored as validated Quill Delta JSON."
            )
        },
        {"insert": "\n\n"},
        {"insert": "Key Objectives"},
        {"insert": "\n", "attributes": {"header": 2}},
        {"insert": "Deliver a "},
        {"insert": "fast, reliable editing experience", "attributes": {"bold": True}},
        {"insert": " with zero unnecessary complexity."},
        {"insert": "\n", "attributes": {"list": "bullet"}},
        {"insert": "Enforce strict "},
        {"insert": "server-side authorization", "attributes": {"italic": True}},
        {"insert": " on every document endpoint."},
        {"insert": "\n", "attributes": {"list": "bullet"}},
        {"insert": "Support seamless plain-text (.txt) import into editable drafts."},
        {"insert": "\n", "attributes": {"list": "bullet"}},
        {"insert": "\nNext Milestones"},
        {"insert": "\n", "attributes": {"header": 2}},
        {"insert": "Finalize core editing & autosave verification"},
        {"insert": "\n", "attributes": {"list": "ordered"}},
        {"insert": "Share draft with Bob for collaborative review"},
        {"insert": "\n", "attributes": {"list": "ordered"}},
        {"insert": "Prepare production deployment on Railway"},
        {"insert": "\n", "attributes": {"list": "ordered"}},
        {"insert": "\nNote: ", "attributes": {"bold": True}},
        {
            "insert": "Concurrent edits follow a last-write-wins strategy in this MVP.",
            "attributes": {"italic": True},
        },
        {"insert": "\n"},
    ]
}

ALICE_PRIVATE_NOTES_DELTA = {
    "ops": [
        {"insert": "Private Architecture Notes"},
        {"insert": "\n", "attributes": {"header": 1}},
        {
            "insert": (
                "This document belongs exclusively to Alice. It is not shared with "
                "Bob or Charlie and verifies strict access isolation."
            )
        },
        {"insert": "\n\n"},
        {"insert": "Checklist"},
        {"insert": "\n", "attributes": {"header": 2}},
        {"insert": "Verify IDOR protection returns 404 for unauthorized IDs"},
        {"insert": "\n", "attributes": {"list": "bullet"}},
        {"insert": "Verify rename/delete/share return 403 for shared editors"},
        {"insert": "\n", "attributes": {"list": "bullet"}},
        {"insert": "Ensure uploaded TXT files are never saved to disk permanently"},
        {"insert": "\n", "attributes": {"list": "bullet"}},
    ]
}

BOB_MEETING_NOTES_DELTA = {
    "ops": [
        {"insert": "Design Review Notes"},
        {"insert": "\n", "attributes": {"header": 1}},
        {"insert": "Status: "},
        {"insert": "Ready for review", "attributes": {"bold": True, "underline": True}},
        {"insert": "\n\n"},
        {"insert": "Feedback Summary"},
        {"insert": "\n", "attributes": {"header": 2}},
        {"insert": "Sidebar navigation is clear and responsive."},
        {"insert": "\n", "attributes": {"list": "bullet"}},
        {"insert": "Paper-sheet editor layout improves long-form readability."},
        {"insert": "\n", "attributes": {"list": "bullet"}},
    ]
}

CHARLIE_WELCOME_DELTA = {
    "ops": [
        {"insert": "Charlie's Scratchpad"},
        {"insert": "\n", "attributes": {"header": 1}},
        {
            "insert": (
                "Charlie owns this document and should NOT have access to Alice's "
                "documents unless explicitly granted."
            )
        },
        {"insert": "\n"},
    ]
}


class Command(BaseCommand):
    help = "Create idempotent demo user accounts and sample documents for DocSpace."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        users = {}

        for spec in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "first_name": spec["first_name"],
                    "last_name": spec["last_name"],
                },
            )
            # Keep demo accounts predictable and idempotent without resetting real admins.
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
                self.stdout.write(
                    self.style.SUCCESS(f"Created demo user: {user.username}")
                )
            else:
                updated_fields = []
                if user.email != spec["email"]:
                    user.email = spec["email"]
                    updated_fields.append("email")
                if user.first_name != spec["first_name"]:
                    user.first_name = spec["first_name"]
                    updated_fields.append("first_name")
                if user.last_name != spec["last_name"]:
                    user.last_name = spec["last_name"]
                    updated_fields.append("last_name")
                if updated_fields:
                    user.save(update_fields=updated_fields)
                self.stdout.write(f"Demo user already exists: {user.username}")
            users[spec["username"]] = user

        sample_docs = [
            (
                users["alice"],
                "Q1 Product Roadmap Brief",
                ALICE_PRODUCT_BRIEF_DELTA,
            ),
            (
                users["alice"],
                "Private Architecture Notes",
                ALICE_PRIVATE_NOTES_DELTA,
            ),
            (
                users["bob"],
                "Design Review Notes",
                BOB_MEETING_NOTES_DELTA,
            ),
            (
                users["charlie"],
                "Charlie's Scratchpad",
                CHARLIE_WELCOME_DELTA,
            ),
        ]

        docs_by_key = {}
        for owner, title, delta in sample_docs:
            validated_delta = validate_delta(delta)
            doc, created = Document.objects.get_or_create(
                owner=owner,
                title=title,
                defaults={"content": validated_delta},
            )
            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created sample document: '{title}' (owner: {owner.username})"
                    )
                )
            else:
                self.stdout.write(
                    f"Sample document already exists: '{title}' (owner: {owner.username})"
                )
            docs_by_key[(owner.username, title)] = doc

        # Share Alice's roadmap brief with Bob (idempotent via unique constraint).
        shared_doc = docs_by_key[("alice", "Q1 Product Roadmap Brief")]
        _, share_created = DocumentShare.objects.get_or_create(
            document=shared_doc,
            shared_with=users["bob"],
        )
        if share_created:
            self.stdout.write(
                self.style.SUCCESS(
                    "Shared 'Q1 Product Roadmap Brief' from alice with bob."
                )
            )
        else:
            self.stdout.write(
                "Share already exists: 'Q1 Product Roadmap Brief' -> bob."
            )

        self.stdout.write(self.style.SUCCESS("Demo data seeding complete."))
