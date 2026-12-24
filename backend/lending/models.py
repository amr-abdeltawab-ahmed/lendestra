from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import F, Q


class UserManager(BaseUserManager):
    def create_user(self, email, password, name, role):
        user = self.model(email=email.lower(), name=name, role=role)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, password, name):
        return self.create_user(email, password, name, User.Role.STAFF)


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        BORROWER = "borrower"
        LENDER = "lender"
        STAFF = "staff"

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=10, choices=Role)
    is_active = models.BooleanField(default=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]
    objects = UserManager()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(role__in=["borrower", "lender", "staff"]), name="user_role")]

    def __str__(self):
        return self.email


def money(**kwargs):
    return models.DecimalField(max_digits=14, decimal_places=2, **kwargs)


class KycProfile(models.Model):
    """The simulated identity check, and the figures a borrower declares for scoring."""

    class Status(models.TextChoices):
        NONE = "none"
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"

    user = models.OneToOneField(User, models.CASCADE, related_name="profile")
    status = models.CharField(max_length=10, choices=Status, default=Status.NONE)
    legal_name = models.CharField(max_length=100, blank=True)
    date_of_birth = models.DateField(null=True)
    country = models.CharField(max_length=60, blank=True)
    reason = models.CharField(max_length=200, blank=True)
    decided_by = models.ForeignKey(User, models.PROTECT, null=True, related_name="+")
    decided_at = models.DateTimeField(null=True)
    monthly_income = money(null=True)
    monthly_debt = money(null=True)
    employment_months = models.PositiveSmallIntegerField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["none", "pending", "approved", "rejected"]), name="kyc_status"
            ),
            # Nobody decides on their own identity.
            models.CheckConstraint(
                condition=Q(decided_by__isnull=True) | ~Q(decided_by=F("user")), name="kyc_not_self_decided"
            ),
        ]

    def __str__(self):
        return f"{self.user_id} {self.status}"


class Loan(models.Model):
    class Status(models.TextChoices):
        OPEN = "open"
        ACTIVE = "active"
        CANCELLED = "cancelled"
        EXPIRED = "expired"
        REPAID = "repaid"
        DEFAULTED = "defaulted"

    # A borrower may have one of these at a time.
    UNSETTLED = ["open", "active", "defaulted"]

    borrower = models.ForeignKey(User, models.PROTECT, related_name="+")
    amount = money()
    term_months = models.PositiveSmallIntegerField()
    apr = models.DecimalField(max_digits=5, decimal_places=2)
    grade = models.CharField(max_length=1)
    score = models.PositiveSmallIntegerField()
    reasons = models.JSONField()  # [[code, points], ...] as scored when listed
    purpose = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=Status, default=Status.OPEN)
    origination_rate = models.DecimalField(max_digits=5, decimal_places=4)
    servicing_rate = models.DecimalField(max_digits=5, decimal_places=4)
    listed_at = models.DateTimeField(auto_now_add=True)
    funding_deadline = models.DateTimeField()
    defaulted_at = models.DateTimeField(null=True)  # stays when the debt is later repaid

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=100, amount__lte=50000), name="loan_amount"),
            models.CheckConstraint(condition=Q(term_months__gte=3, term_months__lte=60), name="loan_term"),
            models.CheckConstraint(condition=Q(apr__gte=0, apr__lte=36), name="loan_apr"),
            models.CheckConstraint(
                condition=Q(status__in=["open", "active", "cancelled", "expired", "repaid", "defaulted"]),
                name="loan_status",
            ),
            models.UniqueConstraint(
                fields=["borrower"],
                condition=Q(status__in=["open", "active", "defaulted"]),
                name="one_unsettled_loan_per_borrower",
            ),
        ]

    def __str__(self):
        return f"loan {self.pk} {self.status}"


class Commitment(models.Model):
    """One lender's share of a loan. A second commitment by the same lender adds to it."""

    loan = models.ForeignKey(Loan, models.PROTECT, related_name="commitments", db_index=False)
    lender = models.ForeignKey(User, models.PROTECT, related_name="+")
    amount = money()
    principal_repaid = money(default=0)
    automatic = models.BooleanField(default=False)  # first made by an auto-invest rule

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["loan", "lender"], name="one_commitment_per_lender"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="commitment_positive"),
            models.CheckConstraint(
                condition=Q(principal_repaid__gte=0, principal_repaid__lte=F("amount")), name="commitment_repaid"
            ),
        ]

    def __str__(self):
        return f"{self.loan_id} {self.lender_id} {self.amount}"


class AutoInvestRule(models.Model):
    """What a lender lets the scheduler commit for them."""

    lender = models.ForeignKey(User, models.CASCADE, related_name="+")
    grades = models.CharField(max_length=5)  # in order, such as "ABD"
    max_term = models.PositiveSmallIntegerField()
    amount_per_loan = money()
    max_exposure = money()  # principal still owed to the lender, open commitments included
    cash_reserve = money()  # stays in the wallet
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(grades__regex="^A?B?C?D?E?$") & ~Q(grades=""), name="rule_grades"),
            models.CheckConstraint(condition=Q(max_term__gte=3, max_term__lte=60), name="rule_term"),
            models.CheckConstraint(condition=Q(amount_per_loan__gte=25), name="rule_amount"),
            models.CheckConstraint(condition=Q(max_exposure__gte=F("amount_per_loan")), name="rule_exposure"),
            models.CheckConstraint(condition=Q(cash_reserve__gte=0), name="rule_reserve"),
        ]

    def __str__(self):
        return f"rule {self.pk} of {self.lender_id}"


class Instalment(models.Model):
    loan = models.ForeignKey(Loan, models.PROTECT, related_name="instalments", db_index=False)
    number = models.PositiveSmallIntegerField()
    due_date = models.DateField()
    principal = money()
    interest = money()
    late_fee = money(default=0)
    fee_paid = money(default=0)
    interest_paid = money(default=0)
    principal_paid = money(default=0)
    paid_at = models.DateTimeField(null=True)  # set when nothing of it is left to pay

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["loan", "number"], name="one_instalment_per_number"),
            models.CheckConstraint(condition=Q(principal__gt=0, interest__gte=0), name="instalment_amounts"),
            models.CheckConstraint(
                condition=Q(
                    fee_paid__gte=0,
                    fee_paid__lte=F("late_fee"),
                    interest_paid__gte=0,
                    interest_paid__lte=F("interest"),
                    principal_paid__gte=0,
                    principal_paid__lte=F("principal"),
                ),
                name="instalment_paid",
            ),
        ]

    def __str__(self):
        return f"{self.loan_id} #{self.number}"


class Account(models.Model):
    class Kind(models.TextChoices):
        USER_CASH = "user_cash"
        ESCROW = "escrow"
        FEES = "fees"
        EXTERNAL = "external"  # the simulated bank, the only account that may go below zero

    kind = models.CharField(max_length=10, choices=Kind)
    user = models.ForeignKey(User, models.PROTECT, null=True, related_name="+")
    balance = money(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=["user_cash", "escrow", "fees", "external"]), name="account_kind"
            ),
            models.CheckConstraint(condition=Q(kind="external") | Q(balance__gte=0), name="account_not_negative"),
            models.CheckConstraint(
                condition=Q(kind="user_cash", user__isnull=False) | (~Q(kind="user_cash") & Q(user__isnull=True)),
                name="account_owner",
            ),
            models.UniqueConstraint(fields=["user"], condition=Q(kind="user_cash"), name="one_cash_account_per_user"),
            models.UniqueConstraint(fields=["kind"], condition=Q(user__isnull=True), name="one_system_account"),
        ]

    def __str__(self):
        return f"{self.kind} {self.user_id or ''}"


class Entry(models.Model):
    class Kind(models.TextChoices):
        DEPOSIT = "deposit"
        WITHDRAWAL = "withdrawal"
        COMMITMENT = "commitment"  # lender to escrow
        REFUND = "refund"  # escrow back to the lenders
        DISBURSEMENT = "disbursement"  # escrow to the borrower
        ORIGINATION_FEE = "origination_fee"  # borrower to the platform
        REPAYMENT = "repayment"  # borrower to the lenders
        SERVICING_FEE = "servicing_fee"  # lenders to the platform

    kind = models.CharField(max_length=20, choices=Kind)
    loan = models.ForeignKey(Loan, models.PROTECT, null=True, related_name="+")
    actor = models.ForeignKey(User, models.PROTECT, null=True, related_name="+")  # null: the system
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    kind__in=[
                        "deposit",
                        "withdrawal",
                        "commitment",
                        "refund",
                        "disbursement",
                        "origination_fee",
                        "repayment",
                        "servicing_fee",
                    ]
                ),
                name="entry_kind",
            )
        ]

    def __str__(self):
        return f"{self.kind} {self.pk}"


class Posting(models.Model):
    """One side of an entry. The database keeps the sides of an entry at zero and never changes them."""

    entry = models.ForeignKey(Entry, models.PROTECT, related_name="postings")
    account = models.ForeignKey(Account, models.PROTECT, related_name="postings", db_index=False)
    amount = money()

    class Meta:
        constraints = [models.CheckConstraint(condition=~Q(amount=0), name="posting_not_zero")]
        indexes = [models.Index(fields=["account", "id"], name="lending_pos_account_idx")]

    def __str__(self):
        return f"{self.account_id} {self.amount}"


class IdempotencyKey(models.Model):
    user = models.ForeignKey(User, models.CASCADE, related_name="+", db_index=False)
    key = models.CharField(max_length=64)
    request_hash = models.CharField(max_length=64)
    status = models.PositiveSmallIntegerField(null=True)
    response = models.JSONField(null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="one_key_per_user")]

    def __str__(self):
        return self.key
