"""`bench_point`'s `region`, checked before anything is put up: it is for an image, it is written as `bench_look`'s is,
and she has looked at that picture in this conversation, so the numbers come from having seen it."""

from collections.abc import Mapping

from .. import services
from ..looks import config as looks_config
from ..looks.looks import Looks
from ..workshop import stored_file
from ..workshop.model import Owner, Piece
from ..workshop.picture_region import Region
from ..workshop.rules import Rules
from .bench_args import BadArguments
from .bench_look_args import region_of

MINIMUM = looks_config.load().min_region


async def pointed_region(args: Mapping[str, object], owner: Owner, conversation_id: int | None, piece: Piece,
                         rules: Rules) -> Region | None:
    """The region `args` names on `piece`, None when it names none. Raises BadArguments, and `looks.looks.LooksUnavailable`."""
    given = region_of(args, MINIMUM)
    if given is None:
        return None
    kind = rules.kinds.get(piece.kind)
    if kind is None or kind.family != "large" or not stored_file.image_well_formed(piece.text.body):
        raise BadArguments("region is for an image piece")
    looks = [] if conversation_id is None else await services.get(Looks).in_conversation(owner.household_id, conversation_id)
    if not any(look.piece_id == piece.id for look in looks):
        raise BadArguments("look first: call bench_look with this piece_id, then give the region from what you see")
    return Region(given.x, given.y, given.w, given.h)
