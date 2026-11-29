"""The tools whose spec says they change something (`ToolSpec.reads` is not literally true), and the tests that show
each one's success result carries `changed=True` (`@pytest.mark.changes("name", ...)`), found by reading the source."""

import ast
import importlib
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
SPECS = {"ToolSpec": (3, 1), "_spec": (5, 6)}
"""The calls that make a spec, each with the position of its `reads` argument when it is not named and how many
arguments a call has at least (`code_host`'s `_spec` is not the other modules' one-argument ones)."""
SKIPPED = {"evals"}
"""Packages whose specs are stand-ins for a measurement, never offered to a person."""


def _arg(call: ast.Call, name: str, position: int) -> ast.expr | None:
    for k in call.keywords:
        if k.arg == name:
            return k.value
    return call.args[position] if len(call.args) > position else None


def _resolved(node: ast.expr, scope: dict[str, object]) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name) and isinstance(scope.get(node.id), str):
        return str(scope[node.id])
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        found = getattr(scope.get(node.value.id), node.attr, None)
        return found if isinstance(found, str) else None
    return None


def _calls(tree: ast.AST) -> list[tuple[ast.Call, set[str]]]:
    """Each spec-making call with the parameters of the functions around it."""
    found: list[tuple[ast.Call, set[str]]] = []

    def walk(node: ast.AST, params: set[str]) -> None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            params = params | {a.arg for a in (*node.args.args, *node.args.kwonlyargs)}
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) in SPECS \
                and len(node.args) + len(node.keywords) >= SPECS[getattr(node.func, "id")][1]:
            found.append((node, params))
        for child in ast.iter_child_nodes(node):
            walk(child, params)

    walk(tree, set())
    return found


def changing(source: str, scope: dict[str, object]) -> tuple[set[str], list[str]]:
    """The names of the tools `source` makes with a `reads` that is not literally true, and each spec whose name
    cannot be read from it (one given as a parameter is its callers' to name)."""
    names: set[str] = set()
    unread: list[str] = []
    for call, params in _calls(ast.parse(source)):
        reads = _arg(call, "reads", SPECS[getattr(call.func, "id")][0])
        if isinstance(reads, ast.Constant) and reads.value is True:
            continue
        name = _arg(call, "name", 0)
        if isinstance(name, ast.Name) and name.id in params:
            continue
        got = None if name is None else _resolved(name, scope)
        if got is None:
            unread.append(f"line {call.lineno}")
        else:
            names.add(got)
    return names, unread


def universe() -> tuple[set[str], list[str]]:
    """Every changing tool the app makes, and the specs whose name could not be read."""
    names: set[str] = set()
    unread: list[str] = []
    for path in sorted((APP / "ashley").rglob("*.py")):
        parts = path.relative_to(APP).with_suffix("").parts
        if parts[1] in SKIPPED:
            continue
        text = path.read_text()
        if "ToolSpec(" not in text and "_spec(" not in text:
            continue
        module = importlib.import_module(".".join(p for p in parts if p != "__init__"))
        got, bad = changing(text, vars(module))
        names |= got
        unread += [f"{'/'.join(parts)} {b}" for b in bad]
    return names, unread


def marked(source: str) -> set[str]:
    """The tool names given to `@pytest.mark.changes(...)` on a test of `source` whose body reads `.changed`."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        marks = [d for d in node.decorator_list if isinstance(d, ast.Call) and ast.unparse(d.func) == "pytest.mark.changes"]
        if marks and any(isinstance(n, ast.Attribute) and n.attr == "changed" for n in ast.walk(node)):
            names |= {a.value for m in marks for a in m.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
    return names


def proven() -> set[str]:
    names: set[str] = set()
    for path in sorted((APP / "tests").rglob("test_*.py")):
        text = path.read_text()
        if "mark.changes" in text:
            names |= marked(text)
    return names


def problems(tools: set[str], proved: set[str], held: set[str], exempt: set[str]) -> list[str]:
    """What is wrong with how `tools` are classified: each is proven by a test, held, or exempt, and nothing else."""
    out = [f"{n}: no test shows its result is changed, and it is neither held nor exempt" for n in sorted(tools - proved - held - exempt)]
    out += [f"{n}: wired and proven, so it leaves the held list" for n in sorted(held & proved)]
    out += [f"{n}: held and exempt both" for n in sorted(held & exempt)]
    out += [f"{n}: proven and exempt both" for n in sorted(exempt & proved)]
    out += [f"{n}: names no changing tool" for n in sorted((proved | held | exempt) - tools)]
    return out
