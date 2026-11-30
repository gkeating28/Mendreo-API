from django.core.management.base import BaseCommand


def _pending():
    """Completed runs with reflection evidence whose reflected_at is still null."""
    from api.message.models import Message
    from api.run.models import ExerciseReflection
    from api.run.services import reflection_evidence_at
    from api.session.models import Session

    note_ids = ExerciseReflection.objects.exclude(text="").values_list("session_id", flat=True)
    talk_ids = Message.objects.filter(
        sender__consumer_id__isnull=False,
        session__exercise__isnull=True,
        session__source_run_id__isnull=False,
    ).values_list("session__source_run_id", flat=True)
    runs = Session.objects.filter(
        id__in=set(note_ids) | set(talk_ids),
        completed=True,
        abandoned=False,
        exercise__isnull=False,
        authoring_test=False,
        reflected_at__isnull=True,
    )
    pending = []
    for run in runs:
        when = reflection_evidence_at(run)
        if when is not None:
            pending.append((run, when))
    return pending


class Command(BaseCommand):
    help = (
        "Stamp reflected_at for completed runs that already have a reflection "
        "note or a talk-through chat. Prints counts only."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count matching runs and write nothing. This is the default.",
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Write the stamps. A second run changes nothing.",
        )

    def handle(self, *args, **options):
        from api.run.services import mark_reflected

        apply = bool(options["apply"]) and not bool(options["dry_run"])
        pending = _pending()
        updated = 0
        if apply:
            for run, when in pending:
                if mark_reflected(run, when=when):
                    updated += 1
        self.stdout.write(f"candidates {len(pending)}")
        self.stdout.write(f"updated {updated}")
