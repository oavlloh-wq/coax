# coax

[![PyPI](https://img.shields.io/badge/pip-coax--args-3776AB?logo=pypi&logoColor=white)](https://github.com/oavlloh-wq/coax)
[![Python](https://img.shields.io/badge/python-3.8+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)
[![Tests](https://img.shields.io/badge/tests-passing-brightgreen.svg)](tests/)

**Repair & coerce LLM tool-call arguments to match your JSON Schema.** Zero deps, offline.

LLMs emit arguments that are *almost* right: `"5"` instead of `5`, `"yes"` instead
of `true`, a JSON **string** where you wanted an object, a bare value where you
wanted a one-element array, `"HIGH"` for an enum of `["low","medium","high"]`.
Your function then throws — not because the model misunderstood, but because of a
type wobble. `coax` nudges the values into the shapes your schema asks for and
tells you exactly what it changed.

```
$ python -m coax --selftest

coax — repairing a messy LLM tool-call

the model emitted:
  duration_minutes = '30'
  all_day = 'no'
  priority = 'HIGH'
  attendees = 'alice@x.com'
  metadata = '{"room": "A1", "floor": "3"}'

coax repaired it to:
  duration_minutes = 30
  all_day = False
  priority = 'high'
  attendees = ['alice@x.com']
  metadata = {'room': 'A1', 'floor': 3}

7 coercion(s):
  • duration_minutes: string->integer '30' -> 30
  • all_day: string->boolean 'no' -> False
  • priority: enum-case 'HIGH' -> 'high'
  • attendees: scalar->array 'alice@x.com' -> ['alice@x.com']
  • metadata: json-string->object '{"room": "A1", "floor": "3"}' -> {...}
  • metadata.floor: string->integer '3' -> 3

ALL CHECKS PASSED ✓
```

## Why

`toollint` lints your tool *schema*. `trickle` parses *partial* streaming JSON.
`coax` is the missing piece: the JSON parsed fine and the schema is valid, but the
**values have the wrong type**. That's the single most common reason a perfectly
reasonable tool-call blows up your handler. `coax` fixes the wobble and gives you
an audit trail instead of a stack trace.

## Install

```bash
pip install coax-args      # ships the `coax` module + CLI
# or just vendor it — it's a single dependency-free package
```

## Usage

```python
from coax import coerce

schema = {
    "type": "object",
    "properties": {
        "count":   {"type": "integer"},
        "enabled": {"type": "boolean"},
        "tags":    {"type": "array", "items": {"type": "string"}},
        "level":   {"type": "string", "enum": ["low", "high"]},
    },
}

result = coerce(schema, {
    "count": "5", "enabled": "yes", "tags": "urgent", "level": "HIGH",
})

result.value     # {'count': 5, 'enabled': True, 'tags': ['urgent'], 'level': 'high'}
result.ok        # True  — nothing was left unfixable
result.changed   # True  — at least one value was coerced
for c in result.changes:
    print(c)     # count: string->integer '5' -> 5
```

Drop it right before you dispatch a tool call:

```python
args = coerce(tool_schema, llm_tool_call.input).value
handler(**args)
```

### CLI

```bash
# inline
python -m coax --schema-json '{"type":"object","properties":{"n":{"type":"integer"}}}' \
               --args '{"n":"7"}'

# from files / stdin
python -m coax --schema tool.json --args '{"n":"7"}'
echo '{"n":"7"}' | python -m coax --schema tool.json --quiet
```

Exit code is `0` when everything is satisfiable, `1` when something is unfixable.

## What it coerces

| from | to | when the schema asks for |
|---|---|---|
| `"5"`, `"5.0"` | `5` | `integer` |
| `"3.14"` | `3.14` | `number` |
| `"yes"` / `"no"` / `"on"` / `"1"` … | `True` / `False` | `boolean` |
| `42`, `True` | `"42"`, `"true"` | `string` |
| `"alice"` | `["alice"]` | `array` (scalar → 1-element list) |
| `'["a","b"]'` | `["a","b"]` | `array` (stringified JSON) |
| `'{"k":1}'` | `{"k": 1}` | `object` (stringified JSON) |
| `"HIGH"`, `" high "` | `"high"` | `enum` (case / whitespace) |

Coercion is **recursive** — nested objects and array items are handled too.

## What it will *not* do

- **Invent data.** If a value can't be coerced (`"banana"` → `integer`), it's left
  untouched and reported in `result.errors`; `result.ok` is `False`.
- **Confuse booleans with ints.** `True` is never accepted as integer `1` (and a
  schema-`boolean` only accepts the literal `0`/`1`, never arbitrary numbers).
- **Drop your keys.** Unknown properties pass through unchanged.
- **Truncate.** `"5.5"` → `integer` fails rather than rounding to `5`.

Conservative by design: it only changes a value when the intent is unambiguous.

## Test

```bash
python -m coax --selftest      # offline demo + asserts
python tests/test_coax.py      # unit tests (no pytest needed)
```

## License

MIT © Roland Nguyen
