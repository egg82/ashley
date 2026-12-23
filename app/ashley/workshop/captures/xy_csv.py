"""A Keysight oscilloscope's XY-value CSV, one channel a file (Infiniium help, "Waveform Files (XY Values) (.csv)"):
`Key, value` lines, `Data,`, in version 2 a line of the columns' precisions, then a row of time and amplitude per
sample."""

from .model import Channel, Clock, Damaged, Lines, Sink, named

START = b"File Format"
KIND = b"WaveformXYValues"
_PRECISIONS = frozenset((b"double", b"float"))
_MAX_HEADER = 200


class XyCsv:
    def __init__(self, sink: Sink) -> None:
        self._sink = sink
        self._lines = Lines()
        self._header: dict[bytes, bytes] = {}
        self._begun = False
        self._rows = 0
        self._at = float("-inf")

    def feed(self, data: bytes) -> None:
        for line in self._lines.feed(data):
            self._line(line.strip())

    def finish(self) -> None:
        for line in self._lines.last():
            self._line(line.strip())
        points = self._header.get(b"Points", b"")
        if not self._begun or (points.isdigit() and int(points[:18]) > self._rows):
            raise Damaged("the file ends early")

    def _line(self, line: bytes) -> None:
        if not line:
            return
        key, _, value = (part.strip() for part in line.partition(b","))
        if not self._begun:
            self._head(key, value)
        elif self._rows or not {key, value} <= _PRECISIONS:
            self._row(key, value)

    def _head(self, key: bytes, value: bytes) -> None:
        if key == b"Data":
            unit = named(self._header.get(b"Y Units", b""))
            seconds = self._header.get(b"X Units") == b"Second"
            self._sink.begin((Channel(named(self._header.get(b"Source Name", b"")) or "Channel", "value", unit or None),),
                             Clock(1, 1) if seconds else Clock(), 0)
            self._begun = True
        elif len(self._header) >= _MAX_HEADER:
            raise Damaged("the header does not end")
        else:
            self._header[key] = value

    def _row(self, x: bytes, y: bytes) -> None:
        try:
            at, value = float(x), float(y) if y else None
        except ValueError:
            raise Damaged("a row is not two numbers") from None
        if not self._at <= at < float("inf"):
            raise Damaged("a time is not one, or goes back")
        self._sink.value(at, 0, value if value is not None and abs(value) < float("inf") else None)
        self._at = at
        self._rows += 1
        self._sink.reach(at)
