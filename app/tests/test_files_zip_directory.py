"""The names in a zip, read from its directory in chunks (`ashley.files.zip_directory`): the answer is `zipfile`'s on the
same bytes, whatever the chunks, and an archive that is damaged names nothing."""

import io
import struct
import zipfile

import pytest
from ashley.files.zip_directory import TAIL, Names, locate

WANTED = "3D/3dmodel.model"


def archive(names: list[str], comment: bytes = b"", extra: bytes = b"") -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in names:
            info = zipfile.ZipInfo(name)
            info.extra = extra
            info.comment = extra
            z.writestr(info, b"some bytes")
        z.comment = comment
    return out.getvalue()


def as_zip64(data: bytes) -> bytes:
    """`data`, a zip with no comment, with its sizes in the 64-bit records and the 32-bit ones saturated."""
    count, length, offset = struct.unpack_from("<HLL", data, len(data) - 12)
    at = len(data) - 22
    record = struct.pack("<4sQHHLLQQQQ", b"PK\x06\x06", 44, 45, 45, 0, 0, count, count, length, offset)
    locator = struct.pack("<4sLQL", b"PK\x06\x07", 0, at, 1)
    end = struct.pack("<4sHHHHLLH", b"PK\x05\x06", 0, 0, 0xFFFF, 0xFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0)
    return data[:at] + record + locator + end


def ours(data: bytes, chunk: int) -> bool:
    where = locate(data[-TAIL:], len(data))
    if where is None:
        return False
    names = Names(WANTED)
    for at in range(where[0], where[1], chunk):
        names.feed(data[at:min(at + chunk, where[1])])
    return names.found()


def theirs(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return WANTED in z.namelist()
    except zipfile.BadZipFile:
        return False


MANY = [f"part-{n}" for n in range(3000)]
PLAIN = archive([WANTED, "[Content_Types].xml"])
SOUND = {"first": PLAIN, "last": archive([*MANY, WANTED]), "commented": archive([WANTED], b"c" * 65535),
         "extras": archive(["a", WANTED, "b"], extra=struct.pack("<HH", 0x7777, 900) + b"e" * 900),
         "bytes in front": b"#!/bin/sh\n" + PLAIN, "zip64": as_zip64(PLAIN), "zip64 bytes in front": b"x" * 99 + as_zip64(PLAIN)}
WITHOUT = {"others": archive(MANY), "near names": archive(["3dmodel.model", WANTED + "x", "x" + WANTED]),
           "empty": archive([]), "no zip": b"PK\x03\x04 not really a zip", "nothing": b"",
           "cut short": PLAIN[:-30], "end only": PLAIN[-22:],
           "damaged entry": PLAIN.replace(b"PK\x01\x02", b"PK\x01\x03", 1)}


@pytest.mark.parametrize("chunk", [1, 47, 4096, 1 << 20])
@pytest.mark.parametrize("name", [*SOUND, *WITHOUT])
def test_the_answer_is_zipfiles_whatever_the_chunks(name: str, chunk: int) -> None:
    data = {**SOUND, **WITHOUT}[name]
    assert ours(data, chunk) is theirs(data) is (name in SOUND)


def test_a_directory_that_ends_inside_an_entry_names_nothing() -> None:
    where = locate(PLAIN[-TAIL:], len(PLAIN))
    assert where is not None
    names = Names(WANTED)
    names.feed(PLAIN[where[0]:where[1] - 1])
    assert not names.found()
