from __future__ import annotations

from django.core.management.base import BaseCommand

from analyzer_app.services import purge_expired_guest_data


class Command(BaseCommand):
    help = "Delete expired guest records and associated generated files."

    def handle(self, *args, **options):
        result = purge_expired_guest_data()
        self.stdout.write(
            self.style.SUCCESS(
                "Purged guest data: "
                f"jobs={result['deleted_jobs']}, "
                f"skipped_running={result['skipped_running_jobs']}, "
                f"issue_states={result['deleted_issue_states']}, "
                f"theme_preferences={result['deleted_theme_preferences']}"
            )
        )
