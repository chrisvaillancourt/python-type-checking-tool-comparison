"""Match checker diagnostics to case markers and compare snapshots.

A snapshot records, per case and checker, the revealed type at each `reveal`
marker, the errors and warnings at each `probe` marker, and any other errors
and warnings in the file. See `results/snapshot.json`.
"""

import difflib
import json
from collections import defaultdict
from typing import Any

from .cases import Case
from .diagnostics import Diagnostic


def _finding(diagnostic: Diagnostic) -> str:
    return f"{diagnostic.severity}[{diagnostic.code or '-'}]"


def case_result(case: Case, diagnostics: list[Diagnostic]) -> dict[str, Any]:
    """Summarize one checker's diagnostics for one case."""
    path = case.path.as_posix()
    by_line: dict[int, list[Diagnostic]] = defaultdict(list)
    for diagnostic in diagnostics:
        if diagnostic.path == path:
            by_line[diagnostic.line].append(diagnostic)

    markers: dict[str, str | list[str] | None] = {}
    probe_lines: set[int] = set()
    for marker in case.markers:
        here = by_line.get(marker.line, [])
        if marker.kind == "reveal":
            revealed = [d.revealed for d in here if d.revealed is not None]
            markers[marker.label] = revealed[0] if revealed else None
        else:
            probe_lines.add(marker.line)
            markers[marker.label] = sorted({_finding(d) for d in here if d.severity != "info"})

    other: list[str] = []
    for line in sorted(by_line):
        if line in probe_lines:
            continue
        findings = sorted({_finding(d) for d in by_line[line] if d.severity != "info"})
        other.extend(f"{line}: {finding}" for finding in findings)
    return {"markers": markers, "other": other}


def dump_snapshot(snapshot: dict[str, Any]) -> str:
    """Serialize a snapshot the way `results/snapshot.json` stores it.

    Keys keep their insertion order: the order of checkers sets the order of
    table columns, and cases and markers keep their file order.
    """
    return json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"


def diff_snapshots(old: dict[str, Any], new: dict[str, Any]) -> str:
    """Return a unified diff of two snapshots, or "" when they are equal.

    The `recorded` date is ignored: a rerun on another day is not drift.
    """
    old = {key: value for key, value in old.items() if key != "recorded"}
    new = {key: value for key, value in new.items() if key != "recorded"}
    return "".join(
        difflib.unified_diff(
            dump_snapshot(old).splitlines(keepends=True),
            dump_snapshot(new).splitlines(keepends=True),
            fromfile="results/snapshot.json",
            tofile="current run",
        )
    )
