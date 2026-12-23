"""The names a zip holds, read from its central directory a chunk at a time, so neither the archive nor its directory is
ever held whole. `locate` finds the directory from the archive's last bytes; `Names` walks it. Pure."""

import struct

_END = b"PK\x05\x06"
_END_SIZE = 22
_END64 = b"PK\x06\x06"
_END64_SIZE = 56
_LOCATOR64 = b"PK\x06\x07"
_LOCATOR64_SIZE = 20
_COMMENT_MAX = 65536
_ENTRY = b"PK\x01\x02"
_ENTRY_SIZE = 46

TAIL = _COMMENT_MAX + _END_SIZE + _LOCATOR64_SIZE + _END64_SIZE
"""How many of an archive's last bytes `locate` needs."""


def locate(tail: bytes, size: int) -> tuple[int, int] | None:
    """Where the directory of an archive of `size` bytes is, as offsets (from, up to), given its last `TAIL` bytes (all of
    them when it is shorter); None when it is no zip. Bytes in front of the archive are allowed for."""
    at = tail.rfind(_END, max(0, len(tail) - _COMMENT_MAX - _END_SIZE))
    if at < 0 or len(tail) - at < _END_SIZE:
        return None
    length = int(struct.unpack_from("<L", tail, at + 12)[0])
    end = at
    record = at - _LOCATOR64_SIZE - _END64_SIZE
    if record >= 0 and tail.startswith(_LOCATOR64, at - _LOCATOR64_SIZE) and tail.startswith(_END64, record):
        length = int(struct.unpack_from("<Q", tail, record + 40)[0])
        end = record
    stop = size - len(tail) + end
    return (stop - length, stop) if length <= stop else None


class Names:
    """Whether a directory, fed in order, names `member`."""

    def __init__(self, member: str) -> None:
        self._member = member.encode()
        self._rest = bytearray()
        self._skip = 0
        self._sound = True
        self._found = False

    def feed(self, chunk: bytes) -> None:
        if not self._sound:
            return
        self._rest += chunk
        at = 0
        while True:
            passed = min(self._skip, len(self._rest) - at)
            at += passed
            self._skip -= passed
            if self._skip or len(self._rest) - at < _ENTRY_SIZE:
                break
            if not self._rest.startswith(_ENTRY, at):
                self._sound = False
                break
            name, extra, comment = struct.unpack_from("<HHH", self._rest, at + 28)
            if len(self._rest) - at < _ENTRY_SIZE + name:
                break
            at += _ENTRY_SIZE
            self._found = self._found or bytes(self._rest[at:at + name]).split(b"\0")[0] == self._member
            at += name
            self._skip = extra + comment
        del self._rest[:at]

    def found(self) -> bool:
        """True when every entry fed was whole and sound and one is `member`."""
        return self._sound and self._found and not self._rest and not self._skip
