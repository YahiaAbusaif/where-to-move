"""How much of every 100 USD a newcomer earns goes to income tax, sales tax and customs."""

from dataclasses import dataclass

from .constants import INCOME_LEVELS
from .data import fact, has_fact

# A yearly salary for someone who will earn it there, because their future pay is not known.
LOCAL_SALARY = 36000
# The part of spending that carries the standard sales tax. Rent, basic food and health mostly do not.
SALES_TAXED = 0.5
# The part of spending that goes to imported goods.
IMPORTED = 0.2


@dataclass
class TaxTake:
    income: float
    sales: float
    customs: float
    unclear: bool = False

    @property
    def total(self):
        return self.income + self.sales + self.customs


def works_there(answers):
    """Somebody who earns a local salary there. A student who may stay does so after the degree."""
    stays = (answers.get("study") or {}).get("after") in ("stay", "open")
    if stays and answers.get("income_source") == "student":
        return True
    return answers.get("income_source") == "job_seeker" or answers.get("need_local_job") == "yes"


def income_tax_rate(country, yearly):
    """The share of a yearly income in USD that income tax takes, between the stored levels."""
    rates = fact(country, "income_tax_pct")
    points = [(int(level), rates[level]) for level in INCOME_LEVELS]
    if yearly <= points[0][0]:
        return points[0][1]
    for (low, a), (high, b) in zip(points, points[1:]):
        if yearly <= high:
            return a + (b - a) * (yearly - low) / (high - low)
    return points[-1][1]


def _rule(country, answers):
    """yes, remitted, no or unclear for money from abroad. None when it is not known."""
    kind = "pension" if answers.get("income_source") == "retired_passive" else "work"
    return (fact(country, "foreign_income_taxed") or {}).get(kind)


def tax_take(country, answers, at_home=False):
    """None when a needed fact is missing. Customs are optional: an unknown tariff counts as nothing.
    `at_home` is for the country they live in now: their real income, taxed there as local income."""
    local_job = works_there(answers) and not at_home
    earned = LOCAL_SALARY if local_job else 12 * (answers.get("monthly_income_usd") or 0)
    budget = 12 * (answers.get("budget_usd") or 0)
    base = earned or budget or LOCAL_SALARY
    sales, tariff = fact(country, "sales_tax_pct"), fact(country, "import_tariff_pct") or 0
    if sales is None:
        return None
    tax, rule = 0, None
    if earned:
        rule = "yes" if local_job or at_home else _rule(country, answers)
        if rule is None or (rule != "no" and fact(country, "income_tax_pct") is None):
            return None
        taxed = min(budget or earned, earned) if rule == "remitted" else earned
        tax = 0 if rule == "no" else taxed * income_tax_rate(country, taxed) / 100
    left = base - tax
    spent = left if local_job or not budget else min(budget, left)
    return TaxTake(100 * tax / base,
                   100 * spent * SALES_TAXED * sales / (100 + sales) / base,
                   100 * spent * IMPORTED * tariff / (100 + tariff) / base,
                   rule == "unclear")


def tax_text(country, answers):
    take = tax_take(country, answers)
    if take is None:
        return None
    customs = f"customs {take.customs:.1f}" if has_fact(country, "import_tariff_pct") else "customs not known"
    text = (f"about {take.total:.0f} of every 100 USD: income tax {take.income:.0f}, "
            f"sales tax {take.sales:.0f}, {customs}")
    return text + (", the rule on income from abroad is not settled" if take.unclear else "")
