"""The attention row's one-tap fix, for the web routes: `tools.attention_fix` with its sources' failures as one error."""

from ...tools import attention_fix
from ...tools.tools import ToolsUnavailable


class FixUnavailable(Exception):
    """The household's house or the tools could not be reached; transient."""


async def fix(household_id: int, person_id: int, entity_id: str, action: attention_fix.Action) -> bool | None:
    """`attention_fix.run`: whether the house reported success, None when it has no such thing. Raises FixUnavailable."""
    try:
        return await attention_fix.run(household_id, person_id, entity_id, action)
    except ToolsUnavailable as e:
        raise FixUnavailable(type(e).__name__) from e
