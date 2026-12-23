"""The wire shape of a device's screen layout, as the kiosk page reads it."""

from pydantic import BaseModel, ConfigDict, Field

from ..workshop.model import Size


class KioskPiece(BaseModel):
    """One piece of the screen: `id` its stable key, `kind` what it is (`clock`, `home`, `conversation`, `controls`, `agenda`, `weather`, `board`, `todo`),
    `order` its place among the pieces (0 first, no gaps) and `size` how much of the row it takes (`small` a quarter,
    `medium` a half, `large` three quarters, `full` the row), `pinned` whether a person holds its order and size, so she
    leaves it, and `pinned_here` whether that was done at this screen."""

    id: int
    kind: str
    order: int
    size: Size
    pinned: bool
    pinned_here: bool


class KioskLayout(BaseModel):
    """The device's screen as it is laid out. `laid_out` is false while nothing has changed it, and the page then shows its
    fixed layout; `seq` is the last change's number, 0 when not laid out; `placed` are the pieces in order;
    `arrange_idle_s` is how long the page stays in Arrange with nothing touched."""

    laid_out: bool
    seq: int
    placed: list[KioskPiece]
    arrange_idle_s: float


class KioskMove(BaseModel):
    """A move made at the screen: put piece `piece_id` at `order` among the pieces as they stand (the unpinned others
    shift), at `size`; `pinned` pins it, unpins it (false) or, null, leaves that as it is."""

    model_config = ConfigDict(extra="forbid")

    piece_id: int
    order: int = Field(ge=0)
    size: Size
    pinned: bool | None = None
