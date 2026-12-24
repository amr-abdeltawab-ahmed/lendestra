import logging
import time
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from ...repositories import idempotency
from ...services import auto_invest, loans, repayment

HEARTBEAT = Path("/tmp/heartbeat")
log = logging.getLogger("lendestra.jobs")


class Command(BaseCommand):
    help = "Run the scheduled jobs, once or every minute."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true")

    def handle(self, *args, loop, **options):
        daily = None
        while True:
            try:
                if daily != (today := timezone.now().date()):
                    idempotency.purge()
                    call_command("clearsessions")
                    daily = today
                loans.expire_listings()
                repayment.run()
                auto_invest.run()  # last, so that it sees the refunds and repayments above
                HEARTBEAT.touch()
            except Exception:
                log.exception("job failed")
                if not loop:
                    raise
            if not loop:
                return
            close_old_connections()
            time.sleep(60)
