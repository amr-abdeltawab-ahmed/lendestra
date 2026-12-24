from django.urls import path
from drf_spectacular.views import SpectacularAPIView

from .views import admin, auth, invest, loans, me, wallet

urlpatterns = [
    path("auth/session", auth.Session.as_view()),
    path("auth/register", auth.Register.as_view()),
    path("auth/login", auth.Login.as_view()),
    path("auth/logout", auth.Logout.as_view()),
    path("auth/password", auth.Password.as_view()),
    path("wallet", wallet.Wallet.as_view()),
    path("wallet/deposits", wallet.Deposit.as_view()),
    path("wallet/withdrawals", wallet.Withdrawal.as_view()),
    path("wallet/statement", wallet.Statement.as_view()),
    path("me/verification", me.Verification.as_view()),
    path("me/credit", me.Credit.as_view()),
    path("me/loans", me.Loans.as_view()),
    path("loans/quote", loans.Quote.as_view()),
    path("loans", loans.Apply.as_view()),
    path("loans/<int:pk>", loans.Loan.as_view()),
    path("loans/<int:pk>/schedule", loans.Schedule.as_view()),
    path("loans/<int:pk>/cancel", loans.Cancel.as_view()),
    path("loans/<int:pk>/commitments", invest.Commitments.as_view()),
    path("loans/<int:pk>/payments", loans.Payments.as_view()),
    path("loans/<int:pk>/payoff", loans.Payoff.as_view()),
    path("marketplace", invest.Marketplace.as_view()),
    path("portfolio", invest.Portfolio.as_view()),
    path("auto-invest", invest.AutoInvestRules.as_view()),
    path("auto-invest/<int:pk>", invest.AutoInvestRule.as_view()),
    path("admin/reports", admin.Reports.as_view()),
    path("admin/loans", admin.Loans.as_view()),
    path("admin/ledger/entries", admin.Entries.as_view()),
    path("admin/verifications", admin.Verifications.as_view()),
    path("admin/verifications/<int:pk>/decision", admin.Decision.as_view()),
    path("schema", SpectacularAPIView.as_view()),
]
