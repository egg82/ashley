"""What the piece numbers in a filed model script mean (`model_inputs`). The script was written on its chat's own bench
and is carried over as written, so its numbers are that bench's, while the bench it was filed into gave the same numbers
to other pieces. The script's text is never read for them: every number it could say is settled in the run's index.

A number no model file of the old bench ever had is the project's. One that a model file had means that file, as filed,
while the script is as it was filed; once the script is edited it may have been written on either bench, so where a
model file of the project has had the number too, neither is given and the index says why."""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

Entries = list[dict[str, Any]]


@dataclass(frozen=True)
class FiledPart:
    """A model file of the bench a script was filed from: its file's `name`, and `now`, the piece it was filed as, None
    when it was off that bench by then."""

    name: str
    now: int | None


@dataclass(frozen=True)
class FiledNumbers:
    """For a filed script, `old`: every model file its old bench ever had, by its number there; and `own`: the name of
    every one the bench it is on now ever had, by its number here, filed ones included."""

    old: Mapping[int, FiledPart]
    own: Mapping[int, str]


def renumbered(filed: FiledNumbers, edited: bool, items: Entries, left_out: Entries,
               on_bench: Collection[int]) -> tuple[Entries, Entries]:
    """The index's `items` and `left_out`, given by the bench's own piece ids, by the numbers the script may say: a
    filed part under its old number as well as its own. `edited` is whether the script has changed since it was filed,
    `on_bench` the pieces on the layout."""
    given, left = _by_piece(items), _by_piece(left_out)
    items = [i for i in items if i["piece"] not in filed.old]
    left_out = [i for i in left_out if i["piece"] not in filed.old]
    for number, part in sorted(filed.old.items()):
        if edited and number in filed.own and part.now != number:
            left_out.append({"piece": number, "name": part.name, "why": _either(filed, number, part)})
        elif part.now in given:
            items.append({**given[part.now], "piece": number})
        elif part.now in left:
            left_out.append({**left[part.now], "piece": number})
        else:
            left_out.append({"piece": number, "name": part.name, "why": _absent(part, on_bench)})
    return items, left_out


def _by_piece(entries: Iterable[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {int(e["piece"]): e for e in entries}


def _absent(part: FiledPart, on_bench: Collection[int]) -> str:
    if part.now is None:
        return "it was off the chat's bench when this script was filed, so it is not on this one"
    if part.now in on_bench:
        return f"filed here as piece {part.now}, which this run was not given: name {part.now} in inputs"
    return f"filed here as piece {part.now}, which has been archived or removed since: bring it back to use it"


def _either(filed: FiledNumbers, number: int, part: FiledPart) -> str:
    """Why an edited script's `number` is refused, and what to do instead."""
    here = filed.own[number]
    plain = part.now is not None and (part.now not in filed.old or filed.old[part.now].now == part.now)
    return (f"from the chat this script was filed from, but {here} has been piece {number} of this project, and the "
            "script was edited since, so it could mean either: "
            + (f"say existing({part.now}) for {part.name}, or " if plain else "")
            + "add the script as a new piece, where every number is this project's")
