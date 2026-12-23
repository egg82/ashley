"""The chart kind through `decide`: a chart of the shape `workshop.chart` states is stored as written, anything else is
refused `bad_chart`, and the hint she is given names the limits."""

import json
from typing import Any

import pytest

from ashley.tools import bench_results
from ashley.workshop import chart, rules
from ashley.workshop.commands import Add
from ashley.workshop.decide import Accepted, Refused, replay
from ashley.workshop.model import By, Text

ALANA = By(7)
RULES = rules.load()


def body(**changes: Any) -> dict[str, Any]:
    made: dict[str, Any] = {
        "type": "line", "x": {"type": "time", "label": "Day", "unit": ""}, "y": {"label": "Weight", "unit": "kg"},
        "series": [{"name": "Willow", "points": [["2030-03-01", 4.2], ["2030-03-02", None], ["2030-03-03T09:30", 4.4]]}],
        "note": "Kitchen scale", "source": "Ben"}
    return {**made, **changes}


def series(*points: list[Any], name: str = "Willow") -> list[dict[str, Any]]:
    return [{"name": name, "points": list(points)}]


def outcome(text: str) -> str:
    got = replay((Add(ALANA, "chart", Text("t", text), "medium"),), RULES)[-1]
    if isinstance(got, Refused):
        return got.reason
    assert isinstance(got, Accepted)
    return "ok"


def x(kind: str) -> dict[str, str]:
    return {"type": kind, "label": "Across", "unit": ""}


def numbered(n: int) -> list[list[int]]:
    return [[i, i] for i in range(n)]


def categories(n: int) -> list[list[Any]]:
    return [[f"c{i}", i] for i in range(n)]


def test_the_kind_is_stored_and_says_its_format() -> None:
    kind = RULES.kinds["chart"]
    assert (kind.family, kind.format, kind.outside) == ("stored", "chart", False)


@pytest.mark.parametrize("made", [
    body(),
    body(type="bar", x=x("category"), series=series(["Oak", 3], ["Pine", -1.5])),
    body(type="scatter", x=x("number"), series=series([1, 2], [1, 3])),
    body(x=x("number"), series=[{"name": f"s{i}", "points": numbered(chart.MAX_POINTS)} for i in range(chart.MAX_SERIES)]),
    body(type="bar", x=x("category"), series=series(*categories(chart.MAX_BAR_CATEGORIES))),
    body(x={"type": "time", "label": "Day"}),
    body(type="bar", x={"type": "category", "label": "Month"}, series=series(["Jan", 420])),
], ids=["gap and time", "bar below zero", "scatter repeats x", "at the point limits", "at the bar limit",
        "a time axis with no unit", "a category axis with no unit"])
def test_a_chart_of_the_shape_is_accepted(made: dict[str, Any]) -> None:
    assert outcome(json.dumps(made)) == "ok"


def test_an_empty_body_is_a_draft() -> None:
    assert outcome("") == "ok"


@pytest.mark.parametrize("made", [
    body(type="pie"),
    body(extra=1),
    body(series=[]),
    body(series=series()),
    body(x={"type": "number", "label": "Load"}, series=series([1, 2])),
    body(y={"label": "Weight"}),
    body(y={"label": "", "unit": "kg"}),
    body(x=x("ordinal")),
    body(type="bar"),
    body(series=series(["2030-03-01", "4"])),
    body(series=series(["2030-03-01", True])),
    body(series=series(["2030-03-01", float("nan")])),
    body(series=series(["2030-03-01", 10 ** 400])),
    body(series=series(["2030-02-30", 1])),
    body(series=series(["20300301", 1])),
    body(series=series(["2030-03-01T09:00Z", 1])),
    body(x=x("number"), series=series(["1", 1])),
    body(x=x("category"), series=series(["", 1])),
    body(series=series(["2030-03-01", None])),
    body(series=series(["2030-03-01", 1], ["2030-03-01", 2])),
    body(series=series(["2030-03-01", 1]) * 2),
    body(x=x("number"), series=series(*numbered(chart.MAX_POINTS + 1))),
    body(series=[{"name": f"s{i}", "points": [["2030-03-01", 1]]} for i in range(chart.MAX_SERIES + 1)]),
    body(type="bar", x=x("category"), series=series(*categories(chart.MAX_BAR_CATEGORIES + 1))),
    body(note="n" * (chart.MAX_TEXT + 1)),
    body(source=3),
])
def test_a_body_outside_the_shape_is_refused_bad_chart(made: dict[str, Any]) -> None:
    assert outcome(json.dumps(made)) == "bad_chart"


def test_text_that_is_not_json_is_refused_bad_chart() -> None:
    assert outcome("xychart-beta") == "bad_chart"


def test_the_refusal_she_reads_names_the_limits() -> None:
    hint = bench_results.HINTS["bad_chart"]
    assert f"{chart.MAX_SERIES} series of {chart.MAX_POINTS} points" in hint
    assert "never 0 for missing" in hint
