"""Case files carry their own description and the lines to report on."""

from pathlib import Path

import pytest

from python_type_checking_tool_comparison.cases import Marker, load_cases, parse_case

ROOT = Path(__file__).resolve().parents[1]


def test_parse_case_reads_docstring_and_markers() -> None:
    source = '''"""Title line.

Longer description
over two lines.
"""

x = [1]
reveal_type(x)  # reveal: `x` after the literal
x.append("a")  # probe: append a str
y = 1  # not a marker
'''
    case = parse_case("c1", Path("cases/c1.py"), source)
    assert case.title == "Title line."
    assert case.description == "Longer description over two lines."
    assert case.markers == (
        Marker(8, "reveal", "`x` after the literal"),
        Marker(9, "probe", "append a str"),
    )


def test_parse_case_rejects_duplicate_labels() -> None:
    source = '"""T."""\nreveal_type(1)  # reveal: same\nreveal_type(2)  # reveal: same\n'
    with pytest.raises(ValueError, match="duplicate"):
        parse_case("c1", Path("cases/c1.py"), source)


def test_parse_case_requires_a_docstring() -> None:
    with pytest.raises(ValueError, match="docstring"):
        parse_case("c1", Path("cases/c1.py"), "reveal_type(1)  # reveal: one\n")


def test_every_case_in_the_repo_has_markers() -> None:
    cases = load_cases(ROOT / "cases", ROOT)
    assert cases, "no cases found"
    for case in cases:
        assert case.markers, f"{case.id} has no markers"
        assert case.path.as_posix().startswith("cases/")
