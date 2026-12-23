"""The material readings an analysis takes from `deploy/cad/materials.json`: every material answers every property,
each reading says where it was read, and one no source states is null with the reason, never a zero."""

import json
from pathlib import Path
from typing import Any

MATERIALS = Path(__file__).resolve().parents[2] / "deploy" / "cad" / "materials.json"
PROPERTIES = ("heat_deflection_c", "creep", "impact_charpy_kj_m2", "water_uptake_percent", "uv")


def faults(rows: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for name, row in rows.items():
        for prop in PROPERTIES:
            readings = row.get(prop)
            if not readings:
                found.append(f"{name} {prop}: no reading")
                continue
            for n, reading in enumerate(readings):
                where = f"{name} {prop}[{n}]"
                if "value" not in reading or reading["value"] in (0, "") or reading.get("tolerance") == 0:
                    found.append(f"{where}: an absent figure is null")
                if reading.get("value") is None:
                    if not reading.get("note"):
                        found.append(f"{where}: a null says why")
                    continue
                if not str(reading.get("source", "")).startswith("https://"):
                    found.append(f"{where}: no source")
                if "standard" not in reading or "conditions" not in reading:
                    found.append(f"{where}: standard and conditions are stated or null")
    return found


def test_the_interlayer_adhesion_names_its_sheet() -> None:
    rows = json.loads(MATERIALS.read_text(encoding="utf-8"))["materials"]
    for name, row in rows.items():
        adhesion = row["interlayer_adhesion_mpa"]
        assert adhesion["value"] > adhesion["tolerance"] > 0, name
        assert adhesion["source"].startswith("https://") and adhesion["sheet"], name


def test_every_material_reading_is_sourced_or_null() -> None:
    rows = json.loads(MATERIALS.read_text(encoding="utf-8"))["materials"]
    assert rows
    assert faults(rows) == []
