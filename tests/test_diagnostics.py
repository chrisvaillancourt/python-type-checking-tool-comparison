"""Parsers turn each checker's output into the same `Diagnostic` records.

The sample outputs are excerpts of real output from the pinned checker
versions, run on the files in `cases/`.
"""

import json
from pathlib import Path

from python_type_checking_tool_comparison.diagnostics import (
    Diagnostic,
    parse_mypy_json,
    parse_mypy_text,
    parse_pyrefly_json,
    parse_pyright_json,
    parse_ty_concise,
)

ROOT = Path("/repo")


def test_ty_concise_reveals_errors_and_ignores_summary() -> None:
    output = (
        "cases/d1_untyped_class_attrs.py:17:13: info[revealed-type] Revealed type: `None | Unknown`\n"
        "cases/d1_untyped_class_attrs.py:20:1: error[invalid-assignment] Object of type"
        ' `Literal["3"]` is not assignable to attribute `retries` of type `int`\n'
        "cases/d2_container_inference.py:5:1: warning[possibly-unresolved-reference] Name `x` may be unbound\n"
        "Found 3 diagnostics\n"
    )
    assert parse_ty_concise(output, ROOT) == [
        Diagnostic("cases/d1_untyped_class_attrs.py", 17, "info", "revealed-type", "Revealed type: `None | Unknown`", "None | Unknown"),
        Diagnostic(
            "cases/d1_untyped_class_attrs.py",
            20,
            "error",
            "invalid-assignment",
            'Object of type `Literal["3"]` is not assignable to attribute `retries` of type `int`',
            None,
        ),
        Diagnostic("cases/d2_container_inference.py", 5, "warning", "possibly-unresolved-reference", "Name `x` may be unbound", None),
    ]


def test_pyrefly_json_maps_severity_and_reveals() -> None:
    output = json.dumps(
        {
            "errors": [
                {
                    "path": "cases/d3_any_return_inference.py",
                    "line": 16,
                    "column": 12,
                    "stop_line": 16,
                    "stop_column": 18,
                    "name": "reveal-type",
                    "severity": "info",
                    "description": "revealed type: str",
                    "concise_description": "revealed type: str",
                    "code": -2,
                },
                {
                    "path": "cases/d3_any_return_inference.py",
                    "line": 17,
                    "column": 9,
                    "stop_line": 17,
                    "stop_column": 17,
                    "name": "unsupported-operation",
                    "severity": "error",
                    "description": "`+` is not supported between `str` and `Literal[1]`\n  more detail",
                    "concise_description": "`+` is not supported between `str` and `Literal[1]`",
                    "code": -2,
                },
                {
                    "path": "cases/x.py",
                    "line": 3,
                    "column": 1,
                    "stop_line": 3,
                    "stop_column": 2,
                    "name": "deprecated",
                    "severity": "warn",
                    "description": "`f` is deprecated",
                    "concise_description": "`f` is deprecated",
                    "code": -2,
                },
            ]
        }
    )
    assert parse_pyrefly_json(output, ROOT) == [
        Diagnostic("cases/d3_any_return_inference.py", 16, "info", "reveal-type", "revealed type: str", "str"),
        Diagnostic(
            "cases/d3_any_return_inference.py",
            17,
            "error",
            "unsupported-operation",
            "`+` is not supported between `str` and `Literal[1]`",
            None,
        ),
        Diagnostic("cases/x.py", 3, "warning", "deprecated", "`f` is deprecated", None),
    ]


def test_mypy_json_strips_module_qualifiers_and_drops_plain_notes() -> None:
    lines = [
        {
            "file": "cases/d5_intersection_negation.py",
            "line": 44,
            "column": 20,
            "end_line": 44,
            "end_column": 23,
            "message": 'Revealed type is "d5_intersection_negation.<subclass of "d5_intersection_negation.A"'
            ' and "d5_intersection_negation.B">"',
            "hint": None,
            "code": "misc",
            "severity": "note",
        },
        {
            "file": "cases/d4_heterogeneous_collection.py",
            "line": 12,
            "column": 10,
            "end_line": 12,
            "end_column": 18,
            "message": 'Unsupported operand types for * ("object" and "int")',
            "hint": None,
            "code": "operator",
            "severity": "error",
        },
        {
            "file": "cases/d4_heterogeneous_collection.py",
            "line": 12,
            "column": 10,
            "end_line": 12,
            "end_column": 18,
            "message": 'Left operand is of type "int | str | None"',
            "hint": None,
            "code": "misc",
            "severity": "note",
        },
    ]
    output = "\n".join(json.dumps(line) for line in lines) + "\n"
    assert parse_mypy_json(output, ROOT) == [
        Diagnostic(
            "cases/d5_intersection_negation.py",
            44,
            "info",
            "misc",
            'Revealed type is "d5_intersection_negation.<subclass of "d5_intersection_negation.A"'
            ' and "d5_intersection_negation.B">"',
            '<subclass of "A" and "B">',
        ),
        Diagnostic(
            "cases/d4_heterogeneous_collection.py",
            12,
            "error",
            "operator",
            'Unsupported operand types for * ("object" and "int")',
            None,
        ),
    ]


def test_mypy_text_handles_zuban_qualifiers_and_missing_codes() -> None:
    output = (
        'cases/d5_intersection_negation.py:22: note: Revealed type is "cases.d5_intersection_negation.WithX'
        ' | cases.d5_intersection_negation.Other"\n'
        'cases/d2_container_inference.py:18: note: Revealed type is "builtins.list[builtins.int]"\n'
        'cases/d2_container_inference.py:17: error: Argument 1 to "append" of "list" has incompatible type'
        ' "str"; expected "int"  [arg-type]\n'
        'cases/d4_heterogeneous_collection.py:12: note: Left operand is of type "int | str | None"\n'
        "cases/x.py:3: error: Something without a code\n"
        "Found 2 errors in 3 files (checked 11 source files)\n"
    )
    assert parse_mypy_text(output, ROOT) == [
        Diagnostic(
            "cases/d5_intersection_negation.py",
            22,
            "info",
            None,
            'Revealed type is "cases.d5_intersection_negation.WithX | cases.d5_intersection_negation.Other"',
            "WithX | Other",
        ),
        Diagnostic(
            "cases/d2_container_inference.py",
            18,
            "info",
            None,
            'Revealed type is "builtins.list[builtins.int]"',
            "list[int]",
        ),
        Diagnostic(
            "cases/d2_container_inference.py",
            17,
            "error",
            "arg-type",
            'Argument 1 to "append" of "list" has incompatible type "str"; expected "int"',
            None,
        ),
        Diagnostic("cases/x.py", 3, "error", None, "Something without a code", None),
    ]


def test_pyright_json_relativizes_paths_and_uses_one_based_lines() -> None:
    output = json.dumps(
        {
            "version": "1.1.414",
            "generalDiagnostics": [
                {
                    "file": "/repo/cases/d1_untyped_class_attrs.py",
                    "severity": "information",
                    "message": 'Type of "settings.timeout" is "None"',
                    "range": {"start": {"line": 16, "character": 12}, "end": {"line": 16, "character": 28}},
                    "rule": None,
                },
                {
                    "file": "/repo/cases/d1_untyped_class_attrs.py",
                    "severity": "error",
                    "message": 'Cannot assign to attribute "timeout" for class "Settings"\n  more detail',
                    "range": {"start": {"line": 17, "character": 9}, "end": {"line": 17, "character": 16}},
                    "rule": "reportAttributeAccessIssue",
                },
                {
                    "file": "/repo/cases/x.py",
                    "severity": "warning",
                    "message": "Expression value is unused",
                    "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 5}},
                    "rule": "reportUnusedExpression",
                },
            ],
            "summary": {"filesAnalyzed": 2, "errorCount": 1, "warningCount": 1, "informationCount": 1},
        }
    )
    assert parse_pyright_json(output, ROOT) == [
        Diagnostic("cases/d1_untyped_class_attrs.py", 17, "info", None, 'Type of "settings.timeout" is "None"', "None"),
        Diagnostic(
            "cases/d1_untyped_class_attrs.py",
            18,
            "error",
            "reportAttributeAccessIssue",
            'Cannot assign to attribute "timeout" for class "Settings"',
            None,
        ),
        Diagnostic("cases/x.py", 1, "warning", "reportUnusedExpression", "Expression value is unused", None),
    ]


def test_pyright_reveal_keeps_quotes_inside_the_type() -> None:
    output = json.dumps(
        {
            "generalDiagnostics": [
                {
                    "file": "/repo/cases/n1_narrowing.py",
                    "severity": "information",
                    "message": 'Type of "pet.kind" is "Literal[\'dog\']"',
                    "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 1}},
                }
            ]
        }
    )
    [diagnostic] = parse_pyright_json(output, ROOT)
    assert diagnostic.revealed == "Literal['dog']"


def test_pyright_json_accepts_a_diagnostic_without_a_range() -> None:
    output = json.dumps(
        {
            "generalDiagnostics": [
                {"file": "/repo/cases/x.py", "severity": "error", "message": "Import cycle", "rule": "reportImportCycles"}
            ]
        }
    )
    assert parse_pyright_json(output, ROOT) == [
        Diagnostic("cases/x.py", 0, "error", "reportImportCycles", "Import cycle", None)
    ]
