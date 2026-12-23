"""Which of Home Assistant's devices pan or tilt, from the entity registry: the `translation_key`s its TP-Link
integration gives a camera's motor buttons and step numbers (`components/tplink` `button.py` and `number.py`). An
axis needs both its buttons and its step number; a disabled entity is not there."""

from collections.abc import Mapping

from .ha_json import JsonObject, text
from .house import Axis, PanTilt

_PAN = ("pan_step", "pan_right", "pan_left")
_TILT = ("tilt_step", "tilt_up", "tilt_down")


def pan_tilts(entities: list[JsonObject], devices: list[JsonObject]) -> tuple[PanTilt, ...]:
    """The registries' rows as the devices that pan or tilt, by name."""
    keyed: dict[str, dict[str, str]] = {}
    for row in entities:
        key, entity_id = text(row.get("translation_key")), text(row.get("entity_id"))
        device = text(row.get("device_id"))
        domain = "number." if key.endswith("_step") else "button."
        if key in _PAN + _TILT and device and entity_id.startswith(domain) and row.get("disabled_by") is None:
            keyed.setdefault(device, {})[key] = entity_id
    names = {text(d.get("id")): text(d.get("name_by_user")) or text(d.get("name")) for d in devices}
    found = [PanTilt(device, names.get(device) or device, _axis(held, _PAN), _axis(held, _TILT))
             for device, held in keyed.items()]
    return tuple(sorted((p for p in found if p.pan or p.tilt), key=lambda p: (p.name, p.device)))


def _axis(held: Mapping[str, str], keys: tuple[str, str, str]) -> Axis | None:
    step, plus, minus = (held.get(k) for k in keys)
    return None if step is None or plus is None or minus is None else Axis(step, plus, minus)
