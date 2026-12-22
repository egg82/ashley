"""The provider catalog: the shipped one loads, and a file that cannot work is refused by name."""

import pytest
from ashley.inference import catalogue_config, spend_catalog


def test_the_shipped_catalog_loads_with_every_mapped_provider() -> None:
    catalog = spend_catalog.load()
    config = catalogue_config.load()
    assert set(config.providers) <= set(catalog.providers)
    assert config.local == {"fastembed", "sherpa", "wyoming"}
    assert {"anthropic", "openai", "gemini", "gemini_image", "openai_image", "elevenlabs"} <= set(catalog.providers)


def test_a_paid_provider_with_no_balance_read_carries_its_reason_and_page() -> None:
    catalog = spend_catalog.load()
    for name in ("anthropic", "openai", "gemini", "gemini_image", "openai_image"):
        info = catalog.providers[name]
        assert info.kind == "paid" and info.why_unknown and (info.source or "").startswith("https://")


@pytest.mark.parametrize("entry", [{}, {"label": "X"}, {"label": "X", "kind": "free"}, {"label": " ", "kind": "paid"},
                                   {"label": "X", "kind": "paid", "extra": 1}, {"label": "X", "kind": "paid", "source": ""}])
def test_a_provider_entry_that_cannot_work_is_refused(entry: object) -> None:
    with pytest.raises(ValueError):
        spend_catalog.parse({"x": entry})
