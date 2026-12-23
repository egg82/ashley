"""Filing one bench into another (`Workshop.file`), in the caller's transaction on two bench rows it holds locked: the
filed bench's pieces are replayed onto the other as Adds, then its links and saves, as commands decided and logged
there like any other, since a bench's state is its log replayed from empty and a piece's id is the seq that added it.
Each Add says which piece it copies (`FiledFrom`), which is how a filed script's numbers are known (`numbers`)."""

from dataclasses import replace
from typing import Any

from psycopg import AsyncConnection

from . import capture, facts, model_inputs, postgres_links, postgres_saves
from . import postgres_rows as rows
from .codec import decode_command, decode_effect
from .commands import Add, Added, Archive, Command, Reason
from .decide import Accepted
from .filed_numbers import FiledNumbers, FiledPart
from .filing import FiledFrom
from .links import Link
from .model import Bench, By, Piece
from .postgres_apply import decided
from .rules import Rules
from .saves import Save

Conn = AsyncConnection[tuple[Any, ...]]


async def _adders(conn: Conn, bench_id: int, pieces: list[Piece]) -> dict[int, By]:
    """Who added each piece, with the turn they added it in, read from the command that added it (its id is its seq)."""
    cur = await conn.execute("SELECT seq, person_id, command FROM bench_commands WHERE bench_id = %s AND seq = ANY(%s)",
                             (bench_id, [p.id for p in pieces]))
    return {int(seq): decode_command(raw, By(person_id)).by for seq, person_id, raw in await cur.fetchall()}


def _cited(piece: Piece, rules: Rules) -> tuple[int, ...]:
    """The pieces `piece`'s body names by id."""
    kind = rules.kinds.get(piece.kind)
    if kind is not None and kind.format == "capture":
        ref = capture.reference_of(piece.text.body)
        return () if ref is None else (ref.file,)
    return facts.pieces_cited(piece.text.body) if kind is not None and kind.format == "facts" else ()


def _carried(piece: Piece, ids: dict[int, int], rules: Rules) -> str | None:
    """`piece`'s body naming those pieces by their new `ids`; None when `ids` lacks one."""
    if not _cited(piece, rules):
        return piece.text.body
    renumber = capture.renumbered if rules.kinds[piece.kind].format == "capture" else facts.recited
    return renumber(piece.text.body, ids)


def cited_first(pieces: list[Piece], rules: Rules) -> list[Piece]:
    """`pieces` in their order, each preceded by the pieces its body cites that are among them, so a citing piece is
    added after what it cites (a piece is judged against the bench as it stands when it is added)."""
    by_id = {p.id: p for p in pieces}
    out: list[Piece] = []
    seen: set[int] = set()

    def put(piece: Piece) -> None:
        if piece.id in seen:
            return
        seen.add(piece.id)
        for cited in _cited(piece, rules):
            if cited in by_id:
                put(by_id[cited])
        out.append(piece)

    for piece in pieces:
        put(piece)
    return out


async def replayed(conn: Conn, source: Bench, target: Bench, next_seq: int, by: By,
                   rules: Rules) -> tuple[int, int, Reason | None]:
    """`source`'s layout and shelf replayed onto `target`, whose next seq is `next_seq`: each piece added last, in
    order, as the one who added it in the turn they added it, marked outside as it is; then its links between them,
    its saves and the shelf's archives, made `by` the person filing. How many pieces were added, `target`'s next seq, and
    the first refusal's reason, after which nothing more is tried and the caller rolls back."""
    layout, shelf = await rows.pieces(conn, source.id), await rows.shelf(conn, source.id)
    pieces = cited_first([*layout, *shelf], rules)
    adders = await _adders(conn, source.id, pieces)
    new_ids = {p.id: next_seq + n for n, p in enumerate(pieces)}
    ids: dict[int, int] = {}
    for piece in pieces:
        body = _carried(piece, new_ids, rules)
        if body is None:
            return len(ids), next_seq, "bad_capture" if rules.kinds[piece.kind].format == "capture" else "bad_citation"
        added = Add(replace(adders[piece.id], outside=piece.outside), piece.kind, replace(piece.text, body=body),
                    piece.place.size, FiledFrom(source.id, piece.id))
        decision = await decided(conn, target.id, target.household_id, next_seq, target.title, added, rules)
        if not isinstance(decision, Accepted):
            return len(ids), next_seq, decision.reason
        ids[piece.id], next_seq = decision.seq, decision.state.next_seq
    links = sorted((l for l in await postgres_links.held(conn, source.id) if l.from_id in ids and l.to_id in ids),
                   key=lambda l: (l.from_id, l.kind, l.to_id))
    saves = sorted(i for i in await postgres_saves.held(conn, source.id) if i in ids)
    then: list[Command] = [*(Link(by, ids[l.from_id], l.kind, ids[l.to_id]) for l in links),
                           *(Save(by, ids[i]) for i in saves), *(Archive(by, ids[p.id]) for p in shelf)]
    for command in then:
        decision = await decided(conn, target.id, target.household_id, next_seq, target.title, command, rules)
        if not isinstance(decision, Accepted):
            return len(ids), next_seq, decision.reason
        next_seq = decision.state.next_seq
    return len(ids), next_seq, None


async def numbers(conn: Conn, bench_id: int, piece_id: int, rules: Rules) -> FiledNumbers | None:
    """What the numbers in piece `piece_id`'s script mean, read from the log of `bench_id` and of the bench the piece was
    filed from, removed pieces included; None for a piece whose Add names no bench it was filed from."""
    cur = await conn.execute("SELECT command FROM bench_commands WHERE bench_id = %s AND seq = %s AND outcome = 'accepted' "
                             "AND command->>'type' = 'add'", (bench_id, piece_id))
    row = await cur.fetchone()
    script = None if row is None else decode_command(row[0], By(None))
    if not isinstance(script, Add) or script.filed is None:
        return None
    source = script.filed.bench_id
    old = {pid: name for pid, name, _ in await _model_files(conn, source, rules)}
    here = await _model_files(conn, bench_id, rules)
    now = {filed.piece_id: pid for pid, _, filed in here if filed is not None and filed.bench_id == source}
    return FiledNumbers({pid: FiledPart(name, now.get(pid)) for pid, name in old.items()},
                        {pid: name for pid, name, _ in here})


async def _model_files(conn: Conn, bench_id: int, rules: Rules) -> list[tuple[int, str, FiledFrom | None]]:
    """Every model file ever added to the bench: its piece id, its file's name and the piece it was filed from."""
    kinds = [name for name, kind in rules.kinds.items() if kind.format == "file"]
    cur = await conn.execute(
        "SELECT command, effect FROM bench_commands WHERE bench_id = %s AND outcome = 'accepted' "
        "AND command->>'type' = 'add' AND command->>'kind' = ANY(%s) ORDER BY seq", (bench_id, kinds))
    found: list[tuple[int, str, FiledFrom | None]] = []
    for raw, effect in await cur.fetchall():
        command, added = decode_command(raw, By(None)), decode_effect(effect)
        if isinstance(command, Add) and isinstance(added, Added):
            file = model_inputs.importable(added.piece, rules)
            if file is not None:
                found.append((added.piece.id, file.name, command.filed))
    return found


async def loose(conn: Conn, bench: Bench) -> bool:
    """Whether `bench` is a chat's own: unlisted, with a chat still on it (filing moves every chat off). Holds for the
    rest of the transaction only when the caller holds the bench's row."""
    cur = await conn.execute("SELECT 1 FROM chats WHERE bench_id = %s AND household_id = %s LIMIT 1",
                             (bench.id, bench.household_id))
    return not bench.listed and await cur.fetchone() is not None


async def moved_chats(conn: Conn, source: Bench, target: Bench) -> int:
    """The chats working on `source` now work on `target`: how many moved."""
    cur = await conn.execute(
        "UPDATE chats SET bench_id = %s WHERE bench_id = %s AND household_id = %s RETURNING id",
        (target.id, source.id, source.household_id))
    return len(await cur.fetchall())
