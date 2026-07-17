from django.core.management.base import BaseCommand

from hello.models import AppUser


class Command(BaseCommand):
    help = "Print a greeting for each user"

    def add_arguments(self, parser):
        parser.add_argument("--active-only", action="store_true")

    def handle(self, *args, **options):
        qs = AppUser.objects.all()
        if options["active_only"]:
            qs = qs.filter(is_active=True)
        for user in qs:
            self.stdout.write(f"Hello, {user.username}!")
