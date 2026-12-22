"""The ProviderBudgetWriter service (`ashley.services`): a person sets or clears their household's monthly budget for a
provider. Kept apart from `provider_budgets.ProviderBudgets`, which the Usage room reads, so nothing she does on her
own can set one: only the spend room's budget route and the wiring import this module
(`tests/test_settings_boundary.py`). The Postgres implementation lives beside it.

The figure is checked by `provider_budgets.refusal` before it is written, not here."""

from abc import abstractmethod
from decimal import Decimal

from ..services import Service
from .provider_budgets import BudgetsUnavailable


class ProviderBudgetWriter(Service):
    @classmethod
    def null(cls) -> "ProviderBudgetWriter":
        return NullProviderBudgetWriter()

    @abstractmethod
    async def put(self, household_id: int, person_id: int, provider: str, monthly_usd: Decimal | None) -> None:
        """Store `monthly_usd` as `household_id`'s budget for `provider`, replacing any; None clears it. `person_id` is
        who set it, recorded with it. Logs `spend.budget_set` (household, person, provider, `set` or `cleared`; never
        the amount). Raises BudgetsUnavailable."""


class NullProviderBudgetWriter(ProviderBudgetWriter):
    """What an unwired process sees: every write raises BudgetsUnavailable."""

    async def put(self, household_id: int, person_id: int, provider: str, monthly_usd: Decimal | None) -> None:
        raise BudgetsUnavailable("ProviderBudgetWriter is not wired")
