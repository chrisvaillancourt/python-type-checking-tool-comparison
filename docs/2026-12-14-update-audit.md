# Update audit, 2026-12-14

> **Status:** most of the updates this audit recommends were made the same day. Two were done differently: the benchmark (`scripts/bench.py`) times runs with `time.perf_counter()` rather than `hyperfine` and measures cold runs only, and the generated tables carry the date the results were recorded rather than a date per table. The comparison now lives in [`type-checker-comparison.md`](type-checker-comparison.md), its tables are generated from [`results/snapshot.json`](../results/snapshot.json) by `typecompare`, and the demos became `cases/`. This file is kept as the record of what was wrong with the January version; paths below that mention `demos/` or `pyrefly-vs-ty-comparison.md` refer to the old layout.

An audit of `docs/pyrefly-vs-ty-comparison.md` and its demos against the type checkers as they stand on 2026-12-14. The comparison was written in January 2026 against ty 0.0.8+ and Pyrefly 0.42+, and the project was set up on 2026-02-03 with ty 0.0.14 and Pyrefly 0.51.0. This file lists what changed, re-runs every snippet in the doc, and recommends updates.

## What this project is

A reference comparison of Astral's ty and Meta's Pyrefly, with mypy and Pyright as reference columns. It has two parts:

- `docs/pyrefly-vs-ty-comparison.md`: an essay on the two tools' philosophies (Pyrefly's aggressive inference vs. ty's "gradual guarantee"), six behavioral "divergences", narrowing, error messages, config, framework support, conformance, performance, and a "when to choose which" guide.
- `src/python_type_checking_tool_comparison/demos/`: five demo files, one per divergence 1–5, meant to be run through the type checkers (as plain Python they raise `NameError` on `reveal_type`). Their docstrings say "Document claims", meaning they were written to test the essay's claims. Divergence 6 and the later sections have no demo.

## Parts of the doc that were wrong when written

Not everything below is drift. Re-running the versions the doc named (ty 0.0.8, Pyrefly 0.42.0) and the old pins (ty 0.0.14, Pyrefly 0.51.0) shows several claims were already wrong in January: ty's D4 row, D6 case 2, "Pyrefly errors are single-line" (it already printed code frames), "only ty has intersections" (Pyrefly already revealed `A & B`), and `pyrefly autotype` (renamed `pyrefly infer` in 0.28). Re-check the rest of the essay with the same suspicion, not only the parts that look dated.

## What changed among the checkers

| Tool | Then (doc) | Now | Notes |
|---|---|---|---|
| ty | Beta, 0.0.8+ | **1.4.0** (1.0.0 on 2026-12-01) | Stable. Default checker at OpenAI; Astral announced on 2026-03-19 that it is joining OpenAI. Minor releases may add new errors (versioning policy). |
| Pyrefly | Beta, 0.42+ | **1.5.3** (1.0.0 on 2026-05-12) | Stable. Monthly minor releases. Repository moved to `github.com/pyrefly-org/pyrefly` (old URLs redirect). Google replaced pytype with Pyrefly (Oct 2026). Pylance can use Pyrefly as its diagnostics engine through the new Type Server Protocol (Oct 2026). |
| mypy | reference column | **2.4.1** | 2.0 on 2026-05-06. Ruff-based native parser is the default since 2.4; parallel checking (`-n`) is no longer experimental. |
| Pyright | reference column | **1.1.414** (2026-09-10) | Maintained "with fewer people"; Eric Traut no longer full time (pyright discussion #11250). Releases have slowed. |
| Zuban | absent | **0.11.2** | Rust checker by David Halter (Jedi's author), AGPL-3.0. `zuban check` (default, Pyright-like inference) and `zuban mypy` (mypy-compatible). Near the top of the conformance suite. |
| basedpyright | absent | 1.40.2 | Maintenance mode since 2026-11-24; its author now recommends Pyrefly. |
| Pyre, pytype | n/a | archived | Pyre's README says it was replaced by Pyrefly; pytype's last supported Python is 3.12. |

## Re-run results

Every snippet in the doc was run under each checker on 2026-12-14, targeting Python 3.13. Pyrefly was run under the repo's `[tool.pyrefly]` config for the demos and with `--preset default` for the extra snippets (see "Pyrefly presets" below for why). Zuban ran in its default `zuban check` mode. The commands are listed at the end; the scratch runner used for this audit is not in the repository.

Legend: ✅ claim still holds, ❌ claim is wrong now, ⚠️ holds partly or needs rewording.

| Doc section | Doc says | ty 1.4.0 | Pyrefly 1.5.3 | mypy 2.4.1 | Pyright 1.1.414 | Zuban 0.11.2 | Status |
|---|---|---|---|---|---|---|---|
| D1 untyped class attr `attr = None`, then `= 1` | Pyrefly `None` + error; ty `Unknown \| None`, allowed | `None \| Unknown`, allowed | `Unknown \| None`, allowed | `None`, error | `None`, error | `Any \| None`, allowed | ❌ Pyrefly row. Right for Pyrefly 0.42.0, the version the doc named; wrong by 0.50.1 (2026-01-29). |
| D2 `[1, 2, 3]` then `.append("foo")` | ty `list[Unknown]`, allowed; Pyrefly `list[int]`, error | `list[str \| int]`, allowed at the append | `list[int]`, error | `list[int]`, error | `list[int]`, error | `list[int]`, error | ⚠️ Still a divergence, but ty's behavior is new (see below). |
| D3 return through `Any` | ty `Unknown`, allowed; Pyrefly `str`, error | `Unknown`, allowed | `str`, error | `Any`, allowed | `str`, error | `str`, error | ✅ By default. ty's opt-in `analysis.return-type-inference = "always"` gives `str` + error. |
| D4 `[1, "b", None].pop(1) * 2` | ty `Unknown`, allowed; Pyright `Unknown`, allowed | `int \| str \| None`, **error** | `int \| str \| None`, error | `object`, error | `Unknown`, allowed | `int \| str \| None`, error | ❌ ty row. ty 0.0.14 already errored. Now only Pyright allows it. |
| D5 `hasattr` + `@final` | ty `WithX`; others unchanged | `WithX` | `Other \| WithX (_.x: int \| Unknown)` | unchanged | unchanged | unchanged | ✅ |
| D5 `not isinstance` negation | ty `MyClass & ~MySubclass` | `MyClass & ~MySubclass` | `MyClass` | `MyClass` | `MyClass` | `MyClass` | ✅ |
| D5 "ty is the only checker with intersections" | | `isinstance(x: A, B)` → `A & B` | `A & B` | `<subclass of A and B>` | `<subclass of A and B>` | `<subclass of A and B>` | ⚠️ Pyrefly shows `A & B` (it already did at 0.42). Among these six checkers, ty is still the only one with negation types and the `@final` elimination. |
| D6 case 1 `C[int] = C()` then `c.x` | Pyrefly `int`; ty `Unknown` | `int` | `int` | `int` | `int` | `int` | ❌ Converged. |
| D6 case 2 bounded callable | Pyrefly `int`; ty error | `int` | `int` | `int` | `int` | `int` | ❌ ty returned `int` already at 0.0.14. |
| D6 variance `A[bool]` → `A[int]` | Pyrefly and ty error; mypy and Pyright allow | allowed | allowed | allowed | allowed | allowed | ❌ The snippet's `...` bodies trigger unrelated stub-body errors (`invalid-implicit-return-in-function-with-stub-body` in ty, `empty-body` in mypy and Zuban), and mypy and Zuban read the doc's `# mypy: ✅ No error` comment as an inline config option. With real bodies and no such comments every checker allows it, and every checker rejects an invariant `Box[bool]` → `Box[int]`. |
| Narrowing: tuple length | Pyrefly highlight | passes | passes | passes | passes | passes | ⚠️ Not distinctive any more (ty 0.0.14 failed it). Checked in isolation: the doc's block defines `describe` twice, which mypy, Zuban and Pyright report. |
| Narrowing: tagged union | Pyrefly highlight | passes | passes | passes | passes | passes | ⚠️ Not distinctive any more (ty 0.0.14 failed it). Same caveat. |
| Narrowing: `getattr(x, "flag")` → `Literal[True]` | Pyrefly highlight | fails | passes | fails | fails | fails | ✅ Still Pyrefly-only. |
| `Unknown` section | "Pyrefly doesn't make this distinction" | | reveals `Unknown \| None` | | | | ❌ Pyrefly shows `Unknown` in revealed types. |
| Error messages | Pyrefly is "traditional single-line" | in the default (full) output format, a secondary "Function defined here" span, as in 0.0.14 | code frame with a caret span; operator errors (D3's `a + 1`) also label each operand (`has type str`) | | | | ❌ Pyrefly already printed code frames at 0.42 and 0.51. Re-capture both samples. |
| Pyrefly config example | valid `pyrefly.toml` | | **fatal config error**: `missing-return-type` is not an error kind; `untyped-def-behavior` is deprecated | | | | ❌ |
| ty config example | valid | loads; rule names all still exist (an unknown rule warns, so this was checked) | | | | | ✅ But see exit codes below. |

basedpyright 1.40.2 revealed the same types as Pyright everywhere except D4, where it infers `int | str | None` and errors (`reportOptionalOperand`). It also reports extra errors Pyright doesn't (`reportUninitializedInstanceVariable` in D5, D6 case 1 and the `getattr` example) and extra strictness warnings.

### New behavior worth its own section

- **ty widens a container's element type from later method calls on the same name.** `b = [1, 2, 3]; b.append("foo")` reveals `list[str | int]` with no error at the append, but passing `b` to a `list[int]` parameter is an error. `d = []; d.append(1)` reveals `list[int]`. The tracking is limited: an append through an alias (`alias = b; alias.append("foo")`) or `b += ["foo"]` is not tracked and is reported as an error against `list[int]` (ruff PR #25279 lists these limits). Pyrefly infers `list[int]` from the literal's elements and errors at the append, as mypy and Pyright do; its `infer-with-first-use` setting only matters when the elements don't decide the type, as with `[]`. This replaces the doc's "Note" in D2, which predicted `list[int | Unknown]`.
- **ty and Pyrefly converged on unannotated attributes.** Both infer `attr = 1` as `int` and reject a later string. Both keep `None | Unknown` for an attribute initialized to `None`. ty stopped unioning `Unknown` into most unannotated attributes in 0.0.30; `None` and other non-literal singleton initializers remain exceptions. D1 now separates ty, Pyrefly and Zuban from mypy and Pyright, not ty from Pyrefly.
- **The gradual guarantee is now a set of defaults, not a fixed philosophy.** ty has opt-in `analysis.return-type-inference`, `analysis.strict-generic-narrowing` and `unsound-*` rules. Pyrefly 1.2 made `isinstance` on `Any` narrow to the class, which its release notes say gives up the gradual guarantee for more precise narrowing.

### Pyrefly presets change what "Pyrefly reports" means

Pyrefly 1.0 added presets (`off`, `basic`, `legacy`, `default`, `strict`); 1.1 added `all` and the `--preset` flag. With no `[tool.pyrefly]` or `pyrefly.toml`, Pyrefly migrates a nearby mypy or Pyright config, or else falls back to `basic`, which silences most checks. Outside a configured project, Pyrefly 1.5.3 reported **0 errors** for `add(1, "hello")`, and reported the error under `--preset default`. Any "Pyrefly reports X" claim must name the preset.

### ty exit codes

Since 0.0.52, `ty check` exits 1 when there are only warnings (`terminal.error-on-warning` defaults to true). A warning-only file exits 0 under ty 0.0.14 and 1 under 1.4.0. The doc's advice to "start with warnings, promote to errors" now needs `--exit-zero-on-warning` or `terminal.error-on-warning = false` to keep warnings non-blocking in CI.

## Updates needed in `docs/pyrefly-vs-ty-comparison.md`

By section:

1. **Background**: both are stable 1.x. Add the dates, ty's versioning policy, Pyrefly's monthly cadence and repository move, Astral joining OpenAI, Google's and Pylance's adoption of Pyrefly. "Both use Ruff's parser" should be re-checked, since mypy 2.4 also uses a Ruff-based parser now.
2. **Philosophy**: soften "the core divide". Both tools now converge on attributes and heterogeneous collections, and both expose knobs across the spectrum (ty's `analysis.*`, Pyrefly's presets, `infer-with-first-use`, `check-unannotated-defs`, `infer-return-types`).
3. **D1**: fix the Pyrefly row; reframe as ty/Pyrefly/Zuban vs mypy/Pyright; add the `attr = 1` case.
4. **D2**: new ty result and the "infer from all uses" explanation; drop the note.
5. **D3**: keep; add ty's opt-in setting.
6. **D4**: fix the ty row; reframe as "only Pyright lets it through"; add Zuban.
7. **D5**: keep; narrow the exclusivity claim to negation types and the `@final` elimination, since Pyrefly shows `A & B`.
8. **D6**: drop cases 1 and 2 and the variance case, or replace them with generics cases that still differ.
9. **Narrowing**: drop tuple length and tagged unions as Pyrefly highlights; keep `getattr`. Fix the duplicate `describe` definitions. `sys.platform` reachability is not ty-specific (mypy and Pyright do it too; not re-tested here).
10. **Error messages**: re-capture both samples from current output, in each tool's default format.
11. **Configuration**: rewrite the Pyrefly example (presets, `check-unannotated-defs`, `infer-return-types`, sub-configs). Note ty's renamed rules (for example `unresolved-import` → `import-not-found`, `empty-body` → `invalid-implicit-return-in-function-with-stub-body`), its exit-code change, and baselines in both tools (ty's is preview).
12. **Frameworks**: ty now has built-in attrs, Django (needs `django-stubs` ≥ 6.1.3) and Pydantic support; Pyrefly has Pydantic, Django, attrs, DataFrames (pandas, Polars, Narwhals) and partial SQLAlchemy. Neither has a plugin system. `pyrefly autotype` was renamed `pyrefly infer` in 0.28, before the doc was written. Ruff type-aware linting is still on ty's "what's next" list, not shipped.
13. **`Unknown` section**: fix the Pyrefly claim.
14. **Conformance**: replace the table (see below) and the "these numbers are misleading" paragraph, which defended a 15% score.
15. **Performance**: the cited "Edward Li's PyCon 2025 analysis" is a blog post (`blog.edward-li.com/tech/comparing-pyrefly-vs-ty/`) on ty 0.0.1-alpha.7. Replace with current numbers and label vendor benchmarks as such (see below).
16. **When to choose which**: rewrite. Some bullets no longer separate the tools (built-in Pydantic and Django, path-specific overrides). Two still do but need new wording: conformance (145 vs. 137 passing files, a much smaller gap than 58% vs. 15%) and automatic annotation (`pyrefly infer` adds `-> str` to D3's function; ty's `--fix` adds no annotations).
17. **Add sources**: the doc cites nothing. Add links, a "last verified" date, and the versions tested.

### Current conformance (python/typing main at commit 80b3583, 2026-12-08 UTC; 146 test files)

| Checker (version in results) | Pass | Partial | Unsupported |
|---|---|---|---|
| Pyrefly 1.5.0 | 145 | 1 | 0 |
| Zuban 0.10.2 | 144 | 2 | 0 |
| ty 1.0.0 | 137 | 9 | 0 |
| Pyright 1.1.414 | 137 | 6 | 3 |
| pycroscope 0.5.0 | 132 | 13 | 1 |
| mypy 2.4.0 | 83 | 55 | 8 |

Counted from `conformance/results/<checker>/*.toml` (the `conformant` field, else `conformance_automated`). Astral's "95% of test files" for ty 1.0 is the same count on the 2026-11-23 snapshot (138 of 146); a later test change moved one file to partial.

### Current benchmarks to cite (all need labels)

- Astral, ty 1.0 post and `BENCHMARKS.md` (vendor; M3 Max; ty 0.0.114, Pyrefly 1.5.0, Zuban 0.11.1, Pyright 1.1.414, mypy 2.4.1): ty fastest on 16 of 18 projects; 1.46x faster than Pyrefly (18 projects) and 3.56x faster than Zuban (17 projects; Zuban timed out on NumPy) by geometric mean; Pyrefly fastest on PyTorch. LSP after an edit: 7.73x faster than Pyrefly (17 projects).
- Pyrefly blog benchmark posts (vendor), including the 1.1 and 1.5 release posts.
- Pyright project's CI benchmark page (13 packages; each checker runs on a separate hosted runner, so the page says its timings are trends, not a ranking).

## Repository fixes

1. **Upgrade the pinned checkers.** `pyproject.toml` requires `pyrefly>=0.51.0` and `ty>=0.0.14`, and `uv.lock` pins exactly those. Pyrefly 1.5.3 warns that the project's environment has 0.51.0. Bump both and run `uv lock --upgrade`.
2. **Install the other checkers the project names.** The project description says it compares Pyrefly, ty, mypy and Pyright, but only Pyrefly and ty are installed. Add mypy, Pyright (or basedpyright) and Zuban to the dev group.
3. **Import `reveal_type` in the demos.** Every demo calls it without importing it, so Pyrefly reports an error (`unimported-directive`) and ty a warning in each file, and the files raise `NameError` when run as Python. Under ty 1.x the warning alone makes `ty check` exit 1.
4. **Bump `uv_build`.** `requires = ["uv_build>=0.9.26,<0.10.0"]`; current is 0.13.15.
5. **Add a `.gitignore`.** None exists at the root. `.DS_Store` is ignored only by a global gitignore and `.venv/` only by the `.gitignore` uv writes inside it, so other clones and tools won't see those rules. `README.md` is untracked.
6. **Replace the hello-world `main()`** and its `[project.scripts]` entry with a runner (see below), or remove them.
7. **Python version.** The project targets 3.13; 3.14 and 3.15 are current. PEP 661 sentinels need 3.15 (or `typing_extensions`).

## Missing

- **Zuban** as a full column, and **measured** mypy and Pyright columns. Today those columns repeat the doc's claims.
- **Demos for everything the doc asserts**: D6, the narrowing examples, error messages, the `Unknown` example and both config examples. Only D1–D5 have demos.
- **Expected outputs per tool and version**, so a re-run shows drift. The demo docstrings still say "Document claims".
- **A runner** that runs every checker on every demo and prints the matrix. The commands under "How these results were produced" are enough to write one.
- **Configuration sensitivity**: Pyrefly presets, ty `analysis.*` options, Zuban's two modes. Several divergences flip with one setting.
- **CI behavior**: exit codes, baselines, suppression comments, output formats (SARIF, JUnit, GitHub annotations), `--fix` and `pyrefly infer`.
- **Newer typing features**: PEP 728 `extra_items`, PEP 747 TypeForm, PEP 800 disjoint bases, PEP 661 sentinels. The conformance results show where checkers differ (mypy lags; Pyright is partial on sentinels).
- **Framework demos**: Pydantic, Django, attrs, `dataclass_transform`, where built-in support now exists in both.
- **Soundness examples**: the ty 1.0 post shows a conjoined-predicate case where Pyrefly accepts code that fails at runtime. Such cases test the "fewer false negatives" claims directly.
- **Editor and LSP comparison**: Pylance with Pyrefly through the Type Server Protocol, notebooks, Zed and PyCharm support.

## Recommended improvements

1. **Turn the demos into a regression suite.** Use a pytest test or script that runs each checker, parses `reveal_type` output and error codes, and compares them with checked-in expected results per tool. Regenerate them on upgrade and review the diff. This makes the doc's tables verifiable.
2. **Generate the doc's tables from the results** instead of hand-writing them, and stamp each with tool versions and date.
3. **Schedule an upgrade check** (Renovate or a monthly reminder). Pyrefly ships a minor release about monthly; ty shipped four minor releases in the nine days after 1.0, and its minor releases may add errors.
4. **Run your own benchmark** with `hyperfine` on two or three public repositories, cold and warm, to replace vendor numbers.
5. **Restructure the essay around a spectrum** (Pyright and mypy, Pyrefly, Zuban, ty) and configuration, rather than a two-tool philosophical split. Both tools moved toward each other this year.
6. **Point the README at the docs** and add a short "how to run the comparison" section. Its "ty has no llms.txt" note is stale: `https://docs.astral.sh/ty/llms.txt` exists now.

## How these results were produced

- Checkers: ty 0.0.14 and Pyrefly 0.51.0 from `.venv` (the lockfile); ty 1.4.0, Pyrefly 1.5.3, mypy 2.4.1, Pyright 1.1.414, basedpyright 1.40.2 and Zuban 0.11.2 through `sfw uvx --from <pkg>==<version>`.
- Commands, per file: `ty check --python-version 3.13 --output-format concise`, `pyrefly check --python-version 3.13` (`--preset default` outside the repo), `mypy --python-version 3.13 --no-incremental`, `pyright --pythonversion 3.13`, `basedpyright --pythonversion 3.13`, `zuban check --python-version 3.13`.
- Snippets outside the five demos were copied verbatim from the doc into scratch files; a few probe files were added for attribute variants, container variants, the fixed variance case and intersections.
- Release dates are from PyPI upload times; repository status from the GitHub API.
- Fact-checked on 2026-12-14 by an independent pass that re-ran the checkers (including Pyrefly 0.42.0 and 1.0.0) and recounted the conformance results. It confirmed the behavior matrix and conformance counts; its corrections are applied above.

## Sources

- ty 1.0 announcement: https://astral.sh/blog/ty-1.0
- ty changelog: https://github.com/astral-sh/ty/blob/main/CHANGELOG.md
- ty versioning policy: https://docs.astral.sh/ty/reference/versioning/
- ty exit codes: https://docs.astral.sh/ty/reference/exit-codes/
- ty configuration: https://docs.astral.sh/ty/reference/configuration/
- ty third-party support: https://docs.astral.sh/ty/features/third-party/
- ty benchmarks: https://github.com/astral-sh/ty/blob/main/BENCHMARKS.md
- Astral joins OpenAI: https://astral.sh/blog/openai
- Pyrefly 1.0: https://pyrefly.org/blog/v1.0/ and https://github.com/pyrefly-org/pyrefly/releases/tag/1.0.0
- Pyrefly configuration and presets: https://pyrefly.org/en/docs/configuration/
- Pyrefly 1.2 release notes: https://github.com/pyrefly-org/pyrefly/releases/tag/1.2.0
- Google adopts Pyrefly: https://opensource.googleblog.com/2026/10/adopting-pyrefly-as-the-python-type-checker-at-google.html
- Type Server Protocol (Pylance + Pyrefly): https://devblogs.microsoft.com/python/announcing-tsp/
- State of Pyright: https://github.com/microsoft/pyright/discussions/11250
- basedpyright maintenance mode: https://detachhead.codeberg.page/workproperly/blog/2026/11/24/the-state-of-python-type-checking-and-the-future-of-basedpyright/
- mypy changelog: https://github.com/python/mypy/blob/master/CHANGELOG.md
- Zuban: https://zubanls.com/ and https://docs.zubanls.com/en/latest/usage.html
- Typing conformance results: https://github.com/python/typing/tree/main/conformance/results
- Pyright benchmark page: https://microsoft.github.io/pyright/typecheck-benchmark/
- Edward Li's 2025 comparison: https://blog.edward-li.com/tech/comparing-pyrefly-vs-ty/
