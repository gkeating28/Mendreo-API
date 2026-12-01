from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Award published earnable badges a consumer has already earned. "
        "Badges that are not earnable, or have no rule, are skipped. "
        "Prints counts only. Dry-run unless --apply is set."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count matching awards and write nothing. This is the default.",
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Write awards with seen_at equal to awarded_at. A second run changes nothing.",
        )

    def handle(self, *args, **options):
        from api.badge.services import backfill_badges

        apply = bool(options["apply"]) and not bool(options["dry_run"])
        candidates, awarded = backfill_badges(apply=apply)
        self.stdout.write(f"candidates {candidates}")
        self.stdout.write(f"awarded {awarded}")
