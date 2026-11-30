"""`fit` over a report where some fields could not be read: a need any field shows missing is `lacks`, whatever else is
unknown; otherwise an unread field a need depends on is `unknown`."""

from ashley.herdr.fit import Needs, fit
from ashley.herdr.model import Gpu, MachineReport


def _report(gpus: tuple[Gpu, ...] | None, usb: None = None, memory_mb: int | None = 8000) -> MachineReport:
    return MachineReport("m", "Test Linux", "6.1", "Test CPU", 4, memory_mb, memory_mb, gpus, False, ("pio",), usb)


def test_a_need_shown_missing_is_lacks_even_beside_an_unread_field() -> None:
    assert fit(_report(gpus=()), Needs(gpu=True, usb=("1234:abcd",))) == "lacks"


def test_a_tool_shown_missing_is_lacks_even_beside_unread_memory() -> None:
    assert fit(_report(gpus=None, memory_mb=None), Needs(tools=("sigrok-cli",), memory_mb=4000)) == "lacks"


def test_an_unread_field_with_every_other_need_met_is_unknown() -> None:
    assert fit(_report(gpus=(Gpu("Test GPU", 8192),)), Needs(gpu=True, usb=("1234:abcd",))) == "unknown"


def test_every_need_shown_present_fits() -> None:
    assert fit(_report(gpus=(Gpu("Test GPU", 8192),)), Needs(gpu=True, tools=("pio",), memory_mb=4000)) == "fits"
