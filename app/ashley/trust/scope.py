"""Whose approvals a set of rows is: a connection's (`connection_id`: whoever holds it, the household or one person, its
approvals stay with it when it is handed over), or a person's own for a call that goes through no connection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scope:
    household_id: int
    person_id: int | None = None
    connection_id: int | None = None

    def __post_init__(self) -> None:
        if (self.person_id is None) == (self.connection_id is None):
            raise ValueError("a scope is one person's own or one connection's")

    @classmethod
    def of_person(cls, household_id: int, person_id: int) -> "Scope":
        return cls(household_id, person_id=person_id)

    @classmethod
    def of_connection(cls, household_id: int, connection_id: int) -> "Scope":
        return cls(household_id, connection_id=connection_id)
