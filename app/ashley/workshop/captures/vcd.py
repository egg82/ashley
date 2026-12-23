"""A value change dump (IEEE 1364, "Value change dump files"): declarations (`$timescale`, `$scope`, `$var`) up to
`$enddefinitions`, then `#time` and value changes. One-bit variables are logic channels and reals are stepped values with
no unit, since the format states none; a wider vector is left out and counted."""

import re

from .model import MAX_CHANNELS, MAX_LINE, MAX_SCOPE_DEPTH, MAX_VARS, Channel, Clock, Damaged, Sink, named

_SCALE = re.compile(rb"(1|10|100)(s|ms|us|ns|ps|fs)")
_PER = {b"s": 1, b"ms": 10**3, b"us": 10**6, b"ns": 10**9, b"ps": 10**12, b"fs": 10**15}
_LEVELS = {ord("0"): "0", ord("1"): "1", ord("x"): "x", ord("X"): "x", ord("z"): "z", ord("Z"): "z"}
_DUMPS = frozenset((b"$dumpvars", b"$dumpall", b"$dumpon", b"$dumpoff", b"$end"))
STARTS = (b"$date", b"$version", b"$comment", b"$timescale", b"$scope", b"$var")
_MAX_TIME = 2**63


class Vcd:
    def __init__(self, sink: Sink) -> None:
        self._sink = sink
        self._rest = b""
        self._command: list[bytes] | None = None
        self._skipping = False
        self._scopes: list[str] = []
        self._vars: dict[bytes, tuple[str, str, bytes, bytes]] = {}
        self._clock = Clock()
        self._ids: dict[bytes, int] = {}
        self._real: frozenset[bytes] = frozenset()
        self._body = False
        self._at = 0
        self._vector: bytes | None = None

    def feed(self, data: bytes) -> None:
        data = self._rest + data
        tokens = data.split()
        self._rest = b"" if not tokens or data[-1:].isspace() else tokens.pop()
        if len(self._rest) > MAX_LINE:
            raise Damaged("a word is too long")
        self._tokens(tokens)

    def finish(self) -> None:
        self._tokens([self._rest] if self._rest else [])
        if not self._body or self._vector is not None or self._skipping:
            raise Damaged("the file ends early")

    def _tokens(self, tokens: list[bytes]) -> None:
        for n, token in enumerate(tokens):
            if self._body:
                return self._changes(tokens[n:])
            self._declare(token)

    def _declare(self, token: bytes) -> None:
        if self._command is None:
            if not token.startswith(b"$"):
                raise Damaged("a declaration was expected")
            self._command = [token]
        elif token == b"$end":
            command, self._command = self._command, None
            self._declared(command[0], command[1:])
        elif self._command[0] in (b"$timescale", b"$scope", b"$var", b"$enddefinitions"):
            if len(self._command) > 16:
                raise Damaged("a declaration is too long")
            self._command.append(token)

    def _declared(self, name: bytes, words: list[bytes]) -> None:
        if name == b"$timescale":
            scale = _SCALE.fullmatch(b"".join(words))
            if scale is None:
                raise Damaged("the timescale is not one")
            self._clock = Clock(int(scale[1]), _PER[scale[2]])
        elif name == b"$scope":
            if len(self._scopes) >= MAX_SCOPE_DEPTH:
                raise Damaged("scopes nest too deep")
            self._scopes.append(named(words[-1]) if words else "")
        elif name == b"$upscope":
            if not self._scopes:
                raise Damaged("a scope ends that never began")
            self._scopes.pop()
        elif name == b"$var":
            if len(words) < 4 or len(self._vars) >= MAX_VARS:
                raise Damaged("a variable is malformed, or there are too many")
            self._vars.setdefault(words[2], (named(words[3]), named(".".join((*self._scopes, named(words[3]))).encode()),
                                             words[0], words[1]))
        elif name == b"$enddefinitions":
            self._begin()

    def _begin(self) -> None:
        shown = [(code, v) for code, v in self._vars.items() if v[2] in (b"real", b"realtime") or v[3] == b"1"][:MAX_CHANNELS]
        short = [v[0] for _, v in shown]
        real = {code for code, v in shown if v[2] in (b"real", b"realtime")}
        self._ids = {code: n for n, (code, _) in enumerate(shown)}
        self._real = frozenset(real)
        self._sink.begin(tuple(Channel(v[0] if short.count(v[0]) == 1 else v[1], "value" if code in real else "logic",
                                       stepped=code in real) for code, v in shown),
                         self._clock, len(self._vars) - len(shown))
        self._body = True

    def _changes(self, tokens: list[bytes]) -> None:
        ids, sink = self._ids, self._sink
        for token in tokens:
            if self._skipping:
                self._skipping = token != b"$end"
            elif self._vector is not None:
                self._wide(self._vector, token)
                self._vector = None
            elif token[0] == 35:
                self._time(token)
            elif token[0] in _LEVELS:
                channel = ids.get(token[1:])
                if channel is not None and token[1:] not in self._real:
                    sink.level(self._at, channel, _LEVELS[token[0]])
                elif token[1:] not in self._vars:
                    raise Damaged("a change names no variable")
            elif token[:1] in b"bBrR":
                self._vector = token
            elif token == b"$comment":
                self._skipping = True
            elif token not in _DUMPS:
                raise Damaged("a word is not a change")

    def _time(self, token: bytes) -> None:
        if not token[1:].isdigit() or len(token) > 20 or not self._at <= int(token[1:]) < _MAX_TIME:
            raise Damaged("a time is not one, or goes back")
        self._at = int(token[1:])
        self._sink.reach(self._at)

    def _wide(self, value: bytes, code: bytes) -> None:
        if code not in self._vars:
            raise Damaged("a change names no variable")
        channel = self._ids.get(code)
        if channel is None:
            return
        if code in self._real:
            if value[:1] not in b"rR":
                raise Damaged("a real's change is not a real")
            try:
                self._sink.value(self._at, channel, float(value[1:]))
            except ValueError:
                raise Damaged("a real's change is not a number") from None
        elif len(value) == 2 and value[1] in _LEVELS:
            self._sink.level(self._at, channel, _LEVELS[value[1]])
        else:
            raise Damaged("a one-bit change is not one bit")
