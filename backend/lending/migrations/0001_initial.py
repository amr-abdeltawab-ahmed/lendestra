import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

ID = ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"))


def amount(**kwargs):
    return models.DecimalField(decimal_places=2, max_digits=14, **kwargs)


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name="User",
            fields=[
                ID,
                ("password", models.CharField(max_length=128, verbose_name="password")),
                ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="last login")),
                ("email", models.EmailField(max_length=254, unique=True)),
                ("name", models.CharField(max_length=100)),
                (
                    "role",
                    models.CharField(
                        choices=[("borrower", "Borrower"), ("lender", "Lender"), ("staff", "Staff")], max_length=10
                    ),
                ),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(condition=Q(role__in=["borrower", "lender", "staff"]), name="user_role")
                ]
            },
        ),
        migrations.CreateModel(
            name="Account",
            fields=[
                ID,
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("user_cash", "User Cash"),
                            ("escrow", "Escrow"),
                            ("fees", "Fees"),
                            ("external", "External"),
                        ],
                        max_length=10,
                    ),
                ),
                ("balance", amount(default=0)),
                (
                    "user",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(kind__in=["user_cash", "escrow", "fees", "external"]), name="account_kind"
                    ),
                    models.CheckConstraint(
                        condition=Q(kind="external") | Q(balance__gte=0), name="account_not_negative"
                    ),
                    models.CheckConstraint(
                        condition=Q(kind="user_cash", user__isnull=False)
                        | (~Q(kind="user_cash") & Q(user__isnull=True)),
                        name="account_owner",
                    ),
                    models.UniqueConstraint(
                        condition=Q(kind="user_cash"), fields=("user",), name="one_cash_account_per_user"
                    ),
                    models.UniqueConstraint(
                        condition=Q(user__isnull=True), fields=("kind",), name="one_system_account"
                    ),
                ]
            },
        ),
        migrations.CreateModel(
            name="Entry",
            fields=[
                ID,
                (
                    "kind",
                    models.CharField(choices=[("deposit", "Deposit"), ("withdrawal", "Withdrawal")], max_length=20),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "actor",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(condition=Q(kind__in=["deposit", "withdrawal"]), name="entry_kind")
                ]
            },
        ),
        migrations.CreateModel(
            name="Posting",
            fields=[
                ID,
                ("amount", amount()),
                (
                    "account",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="postings",
                        to="lending.account",
                    ),
                ),
                (
                    "entry",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name="postings", to="lending.entry"
                    ),
                ),
            ],
            options={
                "indexes": [models.Index(fields=["account", "id"], name="lending_pos_account_idx")],
                "constraints": [models.CheckConstraint(condition=~Q(amount=0), name="posting_not_zero")],
            },
        ),
        migrations.CreateModel(
            name="IdempotencyKey",
            fields=[
                ID,
                ("key", models.CharField(max_length=64)),
                ("request_hash", models.CharField(max_length=64)),
                ("status", models.PositiveSmallIntegerField(null=True)),
                ("response", models.JSONField(null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "user",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("user", "key"), name="one_key_per_user")]},
        ),
    ]
