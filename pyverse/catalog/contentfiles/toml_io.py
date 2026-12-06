"""A small deterministic TOML writer (``tomllib`` only reads).

Supports what the content schema needs: tables of strings, ints, bools, arrays
of those, and arrays of tables. Output is stable (key order is the order given)
so ``export, import, export`` is byte-identical.
"""

from __future__ import annotations

import re
from typing import Any

_SPACE, _DEL = 0x20, 0x7F
_BARE = re.compile(r"^[A-Za-z0-9_-]+$")
_PLAIN_ML = re.compile(r"^[^\x00-\x08\x0b-\x1f\x7f]*$")  # tab and \n allowed
_ESC = {"\\": "\\\\", '"': '\\"', "\b": "\\b", "\t": "\\t", "\n": "\\n"}
_ESC |= {"\f": "\\f", "\r": "\\r"}


def _key(key: str) -> str:
    return key if _BARE.match(key) else _basic(key)


def _basic(text: str) -> str:
    out = []
    for ch in text:
        if ch in _ESC:
            out.append(_ESC[ch])
        elif ord(ch) < _SPACE or ord(ch) == _DEL:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def _string(text: str, *, multiline_ok: bool = True) -> str:
    literal_ok = (
        multiline_ok
        and "\n" in text
        and _PLAIN_ML.match(text)
        and "'''" not in text
        and not text.endswith("'")
    )
    if literal_ok:
        # A newline right after the opening delimiter is trimmed by the parser.
        return "'''\n" + text + "'''"
    return _basic(text)


def _scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _string(value)
    msg = f"cannot write {type(value).__name__} as a TOML value"
    raise TypeError(msg)


def _inline_array(values: list | tuple) -> str:
    return (
        "["
        + ", ".join(
            _string(v, multiline_ok=False) if isinstance(v, str) else _scalar(v)
            for v in values
        )
        + "]"
    )


def _is_table_list(value: Any) -> bool:
    return (
        isinstance(value, (list, tuple))
        and bool(value)
        and all(isinstance(v, dict) for v in value)
    )


def dumps(data: dict[str, Any]) -> str:
    """Scalars and scalar arrays first, then ``[[name]]`` tables, in given order."""
    lines: list[str] = []
    _write_table(lines, data, prefix="")
    return "\n".join(lines).rstrip("\n") + "\n"


def _write_table(lines: list[str], table: dict[str, Any], prefix: str) -> None:
    nested = []
    for key, value in table.items():
        if _is_table_list(value):
            nested.append((key, value))
        elif isinstance(value, (list, tuple)):
            lines.append(f"{_key(key)} = {_inline_array(value)}")
        elif isinstance(value, dict):
            msg = f"plain sub-table {key!r} is not supported; use an array of tables"
            raise TypeError(msg)
        else:
            lines.append(f"{_key(key)} = {_scalar(value)}")
    for key, items in nested:
        name = f"{prefix}.{_key(key)}" if prefix else _key(key)
        for item in items:
            lines.append("")
            lines.append(f"[[{name}]]")
            _write_table(lines, item, name)
