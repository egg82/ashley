"""Where a look's picture is kept: under its own prefix in the object store, apart from a bench's files
(`ashley.files.intake.PREFIX`), because a picture she was given outlives the piece it was of: what names it is the look's
row, not a piece. The files sweep deletes it once no look's row does (`ashley.looks.file_references`)."""

PREFIX = "look/"


def key_of(household_id: int, sha256: str) -> str:
    """Where a look's bytes are: under their household, as a file's are."""
    return f"{PREFIX}{household_id}/{sha256}"
