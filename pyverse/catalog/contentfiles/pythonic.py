"""Is this editorial code idiomatic Python? A small, deterministic AST linter.

The editorial page shows code to people who are *learning* Python, so the code
it shows models the habits they should pick up. This module flags the handful
of non-idiomatic patterns that account for nearly all of the "Python written
with a C accent" seen in interview solutions, and nothing else: it is not a
style checker (ruff does that) and it never judges algorithms.

Rules (each is a Smell with a stable ``rule`` id):

* PY001  ``for i in range(len(xs))`` whose body only *reads* ``xs[i]``: iterate
         the sequence, or use ``enumerate`` when the index is needed.
* PY002  ``== None`` / ``== True`` / ``!= False``: use ``is`` or truthiness.
* PY003  ``len(xs) == 0`` / ``len(xs) > 0`` / ``if len(xs):``: use truthiness.
* PY004  ``for k in d.keys()`` / ``k in d.keys()``: a dict already iterates and
         tests membership by key.
* PY005  Binding a builtin name (``sum``, ``list``, ``max`` ...).
* PY006  Three-line swap through a temporary: ``a, b = b, a``.
* PY007  ``if k in d: d[k] += 1 else: d[k] = 1``: ``Counter``, ``defaultdict`` or
         ``dict.get``.
* PY008  A loop whose only job is to append to a fresh list: a comprehension.
* PY009  ``if c: return True`` / ``else: return False``: return the condition.
* PY010  ``type(x) == T``: use ``isinstance``.
* PY011  A mutable default argument.
* PY012  camelCase function or variable names.
* PY013  ``range(0, n)``: the ``0`` is the default.

``smells_in`` returns findings for one snippet; it never raises on valid Python
and returns a single ``PY000`` smell for code that does not parse.

``unknown_names_in_notes`` backs the other half of the focus: a Pythonic note
is only worth showing if the code it describes really contains what it names.
"""

from __future__ import annotations

import ast
import builtins
import html
import re
from dataclasses import dataclass

_SHADOWABLE = frozenset(
    {
        "abs", "all", "any", "bin", "bool", "bytes", "callable", "chr", "dict",
        "dir", "divmod", "enumerate", "filter", "float", "format", "frozenset",
        "hash", "hex", "id", "input", "int", "iter", "len", "list", "map", "max",
        "min", "next", "object", "oct", "open", "ord", "pow", "print", "range",
        "reversed", "round", "set", "slice", "sorted", "str", "sum", "tuple",
        "type", "vars", "zip",
    },
)  # fmt: skip
assert set(dir(builtins)) >= _SHADOWABLE

_CAMEL = re.compile(r"[a-z][A-Z]")


@dataclass(frozen=True)
class Smell:
    rule: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"line {self.line}: {self.rule} {self.message}"


def _is_name(node: ast.AST | None, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def _is_call_to(node: ast.AST | None, name: str) -> bool:
    return isinstance(node, ast.Call) and _is_name(node.func, name)


def _is_const(node: ast.AST | None, value: object) -> bool:
    """``node`` is the literal ``value`` (``0`` is not ``False``)."""
    return (
        isinstance(node, ast.Constant)
        and type(node.value) is type(value)
        and node.value == value
    )


def _is_singleton(node: ast.AST | None) -> bool:
    """``None``, ``True`` or ``False`` written as a literal."""
    return isinstance(node, ast.Constant) and (
        node.value is None or isinstance(node.value, bool)
    )


def _range_len_target(loop: ast.For) -> str | None:
    """``for i in range(len(xs))`` -> ``"xs"``, else None."""
    it = loop.iter
    if not (
        _is_call_to(it, "range")
        and len(it.args) == 1
        and _is_call_to(it.args[0], "len")
        and len(it.args[0].args) == 1
        and isinstance(it.args[0].args[0], ast.Name)
        and isinstance(loop.target, ast.Name)
    ):
        return None
    return it.args[0].args[0].id


def _reads_seq_by_index(loop: ast.For, seq: str, index: str) -> bool:
    """True if ``seq[index]`` is read in the body and ``seq`` is never written."""
    read = False
    for node in ast.walk(loop):
        if (
            isinstance(node, ast.Subscript)
            and _is_name(node.value, seq)
            and _is_name(node.slice, index)
        ):
            if isinstance(node.ctx, ast.Load):
                read = True
            else:  # seq[index] = ... / del seq[index]: the index is load-bearing
                return False
        elif (
            isinstance(node, ast.Subscript)
            and _is_name(node.value, seq)
            and not isinstance(node.ctx, ast.Load)
        ):  # seq[other] = ...: writing through some index, so keep indexing
            return False
        # ``seq.append`` / ``seq.pop``... mutate while looping: leave alone.
        if (
            isinstance(node, ast.Attribute)
            and _is_name(node.value, seq)
            and node.attr in {"append", "pop", "insert", "remove", "extend", "clear"}
        ):
            return False
    return read


def _fresh_lists(func: ast.AST) -> set[str]:
    """Names bound to a literal ``[]`` somewhere in ``func``."""
    names: set[str] = set()
    for node in ast.walk(func):
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.List)
            and not node.value.elts
        ):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


def _append_target(stmt: ast.stmt) -> str | None:
    """``name.append(expr)`` as a statement -> ``name``."""
    if (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Call)
        and isinstance(stmt.value.func, ast.Attribute)
        and stmt.value.func.attr == "append"
        and isinstance(stmt.value.func.value, ast.Name)
    ):
        return stmt.value.func.value.id
    return None


def _only_appends(loop: ast.For, fresh: set[str]) -> bool:
    body = loop.body
    if len(body) == 1 and isinstance(body[0], ast.If) and not body[0].orelse:
        body = body[0].body
    if len(body) != 1 or loop.orelse:
        return False
    target = _append_target(body[0])
    return target is not None and target in fresh


def _is_len_zero_test(node: ast.Compare) -> bool:
    if len(node.ops) != 1 or not _is_call_to(node.left, "len"):
        return False
    op, right = node.ops[0], node.comparators[0]
    if _is_const(right, 0):
        return isinstance(op, ast.Eq | ast.NotEq | ast.Gt)
    return _is_const(right, 1) and isinstance(op, ast.Lt | ast.GtE)


def _returns_bool(stmts: list[ast.stmt]) -> bool | None:
    if len(stmts) == 1 and isinstance(stmts[0], ast.Return):
        value = stmts[0].value
        if isinstance(value, ast.Constant) and isinstance(value.value, bool):
            return value.value
    return None


def _is_temp_swap(a: ast.stmt, b: ast.stmt, c: ast.stmt) -> bool:
    if not all(isinstance(s, ast.Assign) and len(s.targets) == 1 for s in (a, b, c)):
        return False
    text = ast.unparse  # ignores Load/Store context, which `ast.dump` includes
    return (
        isinstance(a.targets[0], ast.Name)
        and text(a.value) == text(b.targets[0])
        and text(b.value) == text(c.targets[0])
        and text(c.value) == text(a.targets[0])
    )


def _stmt_lists(node: ast.AST):
    for attr in ("body", "orelse", "finalbody"):
        stmts = getattr(node, attr, None)
        if isinstance(stmts, list) and stmts and isinstance(stmts[0], ast.stmt):
            yield stmts


def _manual_count(node: ast.If) -> bool:
    test = node.test
    if not (
        isinstance(test, ast.Compare)
        and len(test.ops) == 1
        and isinstance(test.ops[0], ast.In | ast.NotIn)
        and node.orelse
        and len(node.body) == 1
        and len(node.orelse) == 1
    ):
        return False
    return any(isinstance(s, ast.AugAssign) for s in (*node.body, *node.orelse))


def _is_keys_call(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "keys"
        and not node.args
    )


_RANGE_WITH_START = 2  # range(start, stop)


class _Finder(ast.NodeVisitor):
    """Walks one snippet and collects Smells; one ``visit_*`` per construct."""

    def __init__(self) -> None:
        self.found: list[Smell] = []
        self._fresh: set[str] = set()

    def add(self, rule: str, node: ast.AST, message: str) -> None:
        self.found.append(Smell(rule, getattr(node, "lineno", 1), message))

    def _bound(self, name: str, node: ast.AST) -> None:
        if name in _SHADOWABLE:
            self.add("PY005", node, f"`{name}` shadows the builtin; pick another name")
        if _CAMEL.search(name):
            self.add("PY012", node, f"`{name}` is camelCase; use snake_case")

    # -- scopes and names
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._bound(node.name, node)
        for arg in (*node.args.args, *node.args.kwonlyargs):
            self._bound(arg.arg, arg)
        for default in (*node.args.defaults, *node.args.kw_defaults):
            if isinstance(default, ast.List | ast.Dict | ast.Set):
                self.add("PY011", default, "mutable default argument is shared")
        outer, self._fresh = self._fresh, _fresh_lists(node)
        self.generic_visit(node)
        self._fresh = outer

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Store):
            self._bound(node.id, node)

    # -- loops
    def visit_For(self, node: ast.For) -> None:
        seq = _range_len_target(node)
        if seq and _reads_seq_by_index(node, seq, node.target.id):
            self.add(
                "PY001",
                node,
                f"iterate `{seq}` directly, or `enumerate({seq})` for the index",
            )
        if _is_keys_call(node.iter):
            self.add("PY004", node, "iterate the dict itself, not `.keys()`")
        if _only_appends(node, self._fresh):
            self.add("PY008", node, "a loop that only appends: use a comprehension")
        self.generic_visit(node)

    # -- tests and comparisons
    def visit_Compare(self, node: ast.Compare) -> None:
        for op, right in zip(node.ops, node.comparators, strict=True):
            if isinstance(op, ast.Eq | ast.NotEq) and _is_singleton(right):
                self.add(
                    "PY002",
                    node,
                    "compare to None with `is`; test bools directly",
                )
            if isinstance(op, ast.In | ast.NotIn) and _is_keys_call(right):
                self.add("PY004", node, "`in d` already tests keys; drop `.keys()`")
        if _is_len_zero_test(node):
            self.add("PY003", node, "test emptiness by truthiness, not `len(...)`")
        if _is_call_to(node.left, "type"):
            self.add("PY010", node, "use `isinstance(x, T)`, not `type(x) == T`")
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        if _is_call_to(node.test, "len"):
            self.add("PY003", node, "test emptiness by truthiness, not `len(...)`")
        if node.orelse and {_returns_bool(node.body), _returns_bool(node.orelse)} == {
            True,
            False,
        }:
            self.add("PY009", node, "return the condition itself")
        if _manual_count(node):
            self.add("PY007", node, "use `Counter`, `defaultdict` or `dict.get`")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if (
            _is_name(node.func, "range")
            and len(node.args) == _RANGE_WITH_START
            and _is_const(node.args[0], 0)
        ):
            self.add("PY013", node, "`range(0, n)` is `range(n)`")
        self.generic_visit(node)

    # -- statement sequences
    def generic_visit(self, node: ast.AST) -> None:
        for stmts in _stmt_lists(node):
            for i in range(len(stmts) - 2):
                if _is_temp_swap(*stmts[i : i + 3]):
                    self.add("PY006", stmts[i], "swap with `a, b = b, a`")
        super().generic_visit(node)


def smells_in(code: str) -> list[Smell]:
    """Every non-idiomatic pattern in ``code``, ordered by line."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [Smell("PY000", exc.lineno or 1, f"does not parse: {exc.msg}")]
    finder = _Finder()
    finder._fresh = _fresh_lists(tree)  # noqa: SLF001  (module-level loops)
    finder.visit(tree)
    return sorted(finder.found, key=lambda smell: (smell.line, smell.rule))


_CODE_SPAN = re.compile(r"<code>(.*?)</code>", re.DOTALL)
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def unknown_names_in_notes(notes_html: str, *code: str) -> list[str]:
    """``<code>`` spans in ``notes_html`` that name something absent from ``code``.

    A span passes when its text occurs in the code verbatim (whitespace aside)
    or every identifier or keyword in it occurs in the code as a token. Pass
    every snippet the notes may refer to (plain code and its Pythonic version).
    """
    source = "\n".join(code)
    squashed = " ".join(source.split())
    tokens = set(_IDENT.findall(source))
    missing = []
    for span in _CODE_SPAN.findall(notes_html):
        text = html.unescape(span).strip()
        if " ".join(text.split()) in squashed:
            continue
        if not set(_IDENT.findall(text)) <= tokens:
            missing.append(text)
    return missing
