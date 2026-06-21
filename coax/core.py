"""The coercion engine.

The design goal is *conservative repair*: only change a value when the intent is
unambiguous given the schema. Never invent data, never drop a key silently, and
always record what happened so a human (or a test) can audit it.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Change:
    """One coercion that was applied, located by a JSON-pointer-ish path."""

    path: str
    kind: str
    before: Any
    after: Any

    def __str__(self) -> str:
        loc = self.path or "<root>"
        return f"{loc}: {self.kind} {self.before!r} -> {self.after!r}"


@dataclass
class Result:
    """Outcome of a :func:`coerce` call."""

    value: Any
    changes: list[Change] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when nothing was left unfixable (coercions are still fine)."""
        return not self.errors

    @property
    def changed(self) -> bool:
        return bool(self.changes)

    def __bool__(self) -> bool:  # truthy == usable
        return self.ok


# Tokens we accept as booleans, lowered + stripped.
_TRUE = {"true", "t", "yes", "y", "on", "1"}
_FALSE = {"false", "f", "no", "n", "off", "0"}


def coerce(schema: dict, arguments: Any) -> Result:
    """Coerce ``arguments`` to satisfy ``schema``.

    ``schema`` is a (subset of) JSON Schema as used by tool/function definitions.
    Returns a :class:`Result`; inspect ``.value`` for the repaired arguments and
    ``.ok`` to see whether everything that needed fixing could be fixed.
    """
    ctx = _Ctx()
    value = _coerce(schema or {}, arguments, "", ctx)
    return Result(value=value, changes=ctx.changes, errors=ctx.errors)


class _Ctx:
    def __init__(self) -> None:
        self.changes: list[Change] = []
        self.errors: list[str] = []

    def record(self, path: str, kind: str, before: Any, after: Any) -> None:
        self.changes.append(Change(path, kind, before, after))

    def fail(self, path: str, msg: str) -> None:
        loc = path or "<root>"
        self.errors.append(f"{loc}: {msg}")


def _types(schema: dict) -> list[str]:
    t = schema.get("type")
    if t is None:
        return []
    return [t] if isinstance(t, str) else list(t)


def _coerce(schema: dict, value: Any, path: str, ctx: _Ctx) -> Any:
    # Resolve a couple of common combinators just enough to be useful offline.
    if "enum" in schema:
        value = _coerce_enum(schema["enum"], value, path, ctx)
        # fall through so an enum that's also typed still gets type handling

    types = _types(schema)
    if not types:
        # No type constraint: still recurse into known structure if present.
        if "properties" in schema and isinstance(value, dict):
            return _coerce_object(schema, value, path, ctx)
        if "items" in schema and isinstance(value, list):
            return _coerce_array(schema, value, path, ctx)
        return value

    # If the value already satisfies one of the allowed types, prefer the
    # structural recursion for object/array, otherwise leave it be.
    for t in types:
        if _matches(t, value):
            if t == "object":
                return _coerce_object(schema, value, path, ctx)
            if t == "array":
                return _coerce_array(schema, value, path, ctx)
            return value

    # Value does not match any allowed type — try to coerce to the first type
    # we know how to produce.
    for t in types:
        ok, new = _try_coerce_to(t, schema, value, path, ctx)
        if ok:
            return new

    ctx.fail(path, f"cannot coerce {value!r} to {types}")
    return value


def _matches(t: str, value: Any) -> bool:
    if t == "string":
        return isinstance(value, str)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "boolean":
        return isinstance(value, bool)
    if t == "object":
        return isinstance(value, dict)
    if t == "array":
        return isinstance(value, list)
    if t == "null":
        return value is None
    return False


def _try_coerce_to(
    t: str, schema: dict, value: Any, path: str, ctx: _Ctx
) -> tuple[bool, Any]:
    if t == "integer":
        return _to_integer(value, path, ctx)
    if t == "number":
        return _to_number(value, path, ctx)
    if t == "boolean":
        return _to_boolean(value, path, ctx)
    if t == "string":
        return _to_string(value, path, ctx)
    if t == "array":
        return _to_array(schema, value, path, ctx)
    if t == "object":
        return _to_object(schema, value, path, ctx)
    if t == "null":
        return _to_null(value, path, ctx)
    return False, value


def _to_integer(value: Any, path: str, ctx: _Ctx) -> tuple[bool, Any]:
    if isinstance(value, bool):
        return False, value
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            new = int(value)
            ctx.record(path, "number->integer", value, new)
            return True, new
        return False, value
    if isinstance(value, str):
        s = value.strip()
        try:
            new = int(s)
        except ValueError:
            try:
                f = float(s)
            except ValueError:
                return False, value
            if f.is_integer():
                new = int(f)
            else:
                return False, value
        ctx.record(path, "string->integer", value, new)
        return True, new
    return False, value


def _to_number(value: Any, path: str, ctx: _Ctx) -> tuple[bool, Any]:
    if isinstance(value, bool):
        return False, value
    if isinstance(value, int):
        return True, value
    if isinstance(value, str):
        s = value.strip()
        try:
            new = float(s)
        except ValueError:
            return False, value
        ctx.record(path, "string->number", value, new)
        return True, new
    return False, value


def _to_boolean(value: Any, path: str, ctx: _Ctx) -> tuple[bool, Any]:
    if isinstance(value, str):
        s = value.strip().lower()
        if s in _TRUE:
            ctx.record(path, "string->boolean", value, True)
            return True, True
        if s in _FALSE:
            ctx.record(path, "string->boolean", value, False)
            return True, False
        return False, value
    if isinstance(value, (int, float)) and value in (0, 1):
        new = bool(value)
        ctx.record(path, "number->boolean", value, new)
        return True, new
    return False, value


def _to_string(value: Any, path: str, ctx: _Ctx) -> tuple[bool, Any]:
    if isinstance(value, bool):
        new = "true" if value else "false"
        ctx.record(path, "boolean->string", value, new)
        return True, new
    if isinstance(value, (int, float)):
        new = repr(value) if isinstance(value, float) else str(value)
        ctx.record(path, "number->string", value, new)
        return True, new
    if value is None:
        return False, value
    return False, value


def _to_array(schema: dict, value: Any, path: str, ctx: _Ctx) -> tuple[bool, Any]:
    # A stringified JSON array?
    if isinstance(value, str):
        parsed = _try_json(value)
        if isinstance(parsed, list):
            ctx.record(path, "json-string->array", value, parsed)
            return True, _coerce_array(schema, parsed, path, ctx)
    # Otherwise wrap a single scalar/object into a one-element array.
    if not isinstance(value, list):
        wrapped = [value]
        ctx.record(path, "scalar->array", value, wrapped)
        return True, _coerce_array(schema, wrapped, path, ctx)
    return True, _coerce_array(schema, value, path, ctx)


def _to_object(schema: dict, value: Any, path: str, ctx: _Ctx) -> tuple[bool, Any]:
    if isinstance(value, str):
        parsed = _try_json(value)
        if isinstance(parsed, dict):
            ctx.record(path, "json-string->object", value, parsed)
            return True, _coerce_object(schema, parsed, path, ctx)
    return False, value


def _to_null(value: Any, path: str, ctx: _Ctx) -> tuple[bool, Any]:
    if isinstance(value, str) and value.strip().lower() in ("", "null", "none"):
        ctx.record(path, "string->null", value, None)
        return True, None
    return False, value


def _coerce_object(schema: dict, value: dict, path: str, ctx: _Ctx) -> dict:
    props = schema.get("properties", {})
    out: dict = {}
    for key, child in value.items():
        cp = f"{path}.{key}" if path else key
        if key in props:
            out[key] = _coerce(props[key], child, cp, ctx)
        else:
            out[key] = child
    return out


def _coerce_array(schema: dict, value: list, path: str, ctx: _Ctx) -> list:
    items = schema.get("items")
    if not isinstance(items, dict):
        return value
    return [_coerce(items, v, f"{path}[{i}]", ctx) for i, v in enumerate(value)]


def _coerce_enum(choices: list, value: Any, path: str, ctx: _Ctx) -> Any:
    if value in choices:
        return value
    if isinstance(value, str):
        norm = value.strip()
        # exact-after-strip
        if norm in choices:
            ctx.record(path, "enum-trim", value, norm)
            return norm
        # case-insensitive match against string choices
        low = norm.lower()
        for c in choices:
            if isinstance(c, str) and c.lower() == low:
                ctx.record(path, "enum-case", value, c)
                return c
    return value


def _try_json(s: str) -> Any:
    try:
        return json.loads(s)
    except (ValueError, TypeError):
        return None
