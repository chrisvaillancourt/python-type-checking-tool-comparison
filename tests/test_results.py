"""Diagnostics are matched to case markers to build the snapshot."""

from pathlib import Path
from typing import Any

from python_type_checking_tool_comparison.cases import Case, Marker
from python_type_checking_tool_comparison.diagnostics import Diagnostic
from python_type_checking_tool_comparison.results import case_result, diff_snapshots

CASE = Case(
    id="c1",
    path=Path("cases/c1.py"),
    title="T.",
    description="",
    source="",
    markers=(Marker(3, "reveal", "the list"), Marker(4, "probe", "append"), Marker(5, "probe", "pass it on")),
)


def test_case_result_fills_markers_and_collects_other_diagnostics() -> None:
    diagnostics = [
        Diagnostic("cases/c1.py", 3, "info", "revealed-type", "Revealed type: `list[int]`", "list[int]"),
        Diagnostic("cases/c1.py", 4, "error", "arg-type", "bad", None),
        Diagnostic("cases/c1.py", 4, "warning", "unused", "meh", None),
        Diagnostic("cases/c1.py", 4, "error", "arg-type", "same code twice", None),
        Diagnostic("cases/c1.py", 1, "error", "unbound", "elsewhere", None),
        Diagnostic("cases/c1.py", 2, "info", None, "an info that is not a reveal", None),
        Diagnostic("cases/other.py", 4, "error", "x", "another file", None),
    ]
    assert case_result(CASE, diagnostics) == {
        "markers": {
            "the list": "list[int]",
            "append": ["error[arg-type]", "warning[unused]"],
            "pass it on": [],
        },
        "other": ["1: error[unbound]"],
    }


def test_case_result_reports_a_missing_reveal_as_none() -> None:
    assert case_result(CASE, [])["markers"]["the list"] is None


def test_case_result_uses_a_placeholder_for_missing_codes() -> None:
    diagnostics = [Diagnostic("cases/c1.py", 4, "error", None, "no code", None)]
    assert case_result(CASE, diagnostics)["markers"]["append"] == ["error[-]"]


def test_diff_snapshots_is_empty_when_equal_and_readable_when_not() -> None:
    old: dict[str, Any] = {"cases": {"c1": {"results": {"ty": {"markers": {"append": []}}}}}}
    new: dict[str, Any] = {"cases": {"c1": {"results": {"ty": {"markers": {"append": ["error[x]"]}}}}}}
    assert diff_snapshots(old, old) == ""
    diff = diff_snapshots(old, new)
    assert '-            "append": []' in diff
    assert '"error[x]"' in diff


def test_case_result_sorts_other_diagnostics_within_a_line() -> None:
    diagnostics = [
        Diagnostic("cases/c1.py", 1, "warning", "b-rule", "x", None),
        Diagnostic("cases/c1.py", 1, "error", "a-rule", "y", None),
    ]
    assert case_result(CASE, diagnostics)["other"] == ["1: error[a-rule]", "1: warning[b-rule]"]


def test_diff_snapshots_ignores_the_recorded_date() -> None:
    old: dict[str, Any] = {"recorded": "2026-12-14", "cases": {}}
    new: dict[str, Any] = {"recorded": "2027-01-02", "cases": {}}
    assert diff_snapshots(old, new) == ""
