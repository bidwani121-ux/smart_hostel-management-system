import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the temporary production administrator if the username is unused."

    environment_variables = (
        "DJANGO_SUPERUSER_USERNAME",
        "DJANGO_SUPERUSER_EMAIL",
        "DJANGO_SUPERUSER_PASSWORD",
    )

    def handle(self, *args, **options):
        values = {name: os.environ.get(name) for name in self.environment_variables}
        missing = [
            name
            for name, value in values.items()
            if value is None or (name != "DJANGO_SUPERUSER_PASSWORD" and not value.strip())
            or (name == "DJANGO_SUPERUSER_PASSWORD" and not value)
        ]
        if missing:
            raise CommandError(
                "Set the required environment variable(s): " + ", ".join(missing)
            )

        username = values["DJANGO_SUPERUSER_USERNAME"]
        email = values["DJANGO_SUPERUSER_EMAIL"]
        password = values["DJANGO_SUPERUSER_PASSWORD"]

        try:
            existing_user = User.objects.get(username=username)
        except User.DoesNotExist:
            existing_user = None

        if existing_user is not None:
            if not existing_user.is_superuser:
                raise CommandError(
                    f"User '{username}' already exists and is not a superuser; "
                    "no account changes were made."
                )
            self.stdout.write(
                self.style.WARNING(
                    f"User '{username}' is already a superuser; no changes were made."
                )
            )
            return

        User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        self.stdout.write(self.style.SUCCESS(f"Superuser '{username}' created."))
