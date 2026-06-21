"""Offline demo + smoke test. No API key, no network.

Run with ``python -m coax --selftest``.
"""

from __future__ import annotations

from .core import coerce

# A realistic-ish tool schema for "create a calendar event".
SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "duration_minutes": {"type": "integer"},
        "all_day": {"type": "boolean"},
        "priority": {"type": "string", "enum": ["low", "medium", "high"]},
        "attendees": {"type": "array", "items": {"type": "string"}},
        "reminder_minutes": {"type": "number"},
        "metadata": {
            "type": "object",
            "properties": {"room": {"type": "string"}, "floor": {"type": "integer"}},
        },
    },
}

# What an LLM actually emitted — every value is *almost* right.
MESSY_ARGS = {
    "title": "Standup",
    "duration_minutes": "30",            # string -> integer
    "all_day": "no",                     # word -> boolean
    "priority": "HIGH",                   # wrong-case enum -> "high"
    "attendees": "alice@x.com",          # scalar -> array
    "reminder_minutes": "5.0",           # string -> number
    "metadata": '{"room": "A1", "floor": "3"}',  # JSON string -> object, then "3" -> 3
}

EXPECTED = {
    "title": "Standup",
    "duration_minutes": 30,
    "all_day": False,
    "priority": "high",
    "attendees": ["alice@x.com"],
    "reminder_minutes": 5.0,
    "metadata": {"room": "A1", "floor": 3},
}


def run() -> int:
    print("coax — repairing a messy LLM tool-call\n")
    print("the model emitted:")
    for k, v in MESSY_ARGS.items():
        print(f"  {k} = {v!r}")

    result = coerce(SCHEMA, MESSY_ARGS)

    print("\ncoax repaired it to:")
    for k, v in result.value.items():
        print(f"  {k} = {v!r}")

    print(f"\n{len(result.changes)} coercion(s):")
    for c in result.changes:
        print(f"  • {c}")

    ok = result.value == EXPECTED and result.ok
    _assert(ok, "repaired value matches expectation")

    # An unfixable case must be reported, not silently mangled.
    bad = coerce({"type": "integer"}, "not-a-number")
    _assert(not bad.ok, "garbage integer is reported as unfixable")
    _assert(bad.value == "not-a-number", "unfixable value is left untouched")

    # A clean payload must pass through with zero changes.
    clean = coerce(SCHEMA, EXPECTED)
    _assert(clean.value == EXPECTED, "clean payload is unchanged")
    _assert(not clean.changes, "clean payload yields no coercions")

    print("\nALL CHECKS PASSED ✓")
    return 0


def _assert(cond: bool, label: str) -> None:
    status = "ok" if cond else "FAIL"
    print(f"  [{status}] {label}")
    if not cond:
        raise SystemExit(f"selftest failed: {label}")


if __name__ == "__main__":
    raise SystemExit(run())
