"""Markdown rendering of snapshot results."""

from pathlib import Path
from typing import Any

import pytest

from python_type_checking_tool_comparison.cases import Case, Marker
from python_type_checking_tool_comparison.render import format_cell, render_blocks

CASE = Case(
    id="c1",
    path=Path("cases/c1.py"),
    title="T.",
    description="",
    source='"""T."""\nx = 1  # probe: assign\n',
    markers=(Marker(2, "reveal", "the type"), Marker(3, "probe", "assign")),
)

SNAPSHOT: dict[str, Any] = {
    "python_version": "3.15",
    "checkers": {
        "ty": {"label": "ty", "version": "ty 1.4.0", "group": "core"},
        "mypy": {"label": "mypy", "version": "mypy 2.4.1", "group": "core"},
        "basedpyright": {"label": "basedpyright", "version": "basedpyright 1.40.2", "group": "variant"},
    },
    "cases": {
        "c1": {
            "title": "T.",
            "results": {
                "ty": {"markers": {"the type": "int | str", "assign": []}, "other": []},
                "mypy": {"markers": {"the type": None, "assign": ["error[assignment]"]}, "other": []},
                "basedpyright": {"markers": {"the type": "int", "assign": ["warning[x]"]}, "other": ["1: error[y]"]},
            },
        }
    },
    "samples": {"c1": {"ty": "error[x]: bad\n"}},
}


def test_format_cell() -> None:
    assert format_cell("int | str") == "`int \\| str`"
    assert format_cell(None) == "(nothing)"
    assert format_cell([]) == "no error"
    assert format_cell(["error[assignment]", "warning[x]"]) == "**error** `assignment`, warning `x`"


def test_render_table_block_for_core_checkers() -> None:
    document = (
        "Intro.\n\n"
        "<!-- typecompare:table case=c1 checkers=core -->\n"
        "stale content\n"
        "<!-- /typecompare -->\n\n"
        "Outro.\n"
    )
    rendered = render_blocks(document, SNAPSHOT, {"c1": CASE})
    assert rendered == (
        "Intro.\n\n"
        "<!-- typecompare:table case=c1 checkers=core -->\n"
        "| Line | ty | mypy |\n"
        "|---|---|---|\n"
        "| reveal: the type | `int \\| str` | (nothing) |\n"
        "| assign | no error | **error** `assignment` |\n"
        "<!-- /typecompare -->\n\n"
        "Outro.\n"
    )


def test_render_is_idempotent() -> None:
    document = "<!-- typecompare:table case=c1 checkers=ty,basedpyright -->\n<!-- /typecompare -->\n"
    once = render_blocks(document, SNAPSHOT, {"c1": CASE})
    assert render_blocks(once, SNAPSHOT, {"c1": CASE}) == once
    assert "| Line | ty | basedpyright |" in once


def test_render_code_sample_and_versions_blocks() -> None:
    document = (
        "<!-- typecompare:code case=c1 -->\n<!-- /typecompare -->\n"
        "<!-- typecompare:sample case=c1 checker=ty -->\n<!-- /typecompare -->\n"
        "<!-- typecompare:versions -->\n<!-- /typecompare -->\n"
    )
    rendered = render_blocks(document, SNAPSHOT, {"c1": CASE})
    assert '```python\n"""T."""\nx = 1  # probe: assign\n```' in rendered
    assert "```text\nerror[x]: bad\n```" in rendered
    assert "| ty | ty 1.4.0 |" in rendered
    assert "Python 3.15" in rendered


def test_render_rejects_unknown_blocks_and_cases() -> None:
    with pytest.raises(ValueError, match="unknown block"):
        render_blocks("<!-- typecompare:nope -->\n<!-- /typecompare -->\n", SNAPSHOT, {"c1": CASE})
    with pytest.raises(ValueError, match="unknown case"):
        render_blocks("<!-- typecompare:code case=zz -->\n<!-- /typecompare -->\n", SNAPSHOT, {"c1": CASE})


def test_render_rejects_an_unclosed_block() -> None:
    with pytest.raises(ValueError, match="not closed"):
        render_blocks("<!-- typecompare:versions -->\nno end\n", SNAPSHOT, {"c1": CASE})


def test_versions_block_shows_the_recorded_date() -> None:
    snapshot = {**SNAPSHOT, "recorded": "2026-12-14"}
    rendered = render_blocks("<!-- typecompare:versions -->\n<!-- /typecompare -->\n", snapshot, {"c1": CASE})
    assert "Results recorded 2026-12-14 on Python 3.15." in rendered
