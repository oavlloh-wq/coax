"""Unit tests — run with ``python -m pytest`` or ``python tests/test_coax.py``."""

from coax import coerce


def test_string_to_integer():
    r = coerce({"type": "integer"}, "5")
    assert r.value == 5 and r.ok and r.changed


def test_float_string_to_integer_only_when_whole():
    assert coerce({"type": "integer"}, "5.0").value == 5
    assert not coerce({"type": "integer"}, "5.5").ok


def test_string_to_boolean_words():
    for token in ("yes", "TRUE", " on ", "1"):
        assert coerce({"type": "boolean"}, token).value is True
    for token in ("no", "false", "off", "0"):
        assert coerce({"type": "boolean"}, token).value is False


def test_bool_is_not_an_integer():
    # True must not be silently accepted as integer 1.
    r = coerce({"type": "integer"}, True)
    assert not r.ok


def test_scalar_wrapped_into_array():
    r = coerce({"type": "array", "items": {"type": "string"}}, "x")
    assert r.value == ["x"] and r.changed


def test_json_string_to_array_with_item_coercion():
    r = coerce({"type": "array", "items": {"type": "integer"}}, "[\"1\", \"2\"]")
    assert r.value == [1, 2]


def test_json_string_to_object():
    schema = {"type": "object", "properties": {"n": {"type": "integer"}}}
    r = coerce(schema, '{"n": "7"}')
    assert r.value == {"n": 7}


def test_enum_case_insensitive():
    r = coerce({"type": "string", "enum": ["low", "high"]}, "HIGH")
    assert r.value == "high"


def test_enum_unknown_is_reported():
    r = coerce({"enum": ["a", "b"]}, "z")
    assert r.value == "z"  # untouched, no false data


def test_nested_recursion():
    schema = {
        "type": "object",
        "properties": {
            "items": {"type": "array", "items": {"type": "integer"}},
        },
    }
    r = coerce(schema, {"items": ["1", "2", "3"]})
    assert r.value == {"items": [1, 2, 3]}


def test_clean_payload_untouched():
    schema = {"type": "object", "properties": {"n": {"type": "integer"}}}
    r = coerce(schema, {"n": 3})
    assert r.value == {"n": 3} and not r.changed


def test_unknown_keys_preserved():
    schema = {"type": "object", "properties": {"a": {"type": "integer"}}}
    r = coerce(schema, {"a": "1", "extra": "kept"})
    assert r.value == {"a": 1, "extra": "kept"}


def test_union_type_prefers_match():
    r = coerce({"type": ["integer", "null"]}, "4")
    assert r.value == 4


def test_number_to_string():
    r = coerce({"type": "string"}, 42)
    assert r.value == "42"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed")
