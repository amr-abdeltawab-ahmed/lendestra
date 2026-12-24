from ..models import AutoInvestRule


def of_lender(user):
    return AutoInvestRule.objects.filter(lender=user).order_by("created_at", "id")


def oldest_first():
    rules = AutoInvestRule.objects.filter(active=True, lender__is_active=True)
    return list(rules.select_related("lender").order_by("created_at", "id"))


def create(lender, fields):
    return AutoInvestRule.objects.create(lender=lender, **fields)


def lock(pk):
    """Taken after the loan's lock and before any account lock."""
    return AutoInvestRule.objects.select_for_update(of=("self",)).select_related("lender").filter(pk=pk).first()


def update(rule, fields):
    for name, value in fields.items():
        setattr(rule, name, value)
    rule.save(update_fields=list(fields))


def delete(rule):
    rule.delete()
