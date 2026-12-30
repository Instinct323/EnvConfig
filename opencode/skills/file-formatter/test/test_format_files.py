import argparse
import importlib.util
import json
from pathlib import Path

import pytest
import yaml

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "format_files.py"
SPEC = importlib.util.spec_from_file_location("format_files", SCRIPT)
formatter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(formatter)


def check_layout(source: str, width: int, expected: str, jsonc: bool = False):
    options = argparse.Namespace(precision=6, line_width=width)
    instance = formatter.JsonFormatter(options)
    output = instance.format(source, jsonc=jsonc)
    assert output == expected
    assert json.loads(output) == json.loads(source)
    assert instance.format(output, jsonc=jsonc) == output
    return output


def test_overlong_string_stays_with_key():
    value = "x" * 100
    source = json.dumps({"x": value, "other": [1, 2]})
    expected = '{\n  "x": "' + value + '",\n  "other": [1, 2]\n}'
    output = check_layout(source, 40, expected)
    assert all(len(line) <= 40 or value in line for line in output.splitlines())


@pytest.mark.parametrize("value", ('"short"', "12345", "true", "null", "{}", "[]"))
def test_long_key_stays_with_scalar_and_empty_containers(value):
    key = "a" * 30
    source = '{"' + key + '":' + value + "}"
    check_layout(source, 12, '{\n  "' + key + '": ' + value + "\n}")


@pytest.mark.parametrize(
    ("value", "expanded"),
    (
        ("[1,2]", "[\n    1,\n    2\n  ]"),
        ('{"a":1}', '{\n    "a": 1\n  }'),
    ),
)
def test_long_key_stays_with_nonempty_container(value, expanded):
    key = "a" * 30
    source = '{"' + key + '":' + value + "}"
    check_layout(source, 12, '{\n  "' + key + '": ' + expanded + "\n}")


def test_nested_containers_expand_after_opening():
    source = '{"outer":{"items":[{"long":"abcdefghijklmnop"},[1,2]]}}'
    expected = (
        '{\n  "outer": {\n    "items": [\n      {\n'
        '        "long": "abcdefghijklmnop"\n      },\n'
        "      [1, 2]\n    ]\n  }\n}"
    )
    check_layout(source, 12, expected)


@pytest.mark.parametrize("width_offset", (-1, 0, 1))
def test_nested_compaction_counts_prefix_and_comma(width_offset):
    source = '{"x":{"a":[1,2]},"other":12345}'
    row = '  "x": {"a": [1, 2]},'
    width = len(row) + width_offset
    expected = (
        '{\n  "x": {\n    "a": [1, 2]\n  },\n  "other": 12345\n}'
        if width < len(row)
        else "{\n" + row + '\n  "other": 12345\n}'
    )
    check_layout(source, width, expected)


@pytest.mark.parametrize(
    ("source", "compact", "expanded"),
    (
        ('{"x":[1,2]}', '{"x": [1, 2]}', '{\n  "x": [\n    1,\n    2\n  ]\n}'),
        ("[1,2,3]", "[1, 2, 3]", "[\n  1,\n  2,\n  3\n]"),
    ),
)
@pytest.mark.parametrize("width_offset", (-1, 0, 1))
def test_top_level_compaction_boundary(source, compact, expanded, width_offset):
    width = len(compact) + width_offset
    expected = expanded if width < len(compact) else compact
    check_layout(source, width, expected)


def test_minimum_width_keeps_key_and_value_together():
    source = '{"x":[{},[],{"y":"z"}]}'
    expected = '{\n  "x": [\n    {},\n    [],\n    {\n      "y": "z"\n    }\n  ]\n}'
    check_layout(source, 1, expected)


@pytest.mark.parametrize("source", ('"abcdefghijk"', "123456789", "true", "null", "{}", "[]"))
def test_scalar_and_empty_roots_remain_indivisible(source):
    check_layout(source, 1, source)


def test_escaped_and_unicode_strings_preserve_tokens():
    source = r'{"中文":"a\"b\\c\u0061"}'
    expected = '{\n  "中文": ' + r'"a\"b\\c\u0061"' + "\n}"
    check_layout(source, 10, expected)


def test_comment_free_jsonc_and_final_newline():
    source = '{"long_key":"long_value"}\n'
    expected = '{\n  "long_key": "long_value"\n}\n'
    check_layout(source, 10, expected, jsonc=True)


def test_jsonc_comments_keep_existing_layout():
    source = '// header\n{"x":\n"abcdefghijklmnop", "n": 1.2300}\n'
    options = argparse.Namespace(precision=2, line_width=10)
    output = formatter.JsonFormatter(options).format(source, jsonc=True)
    assert output == source.replace("1.2300", "1.23")


@pytest.mark.parametrize(
    ("source", "width", "expected"),
    (
        ("x: [1, 2, 3]\n", 11, "x:\n- 1\n- 2\n- 3\n"),
        ("x: [1, 2, 3]\n", 12, "x: [1, 2, 3]\n"),
        ("x: [1, 2, 3]\n", 13, "x: [1, 2, 3]\n"),
        ("x: [[1, 2], [3, 4]]\n", 12, "x:\n- [1, 2]\n- [3, 4]\n"),
        ("x: [{a: 1}, {b: 2}]\n", 80, "x:\n- a: 1\n- b: 2\n"),
        ("outer: {items: [1, 2]}\n", 15, "outer:\n  items: [1, 2]\n"),
        ("x: [{}, []]\n", 80, "x: [{}, []]\n"),
        ("{}\n", 1, "{}\n"),
        ("[]\n", 1, "[]\n"),
    ),
)
def test_yaml_container_layout(source, width, expected):
    options = argparse.Namespace(precision=6, line_width=width, round_keys=False)
    instance = formatter.YamlFormatter(options)
    output = instance.format(source)
    assert output == expected
    assert yaml.safe_load(output) == yaml.safe_load(source)
    assert instance.format(output) == output


@pytest.mark.parametrize(
    ("source", "precision", "expected"),
    (
        ("x: [1.23456, -1.23456]\n", 2, "x: [1.23, -1.23]\n"),
        ("x: [1.25, 1.75]\n", 1, "x: [1.2, 1.8]\n"),
        ("x: [1.0, -0.0001, 42]\n", 2, "x: [1, 0, 42]\n"),
        ("x: [1.5, 2.5]\n", 0, "x: [2, 2]\n"),
    ),
)
def test_yaml_numeric_precision(source, precision, expected):
    options = argparse.Namespace(precision=precision, line_width=80, round_keys=False)
    instance = formatter.YamlFormatter(options)
    output = instance.format(source)
    assert output == expected
    assert yaml.safe_load(output) == yaml.safe_load(expected)
    assert instance.format(output) == output


@pytest.mark.parametrize(
    ("round_keys", "expected"),
    (
        (False, "1.2345: 2.35\n"),
        (True, "1.23: 2.35\n"),
    ),
)
def test_yaml_float_keys_round_only_when_requested(round_keys, expected):
    options = argparse.Namespace(precision=2, line_width=80, round_keys=round_keys)
    instance = formatter.YamlFormatter(options)
    output = instance.format("1.2345: 2.3456\n")
    assert output == expected
    assert yaml.safe_load(output) == yaml.safe_load(expected)
    assert instance.format(output) == output


@pytest.mark.parametrize("value", ("x" * 100, "long words " * 10 + "end", "中文" * 50))
def test_yaml_long_strings_remain_indivisible(value):
    source = "text: " + value + "\nitems: [1, 2]\n"
    options = argparse.Namespace(precision=6, line_width=15, round_keys=False)
    instance = formatter.YamlFormatter(options)
    output = instance.format(source)
    assert output == source
    assert yaml.safe_load(output) == yaml.safe_load(source)
    assert instance.format(output) == output
    assert all(len(line) <= 15 or value in line for line in output.splitlines())
