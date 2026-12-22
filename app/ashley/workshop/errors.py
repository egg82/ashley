"""What the Workshop service raises on purpose (`workshop.Workshop`)."""


class WorkshopError(Exception):
    """Base of what the service raises on purpose."""


class WorkshopUnavailable(WorkshopError):
    """No writable primary could be reached, or none is wired. Nothing was written. Transient."""


class BenchNotFound(WorkshopError):
    """No bench of the owner's has that id."""


class BenchClosed(WorkshopError):
    """The bench is closed, so it takes no command. Nothing was logged."""


class UnknownOwner(WorkshopError):
    """The owner is not a person of that household."""


class ScreenNotFound(WorkshopError):
    """The household has no unrevoked device of that id."""
