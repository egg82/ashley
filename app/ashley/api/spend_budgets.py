"""The Usage room's budgets: a signed-in person sets or clears their household's monthly budget for one paid provider
(`ashley.inference.provider_budgets`). The household is always the session's, so no route names or reaches another's.
Only this route and the wiring reach `ProviderBudgetWriter`, so nothing she does on her own sets a budget
(`tests/test_settings_boundary.py`). A budget is shown, never enforced: `GET /api/spend` gives each paid provider's as
`estimate`, less this month's spend.

`PUT /api/spend/budgets/{provider}` stores or clears it and answers every budget the household set. A provider that is
not paid, or a figure that is not above 0 and at most `MAX_MONTHLY_USD`, is 422 `SpendBudgetRefused` and nothing is
stored.

One log line per write (the writer's `spend.budget_set`) and one per refusal (`spend.budget_refused`: household, person,
provider, reason); never an amount."""

import logging
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Path
from fastapi.responses import JSONResponse

from .. import logs, services
from ..inference import spend_catalog
from ..inference.provider_budget_write import ProviderBudgetWriter
from ..inference.provider_budgets import MAX_MONTHLY_USD, BudgetsUnavailable, ProviderBudgets, Refusal, refusal
from .models import ErrorResponse
from .person import Person
from .spend_budgets_models import ProviderBudget, SpendBudgetRefused, SpendBudgetRequest, SpendBudgetsResponse

router = APIRouter()
log = logging.getLogger("ashley.api")
_CATALOG = spend_catalog.load()
_WRITE: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "`unauthorized`: no live session"},
    403: {"model": ErrorResponse, "description": "`forbidden`: the request came from another site"},
    422: {"model": SpendBudgetRefused, "description": "a provider that is not paid or a figure out of range; nothing was "
          "stored. A body outside the request's schema gets FastAPI's own validation error, which is not this schema"},
    503: {"model": ErrorResponse, "description": "`unavailable`: the budgets could not be read or written"}}
_DETAIL: dict[Refusal, str] = {
    "not_paid": "that provider does not cost money here, so it takes no budget",
    "out_of_range": f"a monthly budget is above 0 and at most {MAX_MONTHLY_USD}"}


@router.put("/api/spend/budgets/{provider}", response_model=SpendBudgetsResponse, responses=_WRITE)
async def write_budget(signed_in: Person, provider: Annotated[str, Path(min_length=1, max_length=64)],
                       body: SpendBudgetRequest) -> SpendBudgetsResponse | JSONResponse:
    """200 `SpendBudgetsResponse` as stored; 401 `unauthorized`; 403 `forbidden`; 422 `SpendBudgetRefused`; 503
    `unavailable`."""
    person = signed_in.person
    why = refusal(_CATALOG, provider, body.monthly_usd)
    if why is not None:
        logs.info(log, "spend.budget_refused", household=person.household_id, person=person.id,
                  provider=provider if provider in _CATALOG.providers else "unlisted", reason=why)
        return JSONResponse(status_code=422, content=SpendBudgetRefused(reason=why, detail=_DETAIL[why]).model_dump())
    usd = None if body.monthly_usd is None else Decimal(repr(body.monthly_usd))
    try:
        await services.get(ProviderBudgetWriter).put(person.household_id, person.id, provider, usd)
        stored = await services.get(ProviderBudgets).of_household(person.household_id)
    except BudgetsUnavailable:
        return JSONResponse(status_code=503, content=ErrorResponse(
            code="unavailable", detail="budgets are unavailable right now; try again shortly").model_dump())
    return SpendBudgetsResponse(budgets=[ProviderBudget(provider=name, monthly_usd=float(stored[name]))
                                         for name in sorted(stored)])
