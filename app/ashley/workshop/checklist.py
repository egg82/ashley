"""A checklist piece's body (kind `checklist`, format `checklist`) and the two Commands that change one item of it.

The body is one JSON object of exactly `items`, a list in the order shown, each an object with
- `id`: a positive integer, unique within the piece;
- `text`: 1 to `MAX_TEXT` characters, not only whitespace;
- `done`: true or false;
- `group`: optional, the heading the item sits under, 1 to `MAX_GROUP` characters;
- `how_much`: optional, how much of it, in words or figures, 1 to `MAX_HOW_MUCH` characters.
Any other key or type is refused. An empty body is a draft and passes.

`Tick` and `AddItem` name no version of the piece: `decide` judges each against the body as it stands under the bench's
lock, so two ticks of different items both land. Each changes the body (and so the piece's version, which makes an Edit
made from an older read stale)."""

import json
from dataclasses import dataclass
from typing import Any

from .automation_config import object_of
from .model import By, Piece
from .reasons import Reason

MAX_TEXT, MAX_GROUP, MAX_HOW_MUCH = 200, 60, 40
_REQUIRED = frozenset(("id", "text", "done"))
_OPTIONAL = {"group": MAX_GROUP, "how_much": MAX_HOW_MUCH}


@dataclass(frozen=True)
class Item:
    id: int
    text: str
    done: bool
    group: str | None = None
    how_much: str | None = None


@dataclass(frozen=True)
class Tick:
    """Set item `item_id` of checklist piece `piece_id` done, or not done."""

    by: By
    piece_id: int
    item_id: int
    done: bool


@dataclass(frozen=True)
class AddItem:
    """Add an item, not done, last in checklist piece `piece_id`, under `group`. Its id is one past the highest."""

    by: By
    piece_id: int
    text: str
    group: str | None = None
    how_much: str | None = None


@dataclass(frozen=True)
class Ticked:
    """Item `item_id` of piece `piece_id`, whose words were `text`, went to `done` from the other state."""

    piece_id: int
    item_id: int
    text: str
    done: bool


@dataclass(frozen=True)
class ItemAdded:
    piece_id: int
    item: Item


@dataclass(frozen=True)
class ItemDropped:
    """`item` left piece `piece_id`: what undoing its `ItemAdded` does."""

    piece_id: int
    item: Item


ItemEffect = Ticked | ItemAdded | ItemDropped


def items_of(body: str) -> tuple[Item, ...] | None:
    """The items `body` holds; None when it is empty or not of the shape above."""
    try:
        loaded = object_of(json.loads(body))
    except ValueError:
        return None
    if loaded is None or set(loaded) != {"items"}:
        return None
    raw: object = loaded["items"]
    listed: Any = raw
    if not isinstance(raw, list):
        return None
    got = [_item(one) for one in listed]
    items = tuple(i for i in got if i is not None)
    return items if len(items) == len(got) and len({i.id for i in items}) == len(items) else None


def well_formed(body: str) -> bool:
    """Whether `body` is empty or a list of items of the shape above."""
    return not body.strip() or items_of(body) is not None


def judged(piece: Piece, fmt: str, max_chars: int, command: Tick | AddItem) -> ItemEffect | Reason:
    """`command` on `piece`, whose kind has format `fmt`: the first refusal that applies of `not_checklist`; for a Tick
    `no_such_item`, then `already_ticked` when the item is so already; for an AddItem `bad_checklist` (a text, group or
    how_much out of bounds) then `too_long`."""
    if fmt != "checklist":
        return "not_checklist"
    items = items_of(piece.text.body) or ()
    if isinstance(command, Tick):
        item = next((i for i in items if i.id == command.item_id), None)
        if item is None:
            return "no_such_item"
        return "already_ticked" if item.done == command.done else Ticked(piece.id, item.id, item.text, command.done)
    new = Item(max((i.id for i in items), default=0) + 1, command.text, False, command.group, command.how_much)
    if _item(_fields(new)) is None:
        return "bad_checklist"
    added = ItemAdded(piece.id, new)
    return "too_long" if len(applied(piece.text.body, added)) > max_chars else added


def applied(body: str, effect: ItemEffect) -> str:
    """`body` after `effect`."""
    items = list(items_of(body) or ())
    if isinstance(effect, Ticked):
        items = [Item(i.id, i.text, effect.done, i.group, i.how_much) if i.id == effect.item_id else i for i in items]
    elif isinstance(effect, ItemAdded):
        items.append(effect.item)
    else:
        items = [i for i in items if i.id != effect.item.id]
    return json.dumps({"items": [_fields(i) for i in items]}, ensure_ascii=False)


def inverse(effect: Ticked | ItemAdded, body: str) -> ItemEffect | None:
    """The effect that undoes `effect` on `body` as it stands; None when the item is no longer as `effect` left it."""
    items = items_of(body) or ()
    if isinstance(effect, ItemAdded):
        return ItemDropped(effect.piece_id, effect.item) if effect.item in items else None
    held = any(i.id == effect.item_id and i.text == effect.text and i.done == effect.done for i in items)
    return Ticked(effect.piece_id, effect.item_id, effect.text, not effect.done) if held else None


def _fields(item: Item) -> dict[str, object]:
    out: dict[str, object] = {"id": item.id, "text": item.text, "done": item.done}
    if item.group is not None:
        out["group"] = item.group
    if item.how_much is not None:
        out["how_much"] = item.how_much
    return out


def _item(raw: object) -> Item | None:
    fields = object_of(raw)
    if fields is None or not _REQUIRED <= frozenset(fields) <= _REQUIRED | frozenset(_OPTIONAL):
        return None
    number, text, done = fields["id"], fields["text"], fields["done"]
    if type(number) is not int or number < 1 or not _words(text, MAX_TEXT) or type(done) is not bool:
        return None
    if any(k in fields and not _words(fields[k], limit) for k, limit in _OPTIONAL.items()):
        return None
    return Item(number, text, done, fields.get("group"), fields.get("how_much"))


def _words(value: object, limit: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit and "\x00" not in value
