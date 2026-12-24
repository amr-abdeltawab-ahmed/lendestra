from decimal import Decimal

from django.db import IntegrityError, InternalError, connection, transaction
from django.test import TransactionTestCase

from lending.errors import Error
from lending.models import Account, Entry, Posting
from lending.repositories import ledger as repository
from lending.services import ledger

from .helpers import client_for, make_user, pay, together


class LedgerTests(TransactionTestCase):
    def setUp(self):
        self.user = make_user()
        self.client = client_for(self.user)

    def balance(self, user=None):
        return repository.cash_account(user or self.user).balance

    def test_balances_and_never_goes_negative(self):
        self.assertEqual(pay(self.client, "deposits", "100.00").status_code, 201)
        self.assertEqual(pay(self.client, "withdrawals", "40.50").json()["balance"], "59.50")
        refused = pay(self.client, "withdrawals", "59.51")
        self.assertEqual((refused.status_code, refused.json()["code"]), (409, "insufficient_funds"))
        for amount in ["0", "-5", "1.005", "1e20", "NaN", "10000.01"]:
            self.assertEqual(pay(self.client, "deposits", amount).status_code, 400, amount)
        self.assertEqual(ledger.problems(), [])
        self.assertEqual(self.client.get("/api/v1/wallet/statement?page=99999999999999999999").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/wallet/statement?from=nonsense").status_code, 400)
        rows = self.client.get("/api/v1/wallet/statement").json()["results"]
        self.assertEqual([(r["amount"], r["balance"]) for r in rows], [("-40.50", "59.50"), ("100.00", "100.00")])
        csv = self.client.get("/api/v1/wallet/statement?download=csv").content.decode().splitlines()
        self.assertEqual(len(csv), 3)

    def test_daily_deposit_limit(self):
        for amount, status in [("10000", 201), ("10000", 201), ("5000", 201), ("1", 409)]:
            self.assertEqual(pay(self.client, "deposits", amount).status_code, status)

    def test_the_database_refuses_bad_writes(self):
        ledger.deposit(self.user, Decimal("50"))
        posting = Posting.objects.first()
        account = repository.cash_account(self.user)

        def unbalanced():
            entry = Entry.objects.create(kind="deposit")
            Posting.objects.create(entry=entry, account=account, amount=1)

        def sql(statement):
            with connection.cursor() as cursor:
                cursor.execute(statement)

        for bad in (
            lambda: Account.objects.filter(id=account.id).update(balance=-1),
            unbalanced,
            lambda: Posting.objects.filter(id=posting.id).update(amount=1),
            lambda: posting.delete(),
            lambda: sql("UPDATE lending_entry SET kind = 'withdrawal'"),
        ):
            with self.assertRaises((IntegrityError, InternalError)), transaction.atomic():
                bad()
        self.assertEqual(ledger.problems(), [])


class ParallelTests(TransactionTestCase):
    """Real connections against PostgreSQL."""

    def setUp(self):
        self.user = make_user()

    def test_parallel_withdrawals_cannot_overdraw(self):
        ledger.deposit(self.user, Decimal("100"))
        responses = together(*[lambda: pay(client_for(self.user), "withdrawals", "100") for _ in range(8)])
        self.assertEqual(sorted(r.status_code for r in responses), [201] + [409] * 7)
        self.assertEqual(repository.cash_account(self.user).balance, 0)
        self.assertEqual(ledger.problems(), [])

    def test_parallel_deposits_are_not_lost(self):
        responses = together(*[lambda: pay(client_for(self.user), "deposits", "10") for _ in range(20)])
        self.assertEqual([r.status_code for r in responses], [201] * 20)
        self.assertEqual(repository.cash_account(self.user).balance, 200)
        self.assertEqual(ledger.problems(), [])

    def test_crossing_transfers_do_not_deadlock(self):
        other = make_user()
        a, b = repository.cash_account(self.user).id, repository.cash_account(other).id
        ledger.deposit(self.user, Decimal("100"))
        ledger.deposit(other, Decimal("100"))

        def transfers(source, target):
            for _ in range(10):
                ledger.post("deposit", None, {source: Decimal(-1), target: Decimal(1)})

        results = together(*[lambda s=s, t=t: transfers(s, t) for s, t in [(a, b), (b, a)] * 4])
        self.assertEqual(results, [None] * 8)
        self.assertEqual(ledger.problems(), [])

    def test_parallel_requests_with_one_key_take_effect_once(self):
        responses = together(*[lambda: pay(client_for(self.user), "deposits", "10", "k" * 32) for _ in range(8)])
        self.assertEqual([r.status_code for r in responses], [201] * 8)
        self.assertEqual({r.json()["entry"] for r in responses}, {Entry.objects.get().id})
        self.assertEqual(repository.cash_account(self.user).balance, 10)


class IdempotencyTests(TransactionTestCase):
    def setUp(self):
        self.client = client_for(make_user())

    def test_replay_reuse_and_refusal(self):
        key = "a" * 32
        first = pay(self.client, "withdrawals", "5", key)
        self.assertEqual(first.status_code, 409)  # refused: the key is not kept
        pay(self.client, "deposits", "20")
        second = pay(self.client, "withdrawals", "5", key)
        replay = pay(self.client, "withdrawals", "5", key)
        self.assertEqual((second.status_code, second.json()), (replay.status_code, replay.json()))
        self.assertEqual(self.client.get("/api/v1/wallet").json()["balance"], "15.00")
        self.assertEqual(pay(self.client, "withdrawals", "6", key).json()["code"], "idempotency_key_reused")
        self.assertEqual(pay(self.client, "deposits", "5", key).status_code, 422)
        missing = self.client.post("/api/v1/wallet/deposits", {"amount": "5"}, format="json")
        self.assertEqual((missing.status_code, missing.json()["code"]), (400, "idempotency_key_required"))
        with self.assertRaises(Error):
            ledger.withdraw(make_user(), Decimal("1"))
