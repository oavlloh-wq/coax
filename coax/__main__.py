"""Command-line entry point.

    python -m coax --schema tool.json --args '{"count": "5"}'
    python -m coax --selftest
    echo '{"count":"5"}' | python -m coax --schema tool.json
"""

from __future__ import annotations

import argparse
import json
import sys

from .core import coerce


def _load(text: str) -> object:
    return json.loads(text)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="coax",
        description="Repair & coerce LLM tool-call arguments to match a JSON Schema.",
    )
    p.add_argument("--schema", help="path to a JSON Schema file")
    p.add_argument("--schema-json", help="JSON Schema as an inline string")
    p.add_argument("--args", help="arguments as an inline JSON string")
    p.add_argument("--selftest", action="store_true", help="run the offline demo")
    p.add_argument("--quiet", action="store_true", help="print only the coerced JSON")
    args = p.parse_args(argv)

    if args.selftest:
        from .selftest import run

        return run()

    if args.schema:
        with open(args.schema, encoding="utf-8") as fh:
            schema = _load(fh.read())
    elif args.schema_json:
        schema = _load(args.schema_json)
    else:
        p.error("one of --schema / --schema-json / --selftest is required")
        return 2  # unreachable

    raw = args.args if args.args is not None else sys.stdin.read()
    if not raw.strip():
        p.error("no arguments given (use --args or pipe JSON on stdin)")
        return 2
    arguments = _load(raw)

    result = coerce(schema, arguments)

    if args.quiet:
        print(json.dumps(result.value))
        return 0 if result.ok else 1

    print(json.dumps(result.value, indent=2))
    if result.changes:
        print("\nchanges:", file=sys.stderr)
        for c in result.changes:
            print(f"  • {c}", file=sys.stderr)
    if result.errors:
        print("\nunfixable:", file=sys.stderr)
        for e in result.errors:
            print(f"  ✗ {e}", file=sys.stderr)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
