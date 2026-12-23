"""Commands and Effects as JSON objects, for the command log's `command` and `effect` columns. Who made a command is
its row's `person_id`, not part of the object. `decode_*` reads what `encode_*` wrote, and ignores a `pin` or `box` in a
stored place or move."""

from dataclasses import replace
from typing import Any, get_args

from ..runs.model import DESIGN
from .commands import (Add, Added, Archive, Archived, Command, Cue, CueAction, Cued, Edit, Edited, Effect, Install,
                       Installed, KEEP, Keep, Link, Linked, Move, Moved, Point, Pointed, Propose, Proposed, Ran, Remove, Removed, Rename,
                       Renamed, Restore, Restored, Run, Save, Saved, Shown, ShownRow, Surfaced, Undo, Uninstalled, Unlink, Unlinked,
                       Unsave, Unsaved, type_of)
from .checklist import AddItem, Item, ItemAdded, ItemDropped, Tick, Ticked
from .filing import FiledFrom
from .links import PieceLink
from .model import SIZES, By, Piece, Place, Size, Text
from .code_lines import Lines
from .picture_region import Region
from .reader import Passage

Json = dict[str, Any]


def encode_command(command: Command) -> Json:
    """The command as JSON; the runner's carries `runner`, since `decide` judges a `by_code` kind by it, one made at a
    device's screen carries `device`, since its row names no person and is not hers, and a change made in a turn
    carries `turn`."""
    return {**_encode(command), **({"runner": True} if command.by.runner else {}),
            **({"device": True} if command.by.device else {}),
            **({"turn": command.by.turn} if command.by.turn is not None else {})}


def _encode(command: Command) -> Json:
    out: Json = {"type": type_of(command)}
    if isinstance(command, Add):
        return {**out, "kind": command.kind, **_text(command.text), **_sized(command.size), **_filed(command.filed)}
    if isinstance(command, Undo):
        return {**out, "seq": command.seq}
    if isinstance(command, Rename):
        return {**out, "title": command.title}
    if isinstance(command, (Link, Unlink)):
        return {**out, **_link(command.link)}
    out["piece_id"] = command.piece_id
    if isinstance(command, Tick):
        return {**out, "item_id": command.item_id, "done": command.done}
    if isinstance(command, AddItem):
        return {**out, "text": command.text, "group": command.group, "how_much": command.how_much}
    if isinstance(command, Cue):
        return {**out, "action": command.action, "seconds": command.seconds}
    if isinstance(command, Point):
        return {**out, "base_version": command.base_version, "passage": _passage(command.passage), "part": command.part,
                "lines": _lines(command.lines), "region": _region(command.region)}
    if isinstance(command, Surfaced):
        return {**out, "rows": _rows(command.rows)}
    if isinstance(command, Move):
        return {**out, "place": _place(command.place), **({} if isinstance(command.held, Keep) else {"held": command.held})}
    if isinstance(command, Edit):
        return {**out, "base_version": command.base_version, **_text(command.text)}
    if isinstance(command, Run):
        return {**out, "base_version": command.base_version, "language": command.language,
                **({} if command.purpose == DESIGN else {"purpose": command.purpose})}
    if isinstance(command, Propose):
        return {**out, "base_version": command.base_version, "enabled": command.enabled, "turn_off": command.turn_off,
                "shadow": command.shadow}
    if isinstance(command, Install):
        return {**out, "proposal": command.proposal, "automation_id": command.automation_id}
    return out


def decode_command(raw: Json, by: By) -> Command:
    turn = raw.get("turn")
    by = replace(by, runner=True) if raw.get("runner") is True else by
    by = replace(by, device=True) if raw.get("device") is True else by
    return _decode(raw, by if not isinstance(turn, int) else replace(by, turn=turn))


def _decode(raw: Json, by: By) -> Command:
    kind = raw["type"]
    if kind == "add":
        return Add(by, str(raw["kind"]), _text_of(raw), _size(raw.get("size")), _filed_of(raw.get("filed")))
    if kind == "remove":
        return Remove(by, int(raw["piece_id"]))
    if kind == "move":
        return Move(by, int(raw["piece_id"]), _place_of(raw["place"]), bool(raw["held"]) if "held" in raw else KEEP)
    if kind == "edit":
        return Edit(by, int(raw["piece_id"]), int(raw["base_version"]), _text_of(raw))
    if kind == "run":
        return Run(by, int(raw["piece_id"]), int(raw["base_version"]), str(raw["language"]), str(raw.get("purpose", DESIGN)))
    if kind == "propose":
        return Propose(by, int(raw["piece_id"]), int(raw["base_version"]), bool(raw["enabled"]), _maybe(raw["turn_off"]),
                       bool(raw.get("shadow", False)))
    if kind == "install":
        return Install(by, int(raw["piece_id"]), int(raw["proposal"]), str(raw["automation_id"]))
    if kind == "cue":
        return Cue(by, int(raw["piece_id"]), _action(raw["action"]), _seconds(raw["seconds"]))
    if kind == "point":
        return Point(by, int(raw["piece_id"]), int(raw["base_version"]), _passage_of(raw["passage"]), _maybe(raw.get("part")),
                     _lines_of(raw.get("lines")), _region_of(raw.get("region")))
    if kind == "surfaced":
        return Surfaced(by, int(raw["piece_id"]), _rows_of(raw["rows"]))
    if kind == "tick":
        return Tick(by, int(raw["piece_id"]), int(raw["item_id"]), bool(raw["done"]))
    if kind == "add_item":
        return AddItem(by, int(raw["piece_id"]), str(raw["text"]), _maybe(raw["group"]), _maybe(raw["how_much"]))
    if kind == "archive":
        return Archive(by, int(raw["piece_id"]))
    if kind == "restore":
        return Restore(by, int(raw["piece_id"]))
    if kind == "save":
        return Save(by, int(raw["piece_id"]))
    if kind == "unsave":
        return Unsave(by, int(raw["piece_id"]))
    if kind == "undo":
        return Undo(by, int(raw["seq"]))
    if kind == "rename":
        return Rename(by, str(raw["title"]))
    if kind in ("link", "unlink"):
        link = _link_of(raw)
        return (Link if kind == "link" else Unlink)(by, link.from_id, link.kind, link.to_id)
    raise ValueError(f"unknown command type {kind!r}")


def encode_effect(effect: Effect) -> Json:
    if isinstance(effect, Added):
        return {"type": "added", "piece": _piece(effect.piece)}
    if isinstance(effect, Removed):
        return {"type": "removed", "piece": _piece(effect.piece)}
    if isinstance(effect, Edited):
        return {"type": "edited", "piece_id": effect.piece_id, "before": _text(effect.before),
                "after": _text(effect.after), **({"outside": True} if effect.outside else {}),
                **({"vouched": True} if effect.vouched else {})}
    if isinstance(effect, Archived):
        return {"type": "archived", "piece": _piece(effect.piece)}
    if isinstance(effect, Restored):
        return {"type": "restored", "piece": _piece(effect.piece)}
    if isinstance(effect, Renamed):
        return {"type": "renamed", "before": effect.before, "after": effect.after}
    if isinstance(effect, Linked):
        return {"type": "linked", **_link(effect.link)}
    if isinstance(effect, Unlinked):
        return {"type": "unlinked", **_link(effect.link)}
    if isinstance(effect, Saved):
        return {"type": "saved", "piece_id": effect.piece_id}
    if isinstance(effect, Unsaved):
        return {"type": "unsaved", "piece_id": effect.piece_id}
    if isinstance(effect, Ran):
        return {"type": "ran", "piece_id": effect.piece_id, "version": effect.version}
    if isinstance(effect, Cued):
        return {"type": "cued", "piece_id": effect.piece_id, "action": effect.action, "seconds": effect.seconds}
    if isinstance(effect, Pointed):
        return {"type": "pointed", "piece_id": effect.piece_id, "version": effect.version,
                "passage": _passage(effect.passage), "part": effect.part, "lines": _lines(effect.lines),
                "region": _region(effect.region)}
    if isinstance(effect, Shown):
        return {"type": "shown", "piece_id": effect.piece_id, "rows": _rows(effect.rows)}
    if isinstance(effect, Proposed):
        return {"type": "proposed", "piece_id": effect.piece_id, "version": effect.version, "enabled": effect.enabled,
                "turn_off": effect.turn_off, "shadow": effect.shadow}
    if isinstance(effect, Installed):
        return {"type": "installed", "piece_id": effect.piece_id, "version": effect.version,
                "automation_id": effect.automation_id, "enabled": effect.enabled, "turn_off": effect.turn_off,
                "proposal": effect.proposal, "shadow": effect.shadow}
    if isinstance(effect, Uninstalled):
        return {"type": "uninstalled", "piece_id": effect.piece_id, "install": effect.install,
                "automation_id": effect.automation_id}
    if isinstance(effect, Ticked):
        return {"type": "ticked", "piece_id": effect.piece_id, "item_id": effect.item_id, "text": effect.text,
                "done": effect.done}
    if isinstance(effect, (ItemAdded, ItemDropped)):
        return {"type": "item_added" if isinstance(effect, ItemAdded) else "item_dropped",
                "piece_id": effect.piece_id, "item": _item(effect.item)}
    return {"type": "moved", "piece_id": effect.piece_id, "before": _place(effect.before),
            "after": _place(effect.after)}


def decode_effect(raw: Json) -> Effect:
    kind = raw["type"]
    if kind == "added":
        return Added(_piece_of(raw["piece"]))
    if kind == "removed":
        return Removed(_piece_of(raw["piece"]))
    if kind == "edited":
        return Edited(int(raw["piece_id"]), _text_of(raw["before"]), _text_of(raw["after"]), raw.get("outside") is True,
                      raw.get("vouched") is True)
    if kind == "archived":
        return Archived(_piece_of(raw["piece"]))
    if kind == "restored":
        return Restored(_piece_of(raw["piece"]))
    if kind == "renamed":
        return Renamed(str(raw["before"]), str(raw["after"]))
    if kind == "linked":
        return Linked(_link_of(raw))
    if kind == "unlinked":
        return Unlinked(_link_of(raw))
    if kind == "saved":
        return Saved(int(raw["piece_id"]))
    if kind == "unsaved":
        return Unsaved(int(raw["piece_id"]))
    if kind == "ran":
        return Ran(int(raw["piece_id"]), int(raw["version"]))
    if kind == "cued":
        return Cued(int(raw["piece_id"]), _action(raw["action"]), _seconds(raw["seconds"]))
    if kind == "pointed":
        return Pointed(int(raw["piece_id"]), int(raw["version"]), _passage_of(raw["passage"]), _maybe(raw.get("part")),
                       _lines_of(raw.get("lines")), _region_of(raw.get("region")))
    if kind == "shown":
        return Shown(int(raw["piece_id"]), _rows_of(raw["rows"]))
    if kind == "proposed":
        return Proposed(int(raw["piece_id"]), int(raw["version"]), bool(raw["enabled"]), _maybe(raw["turn_off"]),
                        bool(raw.get("shadow", False)))
    if kind == "installed":
        return Installed(int(raw["piece_id"]), int(raw["version"]), str(raw["automation_id"]), bool(raw["enabled"]),
                         _maybe(raw["turn_off"]), int(raw["proposal"]), bool(raw.get("shadow", False)))
    if kind == "uninstalled":
        return Uninstalled(int(raw["piece_id"]), int(raw["install"]), str(raw["automation_id"]))
    if kind == "ticked":
        return Ticked(int(raw["piece_id"]), int(raw["item_id"]), str(raw["text"]), bool(raw["done"]))
    if kind in ("item_added", "item_dropped"):
        return (ItemAdded if kind == "item_added" else ItemDropped)(int(raw["piece_id"]), _item_of(raw["item"]))
    if kind == "moved":
        return Moved(int(raw["piece_id"]), _place_of(raw["before"]), _place_of(raw["after"]))
    raise ValueError(f"unknown effect type {kind!r}")


def _item(item: Item) -> Json:
    return {"id": item.id, "text": item.text, "done": item.done, "group": item.group, "how_much": item.how_much}


def _item_of(raw: Json) -> Item:
    return Item(int(raw["id"]), str(raw["text"]), bool(raw["done"]), _maybe(raw["group"]), _maybe(raw["how_much"]))


def _action(raw: object) -> CueAction:
    for action in get_args(CueAction):
        if action == raw:
            return action
    raise ValueError(f"unknown cue action {raw!r}")


def _seconds(raw: Any) -> float | None:
    return None if raw is None else float(raw)


def _passage(passage: Passage | None) -> Json | None:
    return None if passage is None else {"paragraph": passage.paragraph, "start": passage.start, "end": passage.end}


def _lines(lines: Lines | None) -> Json | None:
    return None if lines is None else {"first": lines.first, "last": lines.last}


def _lines_of(raw: Json | None) -> Lines | None:
    return None if raw is None else Lines(int(raw["first"]), int(raw["last"]))


def _region(region: Region | None) -> Json | None:
    return None if region is None else {"x": region.x, "y": region.y, "w": region.w, "h": region.h}


def _region_of(raw: Json | None) -> Region | None:
    return None if raw is None else Region(float(raw["x"]), float(raw["y"]), float(raw["w"]), float(raw["h"]))


def _passage_of(raw: Json | None) -> Passage | None:
    return None if raw is None else Passage(int(raw["paragraph"]), int(raw["start"]), int(raw["end"]))


def _rows(rows: tuple[ShownRow, ...]) -> list[Json]:
    return [{"name": r.name, "value": r.value} for r in rows]


def _rows_of(raw: list[Json]) -> tuple[ShownRow, ...]:
    return tuple(ShownRow(str(r["name"]), str(r["value"])) for r in raw)


def _maybe(raw: object) -> str | None:
    return None if raw is None else str(raw)


def _link(link: PieceLink) -> Json:
    """A link's fields; never `piece_id`, so the log's per-piece queries pass a link's rows by (`postgres_rows`)."""
    return {"from_id": link.from_id, "kind": link.kind, "to_id": link.to_id}


def _link_of(raw: Json) -> PieceLink:
    return PieceLink(int(raw["from_id"]), str(raw["kind"]), int(raw["to_id"]))


def _filed(filed: FiledFrom | None) -> Json:
    return {} if filed is None else {"filed": {"bench": filed.bench_id, "piece": filed.piece_id}}


def _filed_of(raw: Json | None) -> FiledFrom | None:
    return None if raw is None else FiledFrom(int(raw["bench"]), int(raw["piece"]))


def _text(text: Text) -> Json:
    return {"title": text.title, "body": text.body}


def _text_of(raw: Json) -> Text:
    return Text(str(raw["title"]), str(raw["body"]))


def _place(place: Place) -> Json:
    return {"order": place.order, **_sized(place.size), **({"held": True} if place.held else {})}


def _place_of(raw: Json) -> Place:
    return Place(int(raw["order"]), _size(raw.get("size")), bool(raw.get("held")))


def _sized(size: Size | None) -> Json:
    return {} if size is None else {"size": size}


def _size(raw: object) -> Size | None:
    if raw is None:
        return None
    for size in SIZES:
        if size == raw:
            return size
    raise ValueError(f"unknown size {raw!r}")


def _piece(piece: Piece) -> Json:
    return {"id": piece.id, "kind": piece.kind, **_text(piece.text), "version": piece.version,
            "place": _place(piece.place), "changed_by": piece.changed_by,
            **({"outside": True} if piece.outside else {})}


def _piece_of(raw: Json) -> Piece:
    return Piece(int(raw["id"]), str(raw["kind"]), _text_of(raw), int(raw["version"]), _place_of(raw["place"]),
                 int(raw["changed_by"]), raw.get("outside") is True)
