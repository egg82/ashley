"""The conditions on whether a person a row names was removed or erased, for a statement that no read of `People` stands in
front of. They are here because every package that needs it may import `db` and few may import `people`."""

from typing import LiteralString


def not_removed(person: LiteralString) -> LiteralString:
    """SQL that is true unless `person` (a column or scalar subquery giving a person's id) is someone whose
    `people.removed_at` is set. True for NULL: a row that names nobody is the household's. Never pass a bare `id`, which
    the subquery would read as its own."""
    return f"NOT EXISTS (SELECT 1 FROM people removed WHERE removed.id = {person} AND removed.removed_at IS NOT NULL)"


def nobody_left(person: LiteralString) -> LiteralString:
    """SQL that is true when `person` (as `not_removed` takes it) is NULL or someone erased, whose id only says whose the
    row was. False for someone removed who can still be put back."""
    return (f"({person} IS NULL OR EXISTS "
            f"(SELECT 1 FROM people erased WHERE erased.id = {person} AND erased.erased_at IS NOT NULL))")
