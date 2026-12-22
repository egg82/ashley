"""`PUT /api/spend/budgets/{provider}`: a budget stored for the session's own household, read back on `GET /api/spend`
and cleared; a provider that costs nothing or a figure out of range refused with nothing stored; and the log never
carries the amount."""

import logging
from collections.abc import Generator

import psycopg
import pytest
from ashley import services
from ashley.api.models import ErrorResponse
from ashley.api.person import SESSION_COOKIE
from ashley.api.spend_budgets_models import SpendBudgetRefused, SpendBudgetsResponse
from ashley.api.spend_models import SpendResponse
from ashley.inference.provider_budget_write import NullProviderBudgetWriter, ProviderBudgetWriter
from ashley.inference.provider_budgets import MAX_MONTHLY_USD, refusal
from ashley.inference import spend_catalog
from ashley.main import create_app
from ashley.people import admin
from ashley.settings import Settings
from contract.conversations_support import db_url as db_url, migrated_template as migrated_template
from fastapi.testclient import TestClient
from spend_support import signed_in

PUBLIC = "https://ashley.test"
WRITE = {"Origin": PUBLIC}


@pytest.fixture
def client(db_url: str) -> Generator[tuple[TestClient, str, int]]:
    token, household = signed_in(db_url)
    app = create_app(Settings(database_url=db_url, build_version="t", public_url=PUBLIC))
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as c:
        c.cookies.set(SESSION_COOKIE, token, domain="ashley.test")
        yield c, db_url, household


def stored(url: str) -> list[tuple[int, str, float]]:
    with psycopg.connect(url) as conn:
        return [(int(h), str(p), float(u)) for h, p, u in conn.execute(
            "SELECT household_id, provider, monthly_usd FROM provider_budgets ORDER BY household_id, provider").fetchall()]


def put(c: TestClient, provider: str, usd: object) -> SpendBudgetsResponse:
    got = c.put(f"/api/spend/budgets/{provider}", json={"monthly_usd": usd}, headers=WRITE)
    assert got.status_code == 200, got.text
    return SpendBudgetsResponse.model_validate(got.json())


def estimate_of(c: TestClient, provider: str) -> float | None:
    body = SpendResponse.model_validate(c.get("/api/spend").json())
    e = next(p for p in body.providers if p.provider == provider).estimate
    return None if e is None else e.budget_usd


def test_a_budget_is_stored_for_the_sessions_household_read_back_and_cleared(client: tuple[TestClient, str, int]) -> None:
    c, url, household = client
    assert stored(url) == [] and estimate_of(c, "anthropic") is None
    body = put(c, "anthropic", 25.5)
    assert [(b.provider, b.monthly_usd) for b in body.budgets] == [("anthropic", 25.5)]
    assert stored(url) == [(household, "anthropic", 25.5)]
    assert estimate_of(c, "anthropic") == 25.5 and estimate_of(c, "openai") is None
    assert [(b.provider, b.monthly_usd) for b in put(c, "anthropic", 30).budgets] == [("anthropic", 30)]
    assert put(c, "anthropic", None).budgets == []
    assert stored(url) == [] and estimate_of(c, "anthropic") is None


def test_another_households_budget_is_neither_answered_nor_touched(client: tuple[TestClient, str, int]) -> None:
    c, url, household = client
    with psycopg.connect(url, autocommit=True) as conn:
        other = admin.add_household(conn, "next door", "UTC")
        conn.execute("INSERT INTO provider_budgets (household_id, provider, monthly_usd) VALUES (%s, 'openai', 40)",
                     (other,))
    assert put(c, "openai", None).budgets == []
    assert [(b.provider, b.monthly_usd) for b in put(c, "anthropic", 5).budgets] == [("anthropic", 5)]
    assert stored(url) == sorted([(other, "openai", 40.0), (household, "anthropic", 5.0)])


@pytest.mark.parametrize(("provider", "usd", "reason"), [
    ("anthropic", -1, "out_of_range"), ("anthropic", 0, "out_of_range"), ("anthropic", MAX_MONTHLY_USD + 1, "out_of_range"),
    ("fastembed", 5, "not_paid"), ("antropic", 5, "not_paid"), ("fastembed", None, "not_paid")])
def test_a_figure_or_provider_that_cannot_work_is_refused_and_nothing_is_stored(
        client: tuple[TestClient, str, int], provider: str, usd: float | None, reason: str) -> None:
    c, url, _ = client
    got = c.put(f"/api/spend/budgets/{provider}", json={"monthly_usd": usd}, headers=WRITE)
    assert got.status_code == 422
    assert SpendBudgetRefused.model_validate(got.json()).reason == reason
    assert stored(url) == []


def test_the_ceiling_itself_is_taken(client: tuple[TestClient, str, int]) -> None:
    c, _, _ = client
    assert [b.monthly_usd for b in put(c, "openai", MAX_MONTHLY_USD).budgets] == [MAX_MONTHLY_USD]


def test_a_figure_that_is_not_a_finite_number_is_out_of_range() -> None:
    catalog = spend_catalog.load()
    assert refusal(catalog, "anthropic", float("inf")) == "out_of_range"
    assert refusal(catalog, "anthropic", float("nan")) == "out_of_range"
    assert refusal(catalog, "anthropic", 0.01) is None


def test_a_body_outside_the_schema_is_fastapis_own_422(client: tuple[TestClient, str, int]) -> None:
    c, url, _ = client
    got = c.put("/api/spend/budgets/anthropic", json={"monthly_usd": "lots"}, headers=WRITE)
    assert got.status_code == 422 and "reason" not in got.json()
    got = c.put("/api/spend/budgets/anthropic", json={"monthly_usd": 5, "extra": 1}, headers=WRITE)
    assert got.status_code == 422 and stored(url) == []


def test_from_another_site_it_is_403(client: tuple[TestClient, str, int]) -> None:
    c, url, _ = client
    got = c.put("/api/spend/budgets/anthropic", json={"monthly_usd": 5}, headers={"Origin": "https://evil.test"})
    assert got.status_code == 403 and stored(url) == []


def test_without_a_session_it_is_401(client: tuple[TestClient, str, int]) -> None:
    c, url, _ = client
    c.cookies.clear()
    got = c.put("/api/spend/budgets/anthropic", json={"monthly_usd": 5}, headers=WRITE)
    assert got.status_code == 401 and ErrorResponse.model_validate(got.json()).code == "unauthorized"
    assert stored(url) == []


def test_when_the_writer_is_not_wired_it_is_503(client: tuple[TestClient, str, int]) -> None:
    c, _, _ = client
    services.register(ProviderBudgetWriter, NullProviderBudgetWriter())
    got = c.put("/api/spend/budgets/anthropic", json={"monthly_usd": 5}, headers=WRITE)
    assert got.status_code == 503 and ErrorResponse.model_validate(got.json()).code == "unavailable"


def test_the_log_names_the_provider_and_outcome_never_the_amount(client: tuple[TestClient, str, int],
                                                                 caplog: pytest.LogCaptureFixture) -> None:
    c, _, household = client
    with caplog.at_level(logging.INFO):
        put(c, "anthropic", 123.45)
        c.put("/api/spend/budgets/anthropic", json={"monthly_usd": -987.6}, headers=WRITE)
    fields = {r.getMessage(): getattr(r, "fields") for r in caplog.records
              if r.getMessage() in ("spend.budget_set", "spend.budget_refused")}
    assert fields["spend.budget_set"]["outcome"] == "set" and fields["spend.budget_set"]["household"] == household
    assert fields["spend.budget_refused"]["reason"] == "out_of_range"
    assert "123.45" not in caplog.text and "987.6" not in caplog.text
