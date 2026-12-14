"""Running checkers: environment, failures and samples."""

import sys
from pathlib import Path

import pytest

from python_type_checking_tool_comparison import checkers
from python_type_checking_tool_comparison.checkers import Checker, CheckerError, run_checker, run_sample
from python_type_checking_tool_comparison.diagnostics import parse_pyrefly_json, parse_ty_concise


def _python_checker(code: str) -> Checker:
    """A stand-in checker that runs `code` with this interpreter."""
    return Checker("fake", "Fake", "core", "defaults", ("python", "-c", code), (), parse_ty_concise, ())


@pytest.fixture
def python_as_executable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checkers, "executable", lambda name: sys.executable)


def test_environment_silences_the_pyright_wrapper_and_drops_search_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MYPYPATH", "/elsewhere")
    monkeypatch.setenv("PYTHONPATH", "/elsewhere")
    environment = checkers._environment()
    assert environment["PYRIGHT_PYTHON_IGNORE_WARNINGS"] == "1"
    assert "MYPYPATH" not in environment
    assert "PYTHONPATH" not in environment


@pytest.mark.usefixtures("python_as_executable")
def test_run_sample_raises_when_the_checker_crashes(tmp_path: Path) -> None:
    with pytest.raises(CheckerError, match="exited with 3"):
        run_sample(_python_checker("import sys; sys.exit(3)"), Path("case.py"), tmp_path)


@pytest.mark.usefixtures("python_as_executable")
def test_run_checker_reports_a_timeout_as_a_checker_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checkers, "TIMEOUT_SECONDS", 0.5)
    with pytest.raises(CheckerError, match="timed out"):
        run_checker(_python_checker("import time; time.sleep(5)"), [Path("case.py")], tmp_path)


@pytest.mark.usefixtures("python_as_executable")
def test_run_checker_reports_unparseable_output_as_a_checker_error(tmp_path: Path) -> None:
    json_checker = Checker(
        "fake",
        "Fake",
        "core",
        "defaults",
        ("python", "-c", "print('not json')"),
        (),
        parse_pyrefly_json,
    )
    with pytest.raises(CheckerError, match="could not parse"):
        run_checker(json_checker, [Path("case.py")], tmp_path)


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("ty 1.4.0 (d4c667b08 2026-12-10)", "ty 1.4.0"),
        ("ty 1.4.0", "ty 1.4.0"),
        ("mypy 2.4.1 (compiled: yes)", "mypy 2.4.1"),
        ("pyrefly 1.5.3", "pyrefly 1.5.3"),
    ],
)
def test_version_keeps_only_the_name_and_number(printed: str, expected: str) -> None:
    """Build details differ between platforms (ty's macOS build adds a hash and date)."""
    assert checkers.normalize_version(printed) == expected
