"""Parse each type checker's output into `Diagnostic` records."""

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Literal

type Severity = Literal["error", "warning", "info"]

_SEVERITIES: dict[str, Severity] = {
    "error": "error",
    "warning": "warning",
    "warn": "warning",
    "info": "info",
    "information": "info",
    "note": "info",
    "hint": "info",
}


@dataclass(frozen=True)
class Diagnostic:
    """One diagnostic, or one revealed type, at a line of a file.

    `path` is relative to the repository root, in POSIX form, and `line` counts
    from 1. `revealed` holds the type a `reveal_type` call printed, with module
    qualifiers removed; it is None for every other diagnostic.
    """

    path: str
    line: int
    severity: Severity
    code: str | None
    message: str
    revealed: str | None


def _severity(name: str) -> Severity:
    return _SEVERITIES[name.lower()]


def _relative(path: str, root: Path) -> str:
    candidate = Path(path)
    if candidate.is_absolute():
        real = Path(os.path.realpath(candidate))
        real_root = Path(os.path.realpath(root))
        if real.is_relative_to(real_root):
            return real.relative_to(real_root).as_posix()
        return candidate.as_posix()
    return PurePosixPath(candidate.as_posix()).as_posix()


def _strip_qualifiers(text: str, path: str) -> str:
    """Remove `builtins.` and the case module's own qualifiers from a type.

    mypy prints `d5.WithX` and Zuban prints `cases.d5.WithX` for a class
    defined in `cases/d5.py`; the other checkers print `WithX`.
    """
    module = PurePosixPath(path).with_suffix("")
    prefixes = [".".join(module.parts) + ".", module.name + ".", "builtins."]
    for prefix in prefixes:
        text = text.replace(prefix, "")
    return text


_TY_LINE = re.compile(
    r"^(?P<path>.+?):(?P<line>\d+):(?P<column>\d+): "
    r"(?P<severity>error|warning|info)\[(?P<code>[^\]]+)\] (?P<message>.*)$"
)
_TY_REVEAL = re.compile(r"^Revealed type: `(?P<type>.*)`$")


def parse_ty_concise(output: str, root: Path) -> list[Diagnostic]:
    """Parse `ty check --output-format concise`."""
    diagnostics: list[Diagnostic] = []
    for text in output.splitlines():
        match = _TY_LINE.match(text)
        if match is None:
            continue
        message = match["message"]
        revealed = None
        if match["code"] == "revealed-type":
            reveal = _TY_REVEAL.match(message)
            revealed = reveal["type"] if reveal else None
        diagnostics.append(
            Diagnostic(
                _relative(match["path"], root),
                int(match["line"]),
                _severity(match["severity"]),
                match["code"],
                message,
                revealed,
            )
        )
    return diagnostics


_PYREFLY_REVEAL = "revealed type: "


def parse_pyrefly_json(output: str, root: Path) -> list[Diagnostic]:
    """Parse `pyrefly check --output-format json`."""
    data: dict[str, Any] = json.loads(output)
    diagnostics: list[Diagnostic] = []
    for error in data["errors"]:
        message = error.get("concise_description") or error["description"].splitlines()[0]
        revealed = None
        if error["name"] == "reveal-type" and message.startswith(_PYREFLY_REVEAL):
            revealed = message.removeprefix(_PYREFLY_REVEAL)
        diagnostics.append(
            Diagnostic(
                _relative(error["path"], root),
                int(error["line"]),
                _severity(error["severity"]),
                error["name"],
                message,
                revealed,
            )
        )
    return diagnostics


_MYPY_REVEAL = re.compile(r'^Revealed type is "(?P<type>.*)"$')


def _mypy_diagnostic(path: str, line: int, severity: str, code: str | None, message: str) -> Diagnostic | None:
    """Build a diagnostic from one mypy-style record, or None for a plain note."""
    if severity == "note":
        reveal = _MYPY_REVEAL.match(message)
        if reveal is None:
            return None
        return Diagnostic(path, line, "info", code, message, _strip_qualifiers(reveal["type"], path))
    return Diagnostic(path, line, _severity(severity), code, message, None)


def parse_mypy_json(output: str, root: Path) -> list[Diagnostic]:
    """Parse `mypy -O json` (one JSON object per line)."""
    diagnostics: list[Diagnostic] = []
    for text in output.splitlines():
        if not text.startswith("{"):
            continue
        record: dict[str, Any] = json.loads(text)
        diagnostic = _mypy_diagnostic(
            _relative(record["file"], root),
            int(record["line"]),
            record["severity"],
            record.get("code"),
            record["message"],
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)
    return diagnostics


_MYPY_LINE = re.compile(
    r"^(?P<path>.+?):(?P<line>\d+):(?:\d+:)? (?P<severity>error|warning|note): "
    r"(?P<message>.*?)(?:  \[(?P<code>[a-z0-9-]+)\])?$"
)


def parse_mypy_text(output: str, root: Path) -> list[Diagnostic]:
    """Parse mypy's default text format, which Zuban also prints."""
    diagnostics: list[Diagnostic] = []
    for text in output.splitlines():
        match = _MYPY_LINE.match(text)
        if match is None:
            continue
        diagnostic = _mypy_diagnostic(
            _relative(match["path"], root),
            int(match["line"]),
            match["severity"],
            match["code"],
            match["message"],
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)
    return diagnostics


_PYRIGHT_REVEAL = re.compile(r'^Type of ".*?" is "(?P<type>.*)"$')


def parse_pyright_json(output: str, root: Path) -> list[Diagnostic]:
    """Parse `pyright --outputjson` (also basedpyright's)."""
    data: dict[str, Any] = json.loads(output)
    diagnostics: list[Diagnostic] = []
    for record in data["generalDiagnostics"]:
        severity = _severity(record["severity"])
        message = record["message"].splitlines()[0]
        revealed = None
        if severity == "info":
            reveal = _PYRIGHT_REVEAL.match(message)
            revealed = reveal["type"] if reveal else None
        # Pyright omits `range` for a diagnostic with an empty range; such a
        # diagnostic is reported at line 0, which no case marker uses.
        line = int(record["range"]["start"]["line"]) + 1 if "range" in record else 0
        diagnostics.append(
            Diagnostic(
                _relative(record["file"], root),
                line,
                severity,
                record.get("rule"),
                message,
                revealed,
            )
        )
    return diagnostics
