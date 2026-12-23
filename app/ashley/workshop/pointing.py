"""Judging a Point: which kinds of piece hold which location, and whether the one named is inside the piece."""

from . import code_lines, picture_region, reader, stored_file
from .commands import Point, Pointed, Reason
from .model import Piece
from .rules import CIRCUIT_LANGUAGE, MODEL_LANGUAGE, Rules


def judged(piece: Piece, command: Point, rules: Rules) -> Pointed | Reason:
    """What a Point at `piece`, one on the layout, does, or why it is refused (`decide`, "Point")."""
    kind = rules.kinds.get(piece.kind)
    if kind is None:
        return "unknown_kind"
    model = kind.format == "code" and kind.language == MODEL_LANGUAGE
    source = kind.format == "code" and kind.language not in (MODEL_LANGUAGE, CIRCUIT_LANGUAGE)
    picture = kind.family == "large" and stored_file.image_well_formed(piece.text.body)
    if command.part is not None and not model:
        return "not_model"
    if command.passage is not None and kind.format != "reader":
        return "not_reader"
    if command.lines is not None and not source:
        return "not_reader"
    if command.region is not None and not picture:
        return "not_reader"
    if command.passage is None and kind.format != "reader" and not (model or source or picture):
        return "not_reader"
    if command.base_version != piece.version:
        return "stale_base"
    page = reader.page_of(piece.text.body)
    if command.passage is not None and (page is None or not reader.holds(page, command.passage)):
        return "bad_passage"
    if command.lines is not None and not code_lines.holds(piece.text.body, command.lines):
        return "bad_passage"
    if command.region is not None and not picture_region.holds(command.region):
        return "bad_passage"
    return Pointed(piece.id, piece.version, command.passage, command.part, command.lines, command.region)
