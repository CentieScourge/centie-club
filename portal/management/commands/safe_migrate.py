"""
safe_migrate: run `migrate` under a PostgreSQL advisory lock.

Why: in Kubernetes several replicas of the web pod start at the same time and
each of them runs migrations in its entrypoint. Without a lock two pods can try
to create the same tables in parallel and one of them crashes. The advisory lock
makes the second pod wait until the first one has finished.
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection

LOCK_ID = 727001  # any constant number, shared by all replicas


class Command(BaseCommand):
    help = "Apply migrations under a PostgreSQL advisory lock (safe for several replicas)."

    def handle(self, *args, **options):
        verbosity = options.get('verbosity', 1)
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [LOCK_ID])
            try:
                call_command('migrate', interactive=False, verbosity=verbosity)
            finally:
                cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK_ID])
