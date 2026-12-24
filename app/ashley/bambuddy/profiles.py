"""Which of Bambuddy's slicer profiles a slice uses, chosen as Bambuddy's own Slice dialog chooses them (v1.4.1's
`sliceLoadedSpools.ts`, `slicePresetPicker.ts` and `slicerPrinterMatch.ts`), from the listing of
`GET /api/v1/slicer/presets`. Pure: `slicing` does the reads. A bundled ("standard") profile says its printer only in its
name ("@BBL X1C", 0.4 nozzle unless it says another), so a profile whose name states another printer or nozzle is never
taken. Left out of the dialog's rules: a user's printer profile matched through the one it was saved from (the printer
profile here is always the one named after the printer's model and nozzle), and its table of irregular setting ids."""

import re
from dataclasses import dataclass
from typing import Literal

from ..printing.model import ProfileFound
from . import wire

Fit = Literal["match", "mismatch", "unknown"]
DEFAULT_NOZZLE = "0.4"
_DEFAULT_LAYER_MM = 0.2
_ALIASES = {"A1 MINI": "A1M", "H2D PRO": "H2DP"}
_NOZZLE = re.compile(r"^(.*?)\s+(\d+(?:\.\d+)?)\s*(mm)?\s*(nozzle)?\s*$", re.IGNORECASE)
_BARE_NOZZLE = re.compile(r"^(\d+(?:\.\d+)?)\s*(?:mm)?\s*(?:nozzle)?$", re.IGNORECASE)
_MAKER = re.compile(r"^Bambu Lab\s+(.+)$", re.IGNORECASE)
_LAYER = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*mm\b", re.IGNORECASE)
_FOR_PRINTER = re.compile(r"\s*@.*$")


@dataclass(frozen=True)
class Target:
    """The printer profile's `name`, which every other profile is checked against, and `models`, Bambuddy's long printer
    names to their short codes (`GET /api/v1/slicer/printer-models`)."""

    name: str
    models: dict[str, str]


def printer_name(model: str | None, nozzle: str, models: dict[str, str]) -> str | None:
    """The name the slicer gives the printer profile of `model` ("X1C") with `nozzle`, None for a model it lacks."""
    long = next((long for long, short in models.items() if short == model), None)
    if long is None:
        return None
    return f"{long if long.startswith('Bambu Lab ') else f'Bambu Lab {long}'} {nozzle} nozzle"


def _tiers(listing: wire.Presets) -> tuple[tuple[str, wire.Tier], ...]:
    """The dialog's order of preference."""
    return (("local", listing.local), ("orca_cloud", listing.orca_cloud), ("cloud", listing.cloud),
            ("standard", listing.standard))


def printer_profile(listing: wire.Presets, name: str) -> wire.PresetRef | None:
    return next((wire.PresetRef(source=source, id=p.id) for source, tier in _tiers(listing)
                 for p in tier.printer if p.name == name), None)


def _nozzled(text: str) -> tuple[str, str | None]:
    """`text` without its trailing nozzle size, and the size."""
    found = _NOZZLE.match(text)
    if found and (found[3] or found[4] or "." in found[2]) and 0.1 <= float(found[2]) <= 2.0:
        return found[1].strip(), found[2]
    return text.strip(), None


def _tag(name: str) -> tuple[str | None, str | None] | None:
    """The printer model and nozzle a profile's name states, None when it states neither."""
    cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
    if "@BBL " in cleaned:
        token, nozzle = _nozzled(cleaned.split("@BBL ", 1)[1])
        return (token, nozzle) if token else None
    if "@" not in cleaned:
        return None
    suffix = cleaned.rsplit("@", 1)[1].strip()
    if long := _MAKER.match(suffix):
        return _nozzled(long[1])
    bare = _BARE_NOZZLE.match(suffix)
    return (None, bare[1]) if bare and 0.1 <= float(bare[1]) <= 2.0 else None


def _squeezed(text: str) -> str:
    return "".join(text.split()).lower()


def _same_model(token: str, model: str, models: dict[str, str]) -> bool:
    long = next((long for long, short in models.items() if short == token), token)
    a, b = token.upper(), model.upper()
    return (_squeezed(long.removeprefix("Bambu Lab ")) == _squeezed(model) or a == b
            or _ALIASES.get(a) == b or _ALIASES.get(b) == a)


def fits(profile: wire.Profile, target: Target) -> Fit:
    if profile.compatible_printers:
        listed = {n.removeprefix("#").strip() for n in profile.compatible_printers}
        return "match" if target.name in listed else "mismatch"
    tag, selected = _tag(profile.name), _MAKER.match(target.name)
    if tag is None or selected is None:
        return "unknown"
    model, nozzle = _nozzled(selected[1])
    token, size = tag
    if token is None:
        return "mismatch" if nozzle and size and float(size) != float(nozzle) else "unknown"
    if not _same_model(token, model, target.models):
        return "mismatch"
    return "mismatch" if nozzle and float(size or DEFAULT_NOZZLE) != float(nozzle) else "match"


def processes(listing: wire.Presets, target: Target) -> list[tuple[wire.PresetRef, str, Fit]]:
    """Every process profile the printer can take, in the dialog's order, each name once."""
    found: dict[str, tuple[wire.PresetRef, str, Fit]] = {}
    for source, tier in _tiers(listing):
        for p in tier.process:
            fit = fits(p, target)
            if fit != "mismatch":
                found.setdefault(p.name, (wire.PresetRef(source=source, id=p.id), p.name, fit))
    return list(found.values())


def _layer(name: str | None) -> float | None:
    found = _LAYER.match(name or "")
    return float(found[1]) if found and float(found[1]) > 0 else None


def _base_process(name: str | None) -> str | None:
    if not name or not _FOR_PRINTER.search(name):
        return None
    return _FOR_PRINTER.sub("", name).strip().lower() or None


def default_process(found: list[tuple[wire.PresetRef, str, Fit]], of_file: str | None) -> tuple[wire.PresetRef, str] | None:
    """The process the dialog pre-picks: the one the file was made with (`of_file`) or its namesake for this printer,
    else the one whose layer height is nearest the file's, or 0.2 mm, the coarser on a tie."""
    for ref, name, _ in found:
        if name == of_file:
            return ref, name
    base, height = _base_process(of_file), _layer(of_file) or _DEFAULT_LAYER_MM

    def near(entry: tuple[wire.PresetRef, str, Fit]) -> tuple[float, float]:
        layer = _layer(entry[1])
        return (float("inf"), 0.0) if layer is None else (round(abs(layer - height), 4), -layer)

    for wanted in ("match", "unknown"):
        fitting = [f for f in found if f[2] == wanted]
        same = next((f for f in fitting if base and _base_process(f[1]) == base), None)
        if same or fitting:
            ref, name, _ = same or min(fitting, key=near)
            return ref, name
    return None


def _base_name(name: str) -> str:
    """A profile name without its "# " clone prefix and "@printer" suffix, case-folded."""
    text = re.sub(r"^#\s*", "", name)
    at = text.rfind("@")
    return " ".join((text[:at] if at > 0 else text).split()).lower()


def _filament_id(text: str | None) -> str:
    return (text or "").split("_")[0].upper()


def _saved(tray: wire.LoadedTray) -> wire.SpoolPreset | None:
    """The profile Bambuddy recorded for the slot, unless the slot has been set to another filament since."""
    saved = tray.saved_preset
    if saved is None:
        return None
    preset, held, recorded = _filament_id(saved.preset_id), _filament_id(tray.tray_info_idx), _filament_id(saved.tray_info_idx)
    if recorded and held:
        return saved if recorded == held else None
    if not re.match(r"GFS[A-Z]", preset) or not held.startswith("GF"):
        return saved
    return saved if "GF" + preset[3:] == held else None


def _saved_ref(saved: wire.SpoolPreset, listing: wire.Presets) -> wire.PresetRef | None:
    if saved.preset_source == "local":
        found = re.fullmatch(r"local_(\d+)", saved.preset_id)
        return wire.PresetRef(source="local", id=found[1]) if found else None
    if saved.preset_source in ("cloud", "orca_cloud"):
        ref = wire.PresetRef(source=saved.preset_source, id=saved.preset_id)
        return listing.stock_aliases.get(f"{ref.source}:{ref.id}", ref)
    return None


def _candidates(tray: wire.LoadedTray, saved: wire.SpoolPreset | None) -> list[tuple[str, ProfileFound]]:
    """The names to look the slot up by, strongest first. The dialog tries the generic one only for a slot with no brand
    text; here it is also the last resort after a brand no profile is named for."""
    found: list[tuple[str, ProfileFound]] = []
    if saved and saved.preset_name:
        found.append((saved.preset_name, "name"))
    if brand := (tray.tray_sub_brands or "").strip():
        if _filament_id(tray.tray_info_idx).startswith("GF") and not brand.lower().startswith("bambu "):
            found.append((f"Bambu {brand}", "name"))
        found.append((brand, "name"))
    found.append((f"Generic {tray.tray_type}", "generic"))
    return found


def filament(tray: wire.LoadedTray, listing: wire.Presets,
             target: Target) -> tuple[wire.PresetRef, str, ProfileFound] | None:
    """The filament profile of a loaded slot: the one saved for it, by id, when it is listed and fits the printer; else by
    name. A profile found by name must not state another material. None when nothing fits."""
    saved = _saved(tray)
    ref = _saved_ref(saved, listing) if saved else None
    tiers = _tiers(listing)
    if ref is not None:
        held = next((p for source, tier in tiers if source == ref.source for p in tier.filament if p.id == ref.id), None)
        if held is not None and fits(held, target) != "mismatch":
            return ref, held.name, "saved_profile"
        tiers = tuple(sorted(tiers, key=lambda t: t[0] != ref.source))
    material = (tray.tray_type or "").strip().upper()
    for wanted, how in _candidates(tray, saved):
        unknown: tuple[wire.PresetRef, str, ProfileFound] | None = None
        for source, tier in tiers:
            for p in tier.filament:
                stated = (p.filament_type or "").strip().upper()
                if _base_name(p.name) != _base_name(wanted) or (stated and stated != material):
                    continue
                fit = fits(p, target)
                if fit == "match":
                    return wire.PresetRef(source=source, id=p.id), p.name, how
                if fit == "unknown" and unknown is None:
                    unknown = wire.PresetRef(source=source, id=p.id), p.name, how
        if unknown:
            return unknown
    return None
