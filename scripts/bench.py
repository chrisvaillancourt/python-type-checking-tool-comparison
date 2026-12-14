"""Wall-clock benchmark of Python type checkers on pinned public projects.

Measures cold, full-project CLI check time for ty, Pyrefly, mypy, Pyright and
Zuban (basedpyright is available but not run by default) on three projects
pinned to a commit: black (small), rich (medium) and django (large).

Usage (from the repo root):

    uv run scripts/bench.py --setup-only      # clone projects, build their venvs
    uv run scripts/bench.py                   # setup (if needed) + 5 timed runs each
    uv run scripts/bench.py --runs 1 --projects rich --checkers ty,mypy
    uv run scripts/bench.py --render-only     # rebuild docs/benchmarks.md from JSON

Clones and per-project virtual environments live in `.bench/` (gitignored).
Results go to `results/bench.json`; `docs/benchmarks.md` is rendered from it.

Method, per project and checker: one untimed warm-up run (fills the OS file
cache and doubles as the sanity check), then N timed runs. Each run starts in a
fresh temporary directory holding an explicit checker config that sets only
the paths to check or search (see CONFIG_RULE), so no
persistent cache survives between runs and no project's own checker config is
read (see CONFIG_RULE). A run that crashes, times out, or reports zero files
checked is recorded as a failure and not timed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import shutil
import signal
import statistics
import subprocess
import sys
import sysconfig
import tempfile
import threading
from typing import Any
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = REPO_ROOT / ".bench"
RESULTS_JSON = REPO_ROOT / "results" / "bench.json"
DOCS_MD = REPO_ROOT / "docs" / "benchmarks.md"
SCRIPTS_DIR = Path(sysconfig.get_path("scripts"))
PYTHON_VERSION = "3.15"
DEFAULT_TIMEOUT = 600.0

CONFIG_RULE = (
    "Project checker configs are ignored. Every run uses an explicit config "
    "file for the checker (ty.toml, pyrefly.toml, mypy.ini, pyrightconfig.json) "
    "written to a fresh temporary directory that is also the working directory. "
    "The file is empty except for paths: Pyrefly's lists the files to check, and "
    "Pyright's adds the import root to extraPaths. So each checker runs with its "
    "own defaults plus the benchmark's flags: the project's venv as the Python "
    "environment, Python 3.15, the project's import root as an extra search path "
    "(mypy finds it on its own), and "
    "Pyrefly's `default` preset (its no-config fallback, `basic`, skips "
    "unannotated function bodies). A project's own settings (for example "
    "black's [tool.mypy] strict options) would make the checkers do different "
    "amounts of work, and most projects configure only one checker."
)


# --------------------------------------------------------------------------
# Projects


@dataclass(frozen=True)
class Project:
    name: str
    size: str
    repo: str
    ref: str  # human-readable tag; the SHA is what gets checked out
    sha: str
    source_dir: str  # directory every checker checks, relative to the clone
    import_root: str  # directory the project's own imports resolve from
    requirements: tuple[str, ...]  # runtime deps, pinned (wheels only)
    note: str = ""

    @property
    def clone(self) -> Path:
        return BENCH_DIR / self.name

    @property
    def venv(self) -> Path:
        return BENCH_DIR / f"{self.name}-venv"

    @property
    def venv_python(self) -> Path:
        return self.venv / "bin" / "python"

    @property
    def source(self) -> Path:
        return self.clone / self.source_dir

    @property
    def root(self) -> Path:
        return self.clone / self.import_root


PROJECTS: dict[str, Project] = {
    p.name: p
    for p in (
        Project(
            name="black",
            size="small",
            repo="https://github.com/psf/black",
            ref="26.12.0",
            sha="d90b523343f036139c25bec90a5f3cc13945b33f",
            source_dir="src",
            import_root="src",
            requirements=(
                # [project.dependencies] plus the `d` extra (aiohttp) so blackd resolves.
                "aiohappyeyeballs==2.7.1",
                "aiohttp==3.14.5",
                "aiosignal==1.4.0",
                "attrs==26.1.0",
                "click==8.5.1",
                "frozenlist==1.8.0",
                "idna==3.22",
                "multidict==7.2.1",
                "mypy-extensions==1.2.0",
                "packaging==26.4",
                "pathspec==1.1.1",
                "platformdirs==4.15.0",
                "propcache==0.5.4",
                "pytokens==0.4.1",
                "yarl==1.25.1",
            ),
            note="src/ (black, blackd, blib2to3); extensively annotated, mypy-strict upstream",
        ),
        Project(
            name="rich",
            size="medium",
            repo="https://github.com/Textualize/rich",
            ref="v15.0.0",
            sha="6ac483cbea39cab124dfd3483bba70ffafb71050",
            source_dir="rich",
            import_root=".",
            requirements=(
                # [tool.poetry.dependencies]; the optional ipywidgets extra is left out.
                "markdown-it-py==4.3.0",
                "mdurl==0.1.2",
                "pygments==2.21.0",
            ),
            note="rich/ package; extensively annotated, mypy-strict upstream",
        ),
        Project(
            name="django",
            size="large",
            repo="https://github.com/django/django",
            ref="6.1.4",
            sha="839abf0081a919cce3b73c11830df1a3482f2443",
            source_dir="django",
            import_root=".",
            requirements=(
                # [project.dependencies]; optional backends (psycopg, Pillow, ...) are left out.
                "asgiref==3.13.0",
                "sqlparse==0.6.1",
            ),
            note="django/ package; mostly unannotated",
        ),
    )
}


def count_source_files(directory: Path) -> int:
    return sum(
        1
        for p in directory.rglob("*")
        if p.suffix in {".py", ".pyi"} and "__pycache__" not in p.parts and p.is_file()
    )


def run_setup_cmd(argv: list[str], **kwargs: Any) -> None:
    print("  $", " ".join(argv), flush=True)
    subprocess.run(argv, check=True, **kwargs)


def uv_argv() -> list[str]:
    """`sfw uv` when Socket Firewall is installed, plain `uv` otherwise."""
    if shutil.which("sfw"):
        return ["sfw", "uv"]
    print("  warning: sfw not found; installing with plain uv", file=sys.stderr)
    return ["uv"]


def setup_project(project: Project) -> None:
    print(f"[setup] {project.name} @ {project.ref} ({project.sha[:12]})", flush=True)
    BENCH_DIR.mkdir(exist_ok=True)
    head = None
    if (project.clone / ".git").is_dir():
        head = subprocess.run(
            ["git", "-C", str(project.clone), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
        ).stdout.strip()
    if head != project.sha:
        if project.clone.exists():
            shutil.rmtree(project.clone)
        run_setup_cmd(["git", "init", "-q", str(project.clone)])
        run_setup_cmd(
            ["git", "-C", str(project.clone), "fetch", "-q", "--depth", "1", project.repo, project.sha]
        )
        run_setup_cmd(
            [
                "git",
                "-C",
                str(project.clone),
                "-c",
                "advice.detachedHead=false",
                "checkout",
                "-q",
                "FETCH_HEAD",
            ]
        )
    if not project.venv_python.exists():
        run_setup_cmd([*uv_argv(), "venv", "-q", "--python", PYTHON_VERSION, str(project.venv)])
    run_setup_cmd(
        [
            *uv_argv(),
            "pip",
            "install",
            "-q",
            "--only-binary",
            ":all:",
            "--python",
            str(project.venv_python),
            *project.requirements,
        ]
    )


# --------------------------------------------------------------------------
# Checkers


@dataclass
class Invocation:
    argv: list[str]
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class Parsed:
    files: int | None
    diagnostics: int | None
    errors: int | None = None
    warnings: int | None = None


@dataclass(frozen=True)
class Checker:
    name: str
    exe: str
    default: bool
    build: Callable[[Project, Path], Invocation]  # (project, fresh tmp dir) -> argv
    parse: Callable[[str, str], Parsed]  # (stdout, stderr) -> counts
    ok_exit_codes: tuple[int, ...] = (0, 1)

    @property
    def path(self) -> Path:
        return SCRIPTS_DIR / self.exe


def _int(m: re.Match[str] | None, group: int = 1) -> int | None:
    return int(m.group(group)) if m else None


def build_ty(project: Project, tmp: Path) -> Invocation:
    cfg = tmp / "ty.toml"
    cfg.write_text("")
    return Invocation(
        [
            str(SCRIPTS_DIR / "ty"),
            "check",
            "-v",  # logs "Indexed N file(s)", the only file count ty prints
            "--config-file",
            str(cfg),
            "--python",
            str(project.venv),
            "--python-version",
            PYTHON_VERSION,
            "--extra-search-path",
            str(project.root),
            "--no-respect-ignore-files",
            "--output-format",
            "concise",
            str(project.source),
        ]
    )


def parse_ty(out: str, err: str) -> Parsed:
    errors = len(re.findall(r"^\S.*:\d+:\d+: error\[", out, re.M))
    warnings = len(re.findall(r"^\S.*:\d+:\d+: warning\[", out, re.M))
    found = re.search(r"^Found (\d+) diagnostics?", out + err, re.M)
    if found:
        diags = int(found.group(1))
    elif "All checks passed" in out + err:
        diags = 0
    else:
        diags = None
    files = _int(re.search(r"Indexed (\d+) file", err))
    return Parsed(files, diags, errors, warnings)


def build_pyrefly(project: Project, tmp: Path) -> Invocation:
    # Pyrefly checks what the config includes; its default excludes skip hidden
    # directories such as .bench/, so the excludes are replaced outright.
    cfg = tmp / "pyrefly.toml"
    cfg.write_text(
        f"project-includes = [{json.dumps(str(project.source))}]\n"
        'project-excludes = ["**/__pycache__"]\n'
    )
    return Invocation(
        [
            str(SCRIPTS_DIR / "pyrefly"),
            "check",
            "-v",  # logs "Checking N files"
            "-c",
            str(cfg),
            "--disable-project-excludes-heuristics",
            "--use-ignore-files=false",
            "--preset",
            "default",
            "--python-interpreter-path",
            str(project.venv_python),
            "--python-version",
            PYTHON_VERSION,
            "--search-path",
            str(project.root),
            "--output-format",
            "min-text",
        ]
    )


def parse_pyrefly(out: str, err: str) -> Parsed:
    errors = len(re.findall(r"^\s*ERROR ", out, re.M))
    warnings = len(re.findall(r"^\s*WARN ", out, re.M))
    summary = re.search(r"INFO (\d+) errors?(?: \((\d+) warnings?)?", err)
    if summary:
        errors = int(summary.group(1))
        warnings = int(summary.group(2) or 0)
    elif "No errors" in err:
        errors, warnings = 0, 0
    files = _int(re.search(r"Checking (\d+) files", err))
    return Parsed(files, errors + warnings, errors, warnings)


def build_mypy_like(exe: str, extra: list[str]) -> Callable[[Project, Path], Invocation]:
    def build(project: Project, tmp: Path) -> Invocation:
        cfg = tmp / "mypy.ini"
        cfg.write_text("")
        return Invocation(
            [
                str(SCRIPTS_DIR / exe),
                *extra,
                "--config-file",
                str(cfg),
                "--python-executable",
                str(project.venv_python),
                "--python-version",
                PYTHON_VERSION,
                *(
                    # mypy finds the project's own modules by crawling __init__.py
                    # files up from the checked directory; Zuban takes the path.
                    ["--extra-search-path", str(project.root)] if exe == "zuban" else []
                ),
                str(project.source),
            ]
        )

    return build


def parse_mypy_like(out: str, err: str) -> Parsed:
    text = out + err
    found = re.search(r"Found (\d+) errors? in \d+ files? \(checked (\d+) source files?\)", text)
    if found:
        return Parsed(int(found.group(2)), int(found.group(1)), int(found.group(1)), 0)
    ok = re.search(r"Success: no issues found in (\d+) source files?", text)
    if ok:
        return Parsed(int(ok.group(1)), 0, 0, 0)
    return Parsed(None, None)


def build_pyright_like(exe: str) -> Callable[[Project, Path], Invocation]:
    def build(project: Project, tmp: Path) -> Invocation:
        cfg = tmp / "pyrightconfig.json"
        cfg.write_text(json.dumps({"extraPaths": [str(project.root)]}))
        return Invocation(
            [
                str(SCRIPTS_DIR / exe),
                "--outputjson",
                "-p",
                str(cfg),
                "--pythonpath",
                str(project.venv_python),
                "--pythonversion",
                PYTHON_VERSION,
                str(project.source),
            ],
            # --outputjson already skips the PyPI wrapper's version check; belt and braces.
            env={"PYRIGHT_PYTHON_IGNORE_WARNINGS": "1"},
        )

    return build


def parse_pyright_like(out: str, err: str) -> Parsed:
    try:
        summary = json.loads(out)["summary"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return Parsed(None, None)
    errors, warnings = summary["errorCount"], summary["warningCount"]
    return Parsed(summary["filesAnalyzed"], errors + warnings, errors, warnings)


CHECKERS: dict[str, Checker] = {
    c.name: c
    for c in (
        Checker("ty", "ty", True, build_ty, parse_ty),
        Checker("pyrefly", "pyrefly", True, build_pyrefly, parse_pyrefly),
        Checker(
            "mypy",
            "mypy",
            True,
            # /dev/null as the cache dir: no cache is read or written (documented mypy idiom).
            build_mypy_like("mypy", ["--no-incremental", "--cache-dir", "/dev/null"]),
            parse_mypy_like,
        ),
        Checker("pyright", "pyright", True, build_pyright_like("pyright"), parse_pyright_like),
        # `zuban check` in its default (non-mypy-compatible) mode; it keeps no disk cache.
        Checker("zuban", "zuban", True, build_mypy_like("zuban", ["check"]), parse_mypy_like),
        Checker(
            "basedpyright",
            "basedpyright",
            False,
            build_pyright_like("basedpyright"),
            parse_pyright_like,
        ),
    )
}


def checker_version(checker: Checker) -> tuple[str, float]:
    """The first line of `<checker> --version`, and the fastest of 3 runs of it
    (process startup cost, which matters most for the PyPI Pyright wrapper)."""
    walls: list[float] = []
    output = ""
    for _ in range(3):
        start = time.perf_counter()
        proc = subprocess.run(
            [str(checker.path), "--version"],
            capture_output=True,
            text=True,
            timeout=120,
            env=clean_env({"PYRIGHT_PYTHON_IGNORE_WARNINGS": "1"}),
        )
        walls.append(time.perf_counter() - start)
        output = proc.stdout or proc.stderr
    lines = output.strip().splitlines()
    return (lines[0].strip() if lines else "unknown"), round(min(walls), 4)


# --------------------------------------------------------------------------
# Running


@dataclass
class RunResult:
    wall: float
    max_rss_bytes: int | None
    exit_code: int
    timed_out: bool
    stdout: str
    stderr: str


def clean_env(extra: dict[str, str]) -> dict[str, str]:
    env = dict(os.environ)
    # `uv run` exports VIRTUAL_ENV for the benchmark's own venv; drop it (and
    # similar) so no checker picks it up instead of the project venv passed by flag.
    for key in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH", "MYPYPATH", "PYTHONHOME"):
        env.pop(key, None)
    env.update(extra)
    return env


def run_once(checker: Checker, project: Project, timeout: float) -> RunResult:
    with tempfile.TemporaryDirectory(prefix=f"bench-{checker.name}-") as tmp_s:
        tmp = Path(tmp_s)
        inv = checker.build(project, tmp)
        out_path, err_path = tmp / "stdout.txt", tmp / "stderr.txt"
        with out_path.open("wb") as out_f, err_path.open("wb") as err_f:
            start = time.perf_counter()
            proc = subprocess.Popen(
                inv.argv,
                cwd=tmp,
                env=clean_env(inv.env),
                stdin=subprocess.DEVNULL,
                stdout=out_f,
                stderr=err_f,
                start_new_session=True,  # own process group, so a timeout kills node too
            )
            timed_out = threading.Event()

            def kill() -> None:
                timed_out.set()
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

            timer = threading.Timer(timeout, kill)
            timer.start()
            try:
                # wait4 returns this child's rusage (including children it waited
                # for, such as Pyright's node process), so max RSS is per run.
                _, wait_status, rusage = os.wait4(proc.pid, 0)
            finally:
                timer.cancel()
            wall = time.perf_counter() - start
            proc.returncode = os.waitstatus_to_exitcode(wait_status)
        # ru_maxrss is in bytes on macOS and kilobytes on Linux.
        rss = rusage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
        return RunResult(
            wall=wall,
            max_rss_bytes=rss,
            exit_code=proc.returncode,
            timed_out=timed_out.is_set(),
            stdout=out_path.read_text(errors="replace"),
            stderr=err_path.read_text(errors="replace"),
        )


def failure_reason(checker: Checker, result: RunResult, parsed: Parsed) -> str | None:
    if result.timed_out:
        return f"timed out after {result.wall:.1f} s"
    if result.exit_code not in checker.ok_exit_codes:
        return f"exit code {result.exit_code} (crash or usage error)"
    if parsed.files is None:
        return "could not read the number of files checked from the output"
    if parsed.files == 0:
        return "zero files checked"
    if parsed.diagnostics is None:
        return "could not read the diagnostic count from the output"
    return None


def tail(text: str, n: int = 15) -> str:
    return "\n".join(text.strip().splitlines()[-n:])


def bench_pair(checker: Checker, project: Project, runs: int, timeout: float) -> dict[str, Any]:
    label = f"{checker.name} on {project.name}"
    print(f"[bench] {label}: warm-up", flush=True)
    warm = run_once(checker, project, timeout)
    parsed = checker.parse(warm.stdout, warm.stderr)
    entry: dict[str, Any] = {
        "exit_code": warm.exit_code,
        "files_checked": parsed.files,
        "diagnostics": parsed.diagnostics,
        "errors": parsed.errors,
        "warnings": parsed.warnings,
        "warmup_seconds": round(warm.wall, 4),
    }
    reason = failure_reason(checker, warm, parsed)
    if reason:
        print(f"[bench] {label}: FAILED ({reason})", file=sys.stderr)
        print(tail(warm.stderr or warm.stdout), file=sys.stderr)
        entry.update(
            status="failed",
            failure=reason,
            output_tail=tail(warm.stderr) + "\n---\n" + tail(warm.stdout),
        )
        return entry

    walls: list[float] = []
    rss: list[int] = []
    for i in range(runs):
        r = run_once(checker, project, timeout)
        p = checker.parse(r.stdout, r.stderr)
        reason = failure_reason(checker, r, p)
        if reason:
            print(f"[bench] {label}: run {i + 1} FAILED ({reason})", file=sys.stderr)
            entry.update(status="failed", failure=f"timed run {i + 1}: {reason}")
            return entry
        if (r.exit_code, p.diagnostics, p.files) != (warm.exit_code, parsed.diagnostics, parsed.files):
            print(f"[bench] {label}: run {i + 1} output differs from warm-up", file=sys.stderr)
            entry.setdefault("inconsistent_runs", []).append(
                {"run": i + 1, "exit_code": r.exit_code, "diagnostics": p.diagnostics, "files": p.files}
            )
        walls.append(r.wall)
        if r.max_rss_bytes:
            rss.append(r.max_rss_bytes)
        print(f"[bench] {label}: run {i + 1}/{runs} {r.wall:.3f} s", flush=True)

    entry.update(
        status="ok",
        runs=len(walls),
        seconds={
            "min": round(min(walls), 4),
            "median": round(statistics.median(walls), 4),
            "max": round(max(walls), 4),
            "all": [round(w, 4) for w in walls],
        },
        max_rss_mib=round(max(rss) / 2**20, 1) if rss else None,
    )
    return entry


# --------------------------------------------------------------------------
# Machine info


def sh(*argv: str) -> str:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def machine_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "platform": platform.platform(),
        "arch": platform.machine(),
        "cpu_count_logical": os.cpu_count(),
    }
    if sys.platform == "darwin":
        mem = sh("sysctl", "-n", "hw.memsize")
        info.update(
            chip=sh("sysctl", "-n", "machdep.cpu.brand_string"),
            cores_physical=int(sh("sysctl", "-n", "hw.physicalcpu") or 0) or None,
            cores_performance=int(sh("sysctl", "-n", "hw.perflevel0.physicalcpu") or 0) or None,
            cores_efficiency=int(sh("sysctl", "-n", "hw.perflevel1.physicalcpu") or 0) or None,
            memory_gib=round(int(mem) / 2**30) if mem else None,
            os=f"macOS {sh('sw_vers', '-productVersion')} ({sh('sw_vers', '-buildVersion')})",
            power_source=(sh("pmset", "-g", "batt").splitlines() or [""])[0].replace("Now drawing from ", "").strip("'"),
        )
    else:
        info.update(chip=platform.processor(), os=platform.platform())
    return info


# --------------------------------------------------------------------------
# Rendering


def fmt_s(x: float) -> str:
    return f"{x:.2f}" if x >= 0.1 else f"{x:.3f}"


def render_markdown(data: dict[str, Any]) -> str:
    projects = data["projects"]
    checkers = data["checkers"]
    results = data["results"]
    m = data["machine"]
    lines: list[str] = []
    w = lines.append

    w("# Type checker benchmarks")
    w("")
    w(
        "<!-- Generated by scripts/bench.py from results/bench.json. "
        "Don't edit by hand: rerun `uv run scripts/bench.py --render-only`. -->"
    )
    w("")
    w(
        "Wall-clock time for one cold, full-project command-line check of each project "
        "by each checker, measured on one machine. Every checker checks the same source "
        "directory and resolves imports against the same per-project virtual environment "
        f"(Python {data['python_version']}). Each cell is the median of "
        f"{data['runs']} timed run{'s' if data['runs'] != 1 else ''} after one untimed "
        "warm-up run; no checker keeps a cache between runs."
    )
    w("")
    w("To reproduce on your machine:")
    w("")
    w("```sh")
    w("uv sync")
    w("uv run scripts/bench.py            # clones into .bench/, then times every checker")
    w("uv run scripts/bench.py --render-only   # rebuild this page from results/bench.json")
    w("```")
    w("")
    w(f"Measured {data['date']}. Command: `{data['command']}`.")
    w("")

    # Combined table
    w("## Median wall time")
    w("")
    w("Seconds, with the multiple of the fastest checker on that project in parentheses.")
    w("")
    header = "| Checker | " + " | ".join(
        f"{p} ({projects[p]['size']}, {projects[p]['files']} files)" for p in projects
    ) + " |"
    w(header)
    w("|---|" + "---:|" * len(projects))
    fastest = {}
    for p in projects:
        meds = [
            results[c][p]["seconds"]["median"]
            for c in checkers
            if results.get(c, {}).get(p, {}).get("status") == "ok"
        ]
        fastest[p] = min(meds) if meds else None
    for c in checkers:
        cells = []
        for p in projects:
            r = results.get(c, {}).get(p)
            if not r:
                cells.append("not run")
            elif r["status"] != "ok":
                cells.append("failed")
            else:
                med = r["seconds"]["median"]
                rel = med / fastest[p] if fastest[p] else 0
                cells.append(f"{fmt_s(med)} ({rel:.1f}x)")
        w(f"| {c} | " + " | ".join(cells) + " |")
    w("")

    # Detail tables
    w("## Detail per project")
    w("")
    w(
        "Diagnostics are errors plus warnings as each checker reports them, with its "
        "default rules; exit code 1 means the checker reported errors (for ty, errors or "
        "warnings), not that it failed."
    )
    for p, pinfo in projects.items():
        w("")
        w(f"### {p}")
        w("")
        w(
            f"[{pinfo['repo'].removeprefix('https://github.com/')}]({pinfo['repo']}) "
            f"{pinfo['ref']} (`{pinfo['sha'][:12]}`), checking `{pinfo['source_dir']}/` "
            f"({pinfo['files']} .py/.pyi files). {pinfo['note']}."
        )
        w("")
        w("| Checker | Min s | Median s | Max s | Max RSS MiB | Exit | Files checked | Diagnostics |")
        w("|---|---:|---:|---:|---:|---:|---:|---:|")
        for c in checkers:
            r = results.get(c, {}).get(p)
            if not r:
                continue
            if r["status"] != "ok":
                w(f"| {c} | failed: {r['failure']} | | | | {r['exit_code']} | {r['files_checked'] if r['files_checked'] is not None else ''} | {r['diagnostics'] if r['diagnostics'] is not None else ''} |")
                continue
            s = r["seconds"]
            rss = r.get("max_rss_mib")
            w(
                f"| {c} | {fmt_s(s['min'])} | {fmt_s(s['median'])} | {fmt_s(s['max'])} | "
                f"{rss if rss is not None else ''} | {r['exit_code']} | {r['files_checked']} | {r['diagnostics']} |"
            )
    w("")

    w("## Machine and versions")
    w("")
    cores = m.get("cores_physical")
    core_detail = (
        f" ({m['cores_performance']} performance, {m['cores_efficiency']} efficiency)"
        if m.get("cores_performance") and m.get("cores_efficiency")
        else ""
    )
    w(f"- Machine: {m.get('chip')}, {cores} cores{core_detail}, {m.get('memory_gib')} GiB RAM, {m.get('os')}")
    if m.get("power_source"):
        w(f"- Power source during the run: {m['power_source']}")
    w(f"- Python {data['python_version']} (project venvs: {data['venv_python']})")
    startup = data.get("version_command_seconds", {})
    for c, v in checkers.items():
        extra = f" (`--version` takes {fmt_s(startup[c])} s: startup cost)" if c in startup else ""
        w(f"- {c}: `{v}`{extra}")
    w("")

    w("## How each checker is run")
    w("")
    w(data["config_rule"])
    w("")
    w("Commands, with `<src>` the checked directory, `<root>` the import root, `<venv>` the project venv and `<tmp>` a fresh temporary directory (the working directory):")
    w("")
    for c, cmd in data["commands"].items():
        if c in checkers:
            w(f"- {c}: `{cmd}`")
            if c == "pyrefly":
                w('  (`<tmp>/pyrefly.toml` holds `project-includes = ["<src>"]` and `project-excludes = ["**/__pycache__"]`: Pyrefly\'s default excludes skip hidden directories such as `.bench/`)')
            if c in ("pyright", "basedpyright"):
                w('  (`<tmp>/pyrightconfig.json` holds `{"extraPaths": ["<root>"]}`)')
    w("")

    w("## Caveats")
    w("")
    w("- One machine, one sitting. Absolute times vary with hardware, power state and background load; compare the ratios, and rerun on your own machine before relying on a number.")
    w("- Cold command-line runs only. Nothing here measures language-server responsiveness, incremental rechecks, or mypy's and Zuban's daemon or cache modes; mypy runs with its cache disabled, which is slower than a warm mypy cache.")
    w("- Pyright runs through the PyPI wrapper (`pyright` from pip), so its time includes the wrapper's Python and Node.js startup, as it would for a user who installs it that way (see the `--version` startup times above). ty and Pyrefly run with `-v` because only their verbose logs report how many files they checked.")
    w("- Zuban runs `zuban check` in its default mode, not its mypy-compatible mode (`zuban mypy`).")
    w("- Diagnostic counts differ because the checkers check different things: different default rules, inference of unannotated code, and handling of missing third-party stubs. A higher count is not more bugs found. Files checked can differ too (for example how a `.py` and `.pyi` pair is counted).")
    w("- Each project is checked with its runtime dependencies, plus aiohttp for black so that blackd resolves; other optional dependencies (django's database drivers, rich's ipywidgets) are not installed. A checker can still type their imports from stubs it bundles (Pyrefly and Pyright do for some), so missing packages don't affect every checker the same way.")
    w("- Projects' own checker configs are ignored (see above), so the results don't reflect how each project configures its checker.")
    w("")
    return "\n".join(lines)


def command_template(checker: Checker) -> str:
    """The command a checker runs, with placeholders for the project and temp dir.

    Builds a real invocation for a placeholder project in a throwaway temp dir
    (builders may write a config file there), then replaces the concrete paths.
    """
    placeholder = Project(
        name="<name>",
        size="",
        repo="",
        ref="",
        sha="",
        source_dir="<src>",
        import_root="<root>",
        requirements=(),
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        inv = checker.build(placeholder, Path(tmp_dir))
        argv = [checker.exe, *inv.argv[1:]]
        text = " ".join(argv)
        for concrete, shown in ((tmp_dir, "<tmp>"), (str(BENCH_DIR), ".bench")):
            text = text.replace(concrete, shown)
    return text


# --------------------------------------------------------------------------
# CLI


def parse_list(value: str, known: dict[str, Any]) -> list[str]:
    names = [v.strip() for v in value.split(",") if v.strip()]
    unknown = [n for n in names if n not in known]
    if unknown:
        raise SystemExit(f"unknown name(s): {', '.join(unknown)}; choose from {', '.join(known)}")
    return names


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=5, help="timed runs per checker and project (default 5)")
    ap.add_argument("--projects", default=",".join(PROJECTS), help=f"comma-separated subset of: {', '.join(PROJECTS)}")
    ap.add_argument(
        "--checkers",
        default=",".join(c.name for c in CHECKERS.values() if c.default),
        help=f"comma-separated subset of: {', '.join(CHECKERS)} (basedpyright is off by default)",
    )
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="seconds per run before it counts as a failure (default 600)")
    ap.add_argument("--setup-only", action="store_true", help="clone projects and build their venvs, then stop")
    ap.add_argument("--render-only", action="store_true", help="rebuild docs/benchmarks.md from results/bench.json")
    ap.add_argument("--skip-setup", action="store_true", help="don't refresh clones and venvs before timing")
    args = ap.parse_args()

    if args.render_only:
        data = json.loads(RESULTS_JSON.read_text())
        DOCS_MD.write_text(render_markdown(data))
        print(f"wrote {DOCS_MD.relative_to(REPO_ROOT)}")
        return 0

    if args.runs < 1:
        raise SystemExit("--runs must be at least 1")
    projects = [PROJECTS[n] for n in parse_list(args.projects, PROJECTS)]
    checkers = [CHECKERS[n] for n in parse_list(args.checkers, CHECKERS)]
    missing = [str(c.path) for c in checkers if not c.path.exists()]
    if missing:
        raise SystemExit(f"checker executables not found (run `uv sync`): {', '.join(missing)}")

    if not args.skip_setup:
        for p in projects:
            setup_project(p)
    if args.setup_only:
        return 0

    version_info = {c.name: checker_version(c) for c in checkers}
    venv_python = sh(str(projects[0].venv_python), "-c", "import sys; print(sys.version.split()[0])")
    results: dict[str, dict[str, Any]] = {c.name: {} for c in checkers}
    for p in projects:
        for c in checkers:
            results[c.name][p.name] = bench_pair(c, p, args.runs, args.timeout)

    data = {
        "schema": 1,
        "date": dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "command": "uv run scripts/bench.py " + " ".join(sys.argv[1:]),
        "runs": args.runs,
        "warmup_runs": 1,
        "timeout_seconds": args.timeout,
        "python_version": PYTHON_VERSION,
        "venv_python": venv_python,
        "machine": machine_info(),
        "checkers": {name: v for name, (v, _) in version_info.items()},
        "version_command_seconds": {name: s for name, (_, s) in version_info.items()},
        "config_rule": CONFIG_RULE,
        "commands": {c.name: command_template(c) for c in checkers},
        "projects": {
            p.name: {
                "size": p.size,
                "repo": p.repo,
                "ref": p.ref,
                "sha": p.sha,
                "source_dir": p.source_dir,
                "import_root": p.import_root,
                "files": count_source_files(p.source),
                "requirements": list(p.requirements),
                "note": p.note,
            }
            for p in projects
        },
        "results": results,
    }
    RESULTS_JSON.parent.mkdir(exist_ok=True)
    RESULTS_JSON.write_text(json.dumps(data, indent=2) + "\n")
    DOCS_MD.write_text(render_markdown(data))
    print(f"wrote {RESULTS_JSON.relative_to(REPO_ROOT)} and {DOCS_MD.relative_to(REPO_ROOT)}")
    failed = [f"{c}/{p}" for c, per in results.items() for p, r in per.items() if r["status"] != "ok"]
    if failed:
        print(f"failures: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
