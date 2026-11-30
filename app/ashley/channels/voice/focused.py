"""The bench a wake is at (`docs/decisions.md`, "A bench by voice"): the one the focus of the person its voice named
holds (`VoiceFocus.held`, which renews it). Logs `voice.focus_unavailable` with the device when the focus cannot be read;
the wake is then at no bench and still answered. Never who was named or which bench."""

import logging

from ... import logs, services
from ...workshop.model import Owner
from ...workshop.voice_focus import VoiceFocus, VoiceFocusUnavailable
from ..model import Device

log = logging.getLogger("ashley.channels.voice")


async def focused(device: Device, heard_as: int | None) -> int | None:
    """The bench for the Inbound's `moved_to`: None when the voice named no one or their focus holds none."""
    if heard_as is None:
        return None
    try:
        return await services.get(VoiceFocus).held(Owner(device.household_id, heard_as))
    except VoiceFocusUnavailable:
        logs.warning(log, "voice.focus_unavailable", device=device.id)
        return None
