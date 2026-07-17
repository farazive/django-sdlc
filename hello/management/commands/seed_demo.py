from django.core.management.base import BaseCommand
from django.db import transaction

from hello.models import AppUser

DEMO_USERS = [
    {
        "id": 1,
        "username": "alice",
        "email": "alice@example.com",
        "phone_number": "+14155550101",
        "first_name": "Alice",
        "last_name": "Anderson",
        "is_active": True,
    },
    {
        "id": 2,
        "username": "bob",
        "email": "bob@example.com",
        "phone_number": "+14155550102",
        "first_name": "Bob",
        "last_name": "Brown",
        "is_active": True,
    },
    {
        "id": 3,
        "username": "carol",
        "email": "carol@example.com",
        "phone_number": "+14155550103",
        "first_name": "Carol",
        "last_name": "Clarke",
        "is_active": True,
    },
    {
        "id": 4,
        "username": "dave",
        "email": "dave@example.com",
        "phone_number": "",
        "first_name": "Dave",
        "last_name": "Davis",
        "is_active": False,
    },
    {
        "id": 5,
        "username": "erin",
        "email": "erin@example.com",
        "phone_number": "+14155550105",
        "first_name": "Erin",
        "last_name": "Evans",
        "is_active": True,
    },
]


class Command(BaseCommand):
    help = "Wipe AppUser and insert a fixed, deterministic set of demo users."

    @transaction.atomic
    def handle(self, *args, **options):
        AppUser.objects.all().delete()
        for row in DEMO_USERS:
            AppUser.objects.create(**row)
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(DEMO_USERS)} users."))
