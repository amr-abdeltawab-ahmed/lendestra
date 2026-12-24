from django.db.models import F, Prefetch, Sum, Window

from ..models import Account, Commitment, Entry, Posting


def cash_account(user):
    return Account.objects.get_or_create(kind=Account.Kind.USER_CASH, user=user)[0]


def system_account(kind):
    return Account.objects.get_or_create(kind=kind, user=None)[0]


def lock_accounts(ids):
    """The only account lock. Always in id order, so that two operations can never deadlock."""
    return {a.id: a for a in Account.objects.select_for_update().filter(id__in=ids).order_by("id")}


def write_entry(kind, actor, accounts, moves, loan=None):
    entry = Entry.objects.create(kind=kind, actor=actor, loan=loan)
    Posting.objects.bulk_create(Posting(entry=entry, account_id=i, amount=amount) for i, amount in moves.items())
    Account.objects.bulk_update(accounts.values(), ["balance"])
    return entry


def deposited_on(account, day):
    postings = Posting.objects.filter(account=account, entry__kind=Entry.Kind.DEPOSIT, entry__created_at__date=day)
    return postings.aggregate(total=Sum("amount"))["total"] or 0


def total_before(account, day):
    postings = Posting.objects.filter(account=account, entry__created_at__date__lt=day)
    return postings.aggregate(total=Sum("amount"))["total"] or 0


def statement(account, start, end):
    """Newest first. `running` adds up, oldest first, the rows of the chosen period."""
    postings = Posting.objects.filter(account=account)
    if start:
        postings = postings.filter(entry__created_at__date__gte=start)
    if end:
        postings = postings.filter(entry__created_at__date__lte=end)
    return (
        postings.select_related("entry").annotate(running=Window(Sum("amount"), order_by=F("id").asc())).order_by("-id")
    )


def entries(kind=None, user=None, start=None, end=None):
    """Newest first, each with its postings, their accounts and holders. `user`: entries that touch their account."""
    postings = Posting.objects.select_related("account__user").order_by("id")
    rows = Entry.objects.prefetch_related(Prefetch("postings", postings))
    if kind:
        rows = rows.filter(kind=kind)
    if user:
        rows = rows.filter(id__in=Posting.objects.filter(account__user=user).values("entry_id"))
    if start:
        rows = rows.filter(created_at__date__gte=start)
    if end:
        rows = rows.filter(created_at__date__lte=end)
    return rows.order_by("-id")


def escrow_drift():
    """Escrow holds exactly the commitments to loans that are still open."""
    held = Account.objects.filter(kind=Account.Kind.ESCROW).aggregate(total=Sum("balance", default=0))["total"]
    open_shares = Commitment.objects.filter(loan__status="open").aggregate(total=Sum("amount", default=0))["total"]
    return held - open_shares


def unbalanced_entries():
    return list(Entry.objects.annotate(total=Sum("postings__amount")).exclude(total=0).values_list("id", flat=True))


def drifted_accounts():
    """Accounts whose stored balance differs from the sum of their postings."""
    rows = Account.objects.annotate(total=Sum("postings__amount", default=0)).exclude(total=F("balance"))
    return list(rows.values_list("id", flat=True))
