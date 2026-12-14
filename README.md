# Comparing Python type checkers

Astral's ty and Meta's Pyrefly, with mypy, Pyright and Zuban alongside. Each checker runs on the same small cases, and the results are recorded and rendered into the docs, so every claim about what a checker reports can be rerun.

- [Comparison](docs/type-checker-comparison.md): the write-up, with generated result tables.
- [All results](docs/results.md): every case against every checker and configuration (generated).
- [Benchmarks](docs/benchmarks.md): cold full-project check times on one machine (generated).
- [December 2026 audit](docs/2026-12-14-update-audit.md): what changed since the January 2026 version.

<!-- typecompare:versions -->
Results recorded 2026-12-14 on Python 3.15.

| Column | Version | Settings |
|---|---|---|
| ty | ty 1.4.0 (d4c667b08 2026-12-10) | defaults |
| Pyrefly | pyrefly 1.5.3 | `default` preset |
| mypy | mypy 2.4.1 (compiled: yes) | defaults |
| Pyright | pyright 1.1.414 | defaults (`standard` mode) |
| Zuban | zuban 0.11.2 | defaults (`zuban check`) |
| ty + return inference | ty 1.4.0 (d4c667b08 2026-12-10) | `analysis.return-type-inference = "always"` |
| Pyrefly basic preset | pyrefly 1.5.3 | `basic` preset (what Pyrefly uses when it finds no configuration) |
| Zuban mypy mode | zuban 0.11.2 | `zuban mypy` (mypy-compatible mode) |
| basedpyright | basedpyright 1.40.2 | defaults (`recommended` mode); in maintenance mode since 2026-11-24 |
<!-- /typecompare -->

## Running it

Requires [uv](https://docs.astral.sh/uv/). The checkers are pinned in `pyproject.toml`.

```bash
uv sync
uv run typecompare show                   # run the core checkers on every case and print tables
uv run typecompare show d2_container_inference --checkers all
uv run pytest                             # unit tests, plus a check that results match the snapshot
uv run typecompare snapshot               # rerun everything, rewrite results/snapshot.json and the docs
uv run scripts/bench.py                   # benchmark (clones projects into .bench/ on first run)
```

## Layout

- `cases/`: one file per case. `# reveal: <label>` marks a `reveal_type` line to record; `# probe: <label>` marks a line whose errors to record.
- `src/python_type_checking_tool_comparison/`: the `typecompare` runner (checker definitions in `checkers.py`).
- `results/snapshot.json`: what the pinned checkers report. `uv run pytest` fails when it no longer matches.
- `docs/`: generated blocks (`<!-- typecompare:... -->`) are rewritten by `typecompare render`; edit the prose around them.

## Updating the checkers

1. Bump the pins in `pyproject.toml` and run `uv sync`.
2. Run `uv run pytest`. A failing snapshot test prints what changed.
3. Run `uv run typecompare snapshot`, review the diff of `results/snapshot.json` and the docs, and update the prose where a result changed.

## Docs

### Astral

- [uv llms.txt](https://docs.astral.sh/uv/llms.txt)
- [ty docs](https://docs.astral.sh/ty/) and [ty llms.txt](https://docs.astral.sh/ty/llms.txt)
- [ty 1.0 announcement](https://astral.sh/blog/ty-1.0)

### Pyrefly

- [Pyrefly docs](https://pyrefly.org/en/docs/)
- [Pyrefly llms.txt](https://pyrefly.org/llms.txt)
