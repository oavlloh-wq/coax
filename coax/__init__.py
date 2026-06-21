"""coax — repair & coerce LLM tool-call arguments to match your JSON Schema.

LLMs frequently emit arguments that are *almost* right: ``"5"`` instead of ``5``,
``"true"`` instead of ``true``, a JSON *string* where you wanted an object, a bare
value where you wanted a one-element array, or an enum in the wrong case. Your
function then blows up — not because the model misunderstood, but because of a
type wobble.

``coax`` takes your tool's JSON Schema and the raw arguments the model produced,
and nudges the values into the shapes the schema asks for — reporting exactly
what it changed and what it could not fix.

    from coax import coerce

    schema = {
        "type": "object",
        "properties": {
            "count": {"type": "integer"},
            "enabled": {"type": "boolean"},
            "tags": {"type": "array", "items": {"type": "string"}},
        },
    }
    result = coerce(schema, {"count": "5", "enabled": "yes", "tags": "urgent"})
    result.value    # {"count": 5, "enabled": True, "tags": ["urgent"]}
    result.ok       # True
    result.changes  # human-readable list of what was coerced
"""

from .core import Change, Result, coerce

__all__ = ["coerce", "Result", "Change"]
__version__ = "0.1.0"
