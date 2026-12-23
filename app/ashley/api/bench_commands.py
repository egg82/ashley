"""A bench command as it arrives on the wire, made into the Workshop's own Command, by the signed-in person."""

from ..workshop.commands import (Add, AddItem, Archive, Command, Edit, Install, Link, Move, Point, Remove, Rename, Restore, Save,
                                 Tick, Undo, Unlink, Unsave)
from ..workshop.install_piece import automation_id_for
from ..workshop.model import By, Place, Text
from .bench_checklist_models import AddItemRequest, TickRequest
from .bench_saved_models import SaveRequest, UnsaveRequest
from .workshop_models import (AddPieceRequest, ArchivePieceRequest, ClearHighlightRequest, EditPieceRequest, InstallPieceRequest,
                              LinkRequest, MovePieceRequest, RemovePieceRequest, RenameBenchRequest, RestorePieceRequest,
                              UndoRequest, UnlinkRequest)

Request = (AddPieceRequest | RemovePieceRequest | MovePieceRequest | EditPieceRequest | ArchivePieceRequest
           | RestorePieceRequest | InstallPieceRequest | UndoRequest | ClearHighlightRequest | LinkRequest | UnlinkRequest
           | SaveRequest | UnsaveRequest | RenameBenchRequest | TickRequest | AddItemRequest)


def command_of(request: Request, by: By, bench_id: int) -> Command:
    if isinstance(request, InstallPieceRequest):
        return Install(by, request.piece_id, request.proposal, automation_id_for(bench_id, request.piece_id))
    if isinstance(request, ClearHighlightRequest):
        return Point(by, request.piece_id, request.base_version, None)
    if isinstance(request, AddPieceRequest):
        return Add(by, request.kind, Text(request.title, request.body))
    if isinstance(request, RemovePieceRequest):
        return Remove(by, request.piece_id)
    if isinstance(request, MovePieceRequest):
        return Move(by, request.piece_id, Place(request.placement.order))
    if isinstance(request, EditPieceRequest):
        return Edit(by, request.piece_id, request.base_version, Text(request.title, request.body))
    if isinstance(request, ArchivePieceRequest):
        return Archive(by, request.piece_id)
    if isinstance(request, RestorePieceRequest):
        return Restore(by, request.piece_id)
    if isinstance(request, (LinkRequest, UnlinkRequest)):
        return (Link if isinstance(request, LinkRequest) else Unlink)(by, request.from_id, request.kind, request.to_id)
    if isinstance(request, (SaveRequest, UnsaveRequest)):
        return (Save if isinstance(request, SaveRequest) else Unsave)(by, request.piece_id)
    if isinstance(request, RenameBenchRequest):
        return Rename(by, request.title)
    if isinstance(request, TickRequest):
        return Tick(by, request.piece_id, request.item_id, request.done)
    if isinstance(request, AddItemRequest):
        return AddItem(by, request.piece_id, request.text, request.group, request.quantity)
    return Undo(by, request.seq)
