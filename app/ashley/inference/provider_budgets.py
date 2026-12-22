"""A household's monthly budget per paid provider, in USD, as stored: the figure the Usage room shows less this month's
ledger spend, labelled an estimate. It stops and reroutes nothing. A new household has none. The write side is
`provider_budget_write.ProviderBudgetWriter`, kept apart so nothing that reads a budget can write one."""

import math
from abc import abstractmethod
from collections.abc import Mapping
from decimal import Decimal
from typing import Literal

from ..services import Service
from .spend_catalog import Catalog

MAX_MONTHLY_USD = 100_000
"""The largest budget taken; anything above is a slip of the keyboard, not a household's month."""

Refusal = Literal["not_paid", "out_of_range"]


class BudgetsUnavailable(Exception):
    """The household's budgets could not be read or written. Transient."""


class ProviderBudgets(Service):
    @classmethod
    def null(cls) -> "ProviderBudgets":
        return NullProviderBudgets()

    @abstractmethod
    async def of_household(self, household_id: int) -> Mapping[str, Decimal]:
        """`household_id`'s budgets by provider, empty when it has none. Raises BudgetsUnavailable."""


class NullProviderBudgets(ProviderBudgets):
    """What an unwired process sees: every read raises BudgetsUnavailable."""

    async def of_household(self, household_id: int) -> Mapping[str, Decimal]:
        raise BudgetsUnavailable("ProviderBudgets is not wired")


def refusal(catalog: Catalog, provider: str, monthly_usd: float | None) -> Refusal | None:
    """Why `monthly_usd` cannot be stored for `provider`, or None when it can: `not_paid` when the catalog does not name
    `provider` as paid (clearing included), `out_of_range` unless it is None or a finite number above 0 and at most
    `MAX_MONTHLY_USD`."""
    info = catalog.providers.get(provider)
    if info is None or info.kind != "paid":
        return "not_paid"
    if monthly_usd is not None and not (math.isfinite(monthly_usd) and 0 < monthly_usd <= MAX_MONTHLY_USD):
        return "out_of_range"
    return None
