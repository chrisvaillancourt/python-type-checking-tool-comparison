"""The checked-in snapshot and docs match what the pinned checkers report.

When a checker upgrade changes a result, `test_checkers_match_the_snapshot`
fails with the diff. Review it, then run `uv run typecompare snapshot`.
"""

import json
from pathlib import Path

import pytest

from python_type_checking_tool_comparison.cases import load_cases
from python_type_checking_tool_comparison.cli import SNAPSHOT, collect, render_documents, stale_documents
from python_type_checking_tool_comparison.results import diff_snapshots

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.checkers
def test_checkers_match_the_snapshot() -> None:
    cases = load_cases(ROOT / "cases", ROOT)
    stored = json.loads((ROOT / SNAPSHOT).read_text(encoding="utf-8"))
    diff = diff_snapshots(stored, collect(ROOT, cases))
    assert not diff, f"results changed; review, then run `uv run typecompare snapshot`:\n{diff}"


def test_docs_match_the_snapshot() -> None:
    cases = load_cases(ROOT / "cases", ROOT)
    stored = json.loads((ROOT / SNAPSHOT).read_text(encoding="utf-8"))
    stale = stale_documents(ROOT, render_documents(ROOT, stored, cases))
    assert not stale, f"run `uv run typecompare render`: {stale}"


def test_every_case_has_results_for_every_marker() -> None:
    cases = load_cases(ROOT / "cases", ROOT)
    stored = json.loads((ROOT / SNAPSHOT).read_text(encoding="utf-8"))
    assert set(stored["cases"]) == {case.id for case in cases}
    for case in cases:
        for checker_id, result in stored["cases"][case.id]["results"].items():
            assert set(result["markers"]) == {marker.label for marker in case.markers}, (case.id, checker_id)
