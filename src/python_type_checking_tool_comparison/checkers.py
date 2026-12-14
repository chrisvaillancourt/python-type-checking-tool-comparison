"""The type checkers and configurations the comparison runs.

`core` checkers run with their defaults and make up the main tables.
`variant` checkers change one setting, or are tools outside the main set, and
show how a result depends on configuration.

Every checker gets the project's interpreter and Python version explicitly, so
imports resolve against the project's virtual environment (where Pydantic is
installed) whatever the caller's environment.
"""

import os
import subprocess
import sysconfig
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .diagnostics import (
    Diagnostic,
    parse_mypy_json,
    parse_mypy_text,
    parse_pyrefly_json,
    parse_pyright_json,
    parse_ty_concise,
)

TIMEOUT_SECONDS = 600


@dataclass(frozen=True)
class Checker:
    id: str
    label: str
    group: Literal["core", "variant"]
    settings: str
    command: tuple[str, ...]
    """Executable name and arguments, before the output-format flags and files."""
    structured: tuple[str, ...]
    """Flags that select the machine-readable output `parse` reads."""
    parse: Callable[[str, Path], list[Diagnostic]]
    sample: tuple[str, ...] = ()
    """Flags that select the default human-readable output, for samples."""


def build_checkers(python: str, version: str) -> list[Checker]:
    """Return every checker, configured for `python` and Python `version`."""
    ty = ("ty", "check", "--python", python, "--python-version", version)
    pyrefly = ("pyrefly", "check", "--python-interpreter-path", python, "--python-version", version)
    mypy = (
        "mypy",
        "--python-executable",
        python,
        "--python-version",
        version,
        "--no-incremental",
        "--cache-dir",
        os.devnull,
    )
    pyright = ("pyright", "--pythonpath", python, "--pythonversion", version)
    zuban = ("--python-executable", python, "--python-version", version)
    return [
        Checker(
            "ty",
            "ty",
            "core",
            "defaults",
            ty,
            ("--output-format", "concise"),
            parse_ty_concise,
            ("--output-format", "full"),
        ),
        Checker(
            "pyrefly",
            "Pyrefly",
            "core",
            "`default` preset",
            pyrefly,
            ("--output-format", "json"),
            parse_pyrefly_json,
            ("--output-format", "full-text"),
        ),
        Checker("mypy", "mypy", "core", "defaults", mypy, ("-O", "json"), parse_mypy_json),
        Checker(
            "pyright",
            "Pyright",
            "core",
            "defaults (`standard` mode)",
            pyright,
            ("--outputjson",),
            parse_pyright_json,
        ),
        Checker("zuban", "Zuban", "core", "defaults (`zuban check`)", ("zuban", "check", *zuban), (), parse_mypy_text),
        Checker(
            "ty-return-inference",
            "ty + return inference",
            "variant",
            '`analysis.return-type-inference = "always"`',
            (*ty, "--config", 'analysis.return-type-inference="always"'),
            ("--output-format", "concise"),
            parse_ty_concise,
        ),
        Checker(
            "pyrefly-basic",
            "Pyrefly basic preset",
            "variant",
            "`basic` preset (what Pyrefly uses when it finds no configuration)",
            (*pyrefly, "--preset", "basic"),
            ("--output-format", "json"),
            parse_pyrefly_json,
        ),
        Checker(
            "zuban-mypy",
            "Zuban mypy mode",
            "variant",
            "`zuban mypy` (mypy-compatible mode)",
            ("zuban", "mypy", *zuban),
            (),
            parse_mypy_text,
        ),
        Checker(
            "basedpyright",
            "basedpyright",
            "variant",
            "defaults (`recommended` mode); in maintenance mode since 2026-11-24",
            ("basedpyright", "--pythonpath", python, "--pythonversion", version),
            ("--outputjson",),
            parse_pyright_json,
        ),
    ]


class CheckerError(RuntimeError):
    """A checker crashed, timed out or printed nothing this tool could parse."""


@dataclass(frozen=True)
class CheckerRun:
    checker: Checker
    version: str
    diagnostics: list[Diagnostic]


def executable(name: str) -> str:
    """Locate a checker installed in this project's environment."""
    candidate = Path(sysconfig.get_path("scripts")) / name
    if not candidate.exists():
        raise CheckerError(f"{name} is not installed in {candidate.parent}; run `uv sync`")
    return str(candidate)


def _environment() -> dict[str, str]:
    """The caller's environment, minus anything that changes checker output.

    The Pyright PyPI wrapper otherwise prints a "new version available"
    warning into its text output whenever a release newer than the pin exists.
    Search-path variables would change what mypy and others resolve.
    """
    environment = dict(os.environ)
    environment["NO_COLOR"] = "1"
    environment["PYRIGHT_PYTHON_IGNORE_WARNINGS"] = "1"
    for name in (
        "FORCE_COLOR",
        "CLICOLOR_FORCE",
        "TY_OUTPUT_FORMAT",
        "MYPYPATH",
        "PYTHONPATH",
        "PYTHONHOME",
        "CONDA_PREFIX",
    ):
        environment.pop(name, None)
    return environment


def _run(checker: Checker, arguments: list[str], root: Path) -> subprocess.CompletedProcess[str]:
    """Run a checker command; a timeout or an unexpected exit code raises `CheckerError`.

    Exit codes 0 and 1 mean "no errors" and "errors found" for every checker
    here; anything else is a crash or a usage error.
    """
    try:
        result = subprocess.run(
            arguments,
            cwd=root,
            capture_output=True,
            text=True,
            env=_environment(),
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise CheckerError(f"{checker.id} timed out after {TIMEOUT_SECONDS} s") from error
    if result.returncode not in (0, 1):
        raise CheckerError(
            f"{checker.id} exited with {result.returncode}:\n{result.stderr.strip() or result.stdout.strip()}"
        )
    return result


def normalize_version(printed: str) -> str:
    """Keep the tool name and version number from a `--version` line.

    The rest is build detail that differs between platforms: ty's macOS build
    prints `ty 1.4.0 (d4c667b08 2026-12-10)` and its Linux build `ty 1.4.0`.
    """
    return " ".join(printed.split()[:2])


def checker_version(checker: Checker, root: Path) -> str:
    lines = _run(checker, [executable(checker.command[0]), "--version"], root).stdout.strip().splitlines()
    if not lines:
        raise CheckerError(f"{checker.id} --version printed nothing")
    return normalize_version(lines[0])


def run_checker(checker: Checker, files: list[Path], root: Path) -> CheckerRun:
    """Run `checker` on `files` (relative to `root`) and parse its output."""
    arguments = [
        executable(checker.command[0]),
        *checker.command[1:],
        *checker.structured,
        *(file.as_posix() for file in files),
    ]
    result = _run(checker, arguments, root)
    try:
        diagnostics = checker.parse(result.stdout, root)
    except (ValueError, KeyError, TypeError) as error:
        raise CheckerError(f"could not parse {checker.id} output ({error!r}):\n{result.stdout[:2000]}") from error
    if not diagnostics:
        raise CheckerError(f"{checker.id} printed no diagnostics this tool could parse:\n{result.stdout[:2000]}")
    return CheckerRun(checker, checker_version(checker, root), diagnostics)


def run_sample(checker: Checker, file: Path, root: Path) -> str:
    """Return a checker's default human-readable output for one file."""
    arguments = [executable(checker.command[0]), *checker.command[1:], *checker.sample, file.as_posix()]
    output = _run(checker, arguments, root).stdout
    for prefix in {f"{root}{os.sep}", f"{os.path.realpath(root)}{os.sep}"}:
        output = output.replace(prefix, "")
    return output
