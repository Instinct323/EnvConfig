import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_conventions.py"
SPEC = importlib.util.spec_from_file_location("check_conventions", SCRIPT)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("def f(value: str | None = None): pass", [(1, "PC004")]),
        ("def f(value: str | None = None, /): pass", [(1, "PC004")]),
        ("def f(first, value: str | None = None): pass", [(1, "PC004")]),
        ("def f(*, value: str | None = None): pass", [(1, "PC002"), (1, "PC004")]),
        ("async def f(value: str | None = None): pass", [(1, "PC004")]),
        ("value: str | None = None", [(1, "PC004")]),
        ("class C:\n    value: str | None = None", [(2, "PC004")]),
        ("@dataclass\nclass C:\n    value: str | None = None", [(3, "PC004")]),
        ("def f(self):\n    self.value: str | None = None", [(2, "PC004")]),
        ("def f():\n    value: str | None = None", [(2, "PC004")]),
        ("value: str | int | None = None", [(1, "PC004")]),
        ("value: None | (str | int) = None", [(1, "PC004")]),
        ("value: (str | None) | (int | None) = None", [(1, "PC004")]),
        ("def f(value: str | None | int | None = None): pass", [(1, "PC004")]),
        ("from __future__ import annotations\nvalue: str | None = None", [(2, "PC004")]),
        ("a: str | None = None; b: int | None = None", [(1, "PC004"), (1, "PC004")]),
        (
            "def f(value: str | None = None):\n    local: str | None = None",
            [(1, "PC004"), (2, "PC004")],
        ),
    ],
)
def test_none_defaults(source, expected):
    actual = [(line, rule) for line, rule, _ in CHECKER.check_source(source, "<test>")]
    assert actual == expected, source


@pytest.mark.parametrize(
    "source",
    [
        "value: str | None",
        'value: str | None = ""',
        "value: str = None",
        "value: Optional[str] = None",
        "value: typing.Optional[str] = None",
        'value: "str | None" = None',
        'value: str | "None" = None',
        "value: Alias = None",
        "value: list[str | None] = None",
        "value: str | None = field(default=None)",
        "@dataclass\nclass C:\n    value: str | None = field(default=None)",
        "value: str | None = default",
        "class C:\n    value: str | None",
        "def f(self):\n    self.value: str | None",
        "def f(value: str | None): pass",
        'def f(value: str | None = ""): pass',
        "def f(value: str = None): pass",
        "def f(value: Optional[str] = None): pass",
        'def f(value: "str | None" = None): pass',
        "def f(value: list[str | None] = None): pass",
        "from __future__ import annotations\nvalue: str | None",
    ],
)
def test_none_default_exclusions(source):
    actual = CHECKER.check_source(source, "<test>")
    assert actual == [], source


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("def main(): pass", [(1, "PC001")]),
        ("async def main(): pass", [(1, "PC001")]),
        ("def f(*, value): pass", [(1, "PC002")]),
        ("f = lambda *, value: value", []),
        ("def f() -> None: pass", [(1, "PC003")]),
        ('def f():\n    """bad"""', [(2, "PC005")]),
        ('def f():\n    """ Good. """', []),
        ("if TYPE_CHECKING: pass", [(1, "PC006")]),
        ("if typing.TYPE_CHECKING: pass", [(1, "PC006")]),
        ("if other.TYPE_CHECKING: pass", []),
        ('""" Good. """', [(1, "PC007")]),
        ('""" Good. """\nif __name__ == "__main__": pass', []),
        (
            'def main(*, value: str | None = None) -> None:\n    """bad"""',
            [(1, "PC001"), (1, "PC002"), (1, "PC003"), (1, "PC004"), (2, "PC005")],
        ),
    ],
)
def test_existing_rules(source, expected):
    actual = [(line, rule) for line, rule, _ in CHECKER.check_source(source, "<test>")]
    assert actual == expected, source
