"""Render snapshot results into Markdown.

Documents contain generated blocks that `render_blocks` rewrites in place:

    <!-- typecompare:table case=d1_untyped_class_attrs checkers=core -->
    ...generated...
    <!-- /typecompare -->

Block kinds:

- `table case=ID [checkers=core|all|id,id,...]`: one row per marker.
- `code case=ID`: the case's source.
- `sample case=ID checker=ID`: a checker's full text output for the case.
- `other case=ID`: errors and warnings on lines without a probe marker.
- `versions`: the checkers, their versions and settings.
"""

import re
from typing import Any

from .cases import Case

_OPEN = re.compile(r"<!-- typecompare:(?P<kind>[a-z]+)(?P<args>(?: [a-z]+=[^ >]+)*) -->\n")
_CLOSE = "<!-- /typecompare -->"


def _code(text: str) -> str:
    escaped = text.replace("|", "\\|")
    return f"`` {escaped} ``" if "`" in text else f"`{escaped}`"


def format_cell(value: str | list[str] | None) -> str:
    """Format one marker result for a table cell."""
    if value is None:
        return "(nothing)"
    if isinstance(value, str):
        return _code(value)
    if not value:
        return "no error"
    parts: list[str] = []
    for finding in value:
        severity, _, rest = finding.partition("[")
        code = rest.removesuffix("]")
        parts.append(f"**error** `{code}`" if severity == "error" else f"{severity} `{code}`")
    return ", ".join(parts)


def _checker_ids(snapshot: dict[str, Any], selection: str) -> list[str]:
    checkers: dict[str, dict[str, Any]] = snapshot["checkers"]
    if selection == "all":
        return list(checkers)
    if selection == "core":
        return [checker_id for checker_id, info in checkers.items() if info["group"] == "core"]
    chosen = selection.split(",")
    unknown = [checker_id for checker_id in chosen if checker_id not in checkers]
    if unknown:
        raise ValueError(f"unknown checker(s): {', '.join(unknown)}")
    return chosen


def _case(cases: dict[str, Case], args: dict[str, str]) -> Case:
    case_id = args.get("case", "")
    if case_id not in cases:
        raise ValueError(f"unknown case: {case_id!r}")
    return cases[case_id]


def _table(snapshot: dict[str, Any], case: Case, selection: str) -> str:
    checker_ids = _checker_ids(snapshot, selection)
    results: dict[str, Any] = snapshot["cases"][case.id]["results"]
    labels = [snapshot["checkers"][checker_id]["label"] for checker_id in checker_ids]
    lines = [
        "| Line | " + " | ".join(labels) + " |",
        "|---" * (len(checker_ids) + 1) + "|",
    ]
    for marker in case.markers:
        row = marker.label.replace("|", "\\|")
        if marker.kind == "reveal":
            row = f"reveal: {row}"
        cells = [format_cell(results[checker_id]["markers"][marker.label]) for checker_id in checker_ids]
        lines.append(f"| {row} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _other(snapshot: dict[str, Any], case: Case) -> str:
    results: dict[str, Any] = snapshot["cases"][case.id]["results"]
    lines: list[str] = []
    for checker_id, info in snapshot["checkers"].items():
        entries: list[str] = results[checker_id]["other"]
        if entries:
            rendered = ", ".join(f"line {entry.replace(': ', ' ')}" for entry in entries)
            lines.append(f"- {info['label']}: {rendered}")
    return ("\n".join(lines) if lines else "None.") + "\n"


def _versions(snapshot: dict[str, Any]) -> str:
    recorded = snapshot.get("recorded")
    lines = [
        f"Results recorded {recorded} on Python {snapshot['python_version']}."
        if recorded
        else f"Checked on Python {snapshot['python_version']}.",
        "",
        "| Column | Version | Settings |",
        "|---|---|---|",
    ]
    for info in snapshot["checkers"].values():
        lines.append(f"| {info['label']} | {info['version']} | {info.get('settings', 'defaults')} |")
    return "\n".join(lines) + "\n"


def _render_block(kind: str, args: dict[str, str], snapshot: dict[str, Any], cases: dict[str, Case]) -> str:
    if kind == "table":
        return _table(snapshot, _case(cases, args), args.get("checkers", "core"))
    if kind == "code":
        return f"```python\n{_case(cases, args).source.rstrip()}\n```\n"
    if kind == "sample":
        case = _case(cases, args)
        text: str = snapshot["samples"][case.id][args["checker"]]
        return f"```text\n{text.rstrip()}\n```\n"
    if kind == "other":
        return _other(snapshot, _case(cases, args))
    if kind == "versions":
        return _versions(snapshot)
    raise ValueError(f"unknown block kind: {kind!r}")


def render_blocks(document: str, snapshot: dict[str, Any], cases: dict[str, Case]) -> str:
    """Rewrite every generated block in `document` from the snapshot."""
    output: list[str] = []
    position = 0
    while (match := _OPEN.search(document, position)) is not None:
        end = document.find(_CLOSE, match.end())
        if end == -1:
            raise ValueError(f"block {match.group(0).strip()} is not closed")
        args = dict(pair.split("=", 1) for pair in match["args"].split())
        output.append(document[position : match.end()])
        output.append(_render_block(match["kind"], args, snapshot, cases))
        position = end
    output.append(document[position:])
    return "".join(output)
