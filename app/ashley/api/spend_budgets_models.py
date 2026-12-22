"""The wire models of the Usage room's budgets (`ashley.api.spend_budgets`, `api-contract-first`): the monthly budget the
signed-in person's household set for each paid provider."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ProviderBudget(BaseModel):
    """One provider's monthly budget, in USD. `provider` is its name as `GET /api/spend` names it."""

    provider: str
    monthly_usd: float


class SpendBudgetsResponse(BaseModel):
    """`budgets`: every budget the household set, by provider name; a paid provider not listed has none. `GET /api/spend`
    shows each beside that provider's spend as `estimate`."""

    budgets: list[ProviderBudget]


class SpendBudgetRequest(BaseModel):
    """The monthly budget in USD, above 0 and at most 100000, or null for none."""

    model_config = ConfigDict(extra="forbid")

    monthly_usd: float | None


class SpendBudgetRefused(BaseModel):
    """Why nothing was stored: `not_paid` (not a provider that costs money here), `out_of_range` (not a number above 0
    and at most 100000)."""

    reason: Literal["not_paid", "out_of_range"]
    detail: str
