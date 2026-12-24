from django.core.management.base import BaseCommand, CommandError

from ...services import ledger


class Command(BaseCommand):
    help = "Check that every entry balances and every account equals the sum of its postings."

    def handle(self, *args, **options):
        if found := ledger.problems():
            raise CommandError("\n".join(found))
        self.stdout.write("Ledger OK")
