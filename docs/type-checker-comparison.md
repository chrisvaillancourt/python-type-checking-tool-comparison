# Python type checkers: ty, Pyrefly and the rest

A comparison of Astral's **ty** and Meta's **Pyrefly**, with **mypy**, **Pyright** and **Zuban** alongside, as of December 2026. Every table of checker behavior below is generated: `typecompare` runs each checker on the files in [`cases/`](../cases/) and writes what it reports into [`results/snapshot.json`](../results/snapshot.json), and `typecompare render` copies those results here. The prose is written by hand. [`results.md`](results.md) has every case against every checker and configuration.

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

## Summary

- **Both are stable.** ty 1.0 shipped on 2026-12-01 and Pyrefly 1.0 on 2026-05-12. Neither is the beta the first version of this doc described in January 2026.
- **They have converged.** Untyped class attributes, mixed-type lists, the generics cases and most narrowing patterns now come out the same in both. Several differences the January version listed were wrong even then.
- **They still differ on**:
  - How a list's element type is inferred from later use (case 2).
  - Whether an unannotated return type is inferred through `Any` (case 3).
  - Negation types, and ruling out a `@final` class after `hasattr` (case 5), which only ty does.
  - `getattr` narrowing (case 6), where only Pyrefly narrows.
  - A soundness case that only ty gets fully right (case 7).
  - Adding annotations: `pyrefly infer` writes them; ty has no equivalent.
- **Configuration changes the answer.** Pyrefly with no configuration falls back to a `basic` preset that silences most errors. One ty setting erases the case 3 difference. Zuban has a mypy-compatible mode that behaves differently from its default.
- **Conformance and speed.** On the typing spec's conformance suite, Pyrefly passes the most test files, then Zuban, then ty and Pyright, with mypy well behind. On speed, Astral's own benchmarks put ty ahead of Pyrefly on most projects. Pyrefly reports being faster on some large ones, such as PyTorch. Both are well ahead of mypy and Pyright.

## The checkers

| Checker | Maintainer | Written in | Status (December 2026) | License |
|---|---|---|---|---|
| ty | Astral, which announced on 2026-03-19 that it is joining OpenAI | Rust | Stable since 1.0 (2026-12-01). Minor releases may add new errors, per its versioning policy. | MIT |
| Pyrefly | Meta; repository now at `github.com/pyrefly-org/pyrefly` | Rust | Stable since 1.0 (2026-05-12); minor releases about monthly. Google's Python type checker since October 2026. | MIT |
| mypy | python/mypy | Python (compiled with mypyc) | 2.x since 2026-05-06; the Ruff-based native parser is the default since 2.4, and parallel checking (`-n`) is no longer experimental. | MIT |
| Pyright | Microsoft | TypeScript | Maintained "with fewer people" ([pyright#11250](https://github.com/microsoft/pyright/discussions/11250)); last release 1.1.414 on 2026-09-09. | MIT |
| Zuban | David Halter (author of Jedi) | Rust | 0.x; `zuban check` (default) and `zuban mypy` (mypy-compatible) modes. | AGPL-3.0, or a commercial license |

Also relevant:

- **basedpyright** has been in maintenance mode since 2026-11-24, and its author now recommends Pyrefly. It appears in [`results.md`](results.md) as an extra column.
- **Pyre** is archived and its README says Pyrefly replaced it.
- **pytype** is archived; Python 3.12 is the last version it supports.
- **Pylance** can now use Pyrefly as its diagnostics engine through the Type Server Protocol (Pylance 2026.4.1 or later). Pyright remains Pylance's default.

## How this comparison works

Each file in `cases/` is a small program with a docstring and marked lines:

- `reveal_type(x)  # reveal: <label>` records the type each checker prints.
- `<statement>  # probe: <label>` records the errors and warnings each checker reports on that line.

`uv run typecompare snapshot` runs every checker on every case (with the project's Python 3.15 environment, so third-party imports such as Pydantic resolve) and writes the results. `uv run pytest` fails when a checker's results no longer match the snapshot, so a version bump shows exactly what changed. In the tables, **error** marks an error-severity diagnostic and the code next to it is the checker's own error code.

## Philosophy: a spectrum, not a split

The January version of this doc framed the two tools as opposites. Pyrefly infers aggressively, as Pyright does, and reports errors based on what it infers (mypy, by default, skips the bodies of completely unannotated functions). ty starts from the *gradual guarantee*: removing an annotation from a correct program should never add an error, so unannotated code gets the `Unknown` type, which behaves like `Any`. ty treats it as a design principle rather than a promise, and departs from it where following it strictly would require too many annotations.

Both positions are still visible: cases 2 and 3 show them. But both tools moved this year.

- **ty became more precise by default.** Since 0.0.30 it no longer adds `Unknown` to most unannotated attributes, so `retries = 3` is an `int` and a later string is an error. Values initialized to `None` and other non-literal singletons remain exceptions. It also gained opt-in settings for stricter inference, such as `analysis.return-type-inference`, and opt-in `unsound-*` rules.
- **Pyrefly gave ground in the other direction.** It keeps `Unknown | None` for attributes initialized to `None`. Its presets let a project choose how much it checks.

The useful question is no longer which philosophy a tool follows, but which defaults a project wants and which settings get there.

## Differences by case

### 1. Untyped class attributes: converged

<!-- typecompare:code case=d1_untyped_class_attrs -->
```python
"""Untyped class attributes.

Class attributes initialized without an annotation, then reassigned with a
value of another type. A checker that treats the initializer as the declared
type reports the reassignment; one that keeps the attribute open does not.
"""

from typing import reveal_type


class Settings:
    timeout = None
    retries = 3


settings = Settings()
reveal_type(settings.timeout)  # reveal: `timeout = None`
settings.timeout = 30  # probe: assign an int to `timeout`
reveal_type(settings.retries)  # reveal: `retries = 3`
settings.retries = "3"  # probe: assign a str to `retries`
```
<!-- /typecompare -->

<!-- typecompare:table case=d1_untyped_class_attrs checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| reveal: `timeout = None` | `None \| Unknown` | `Unknown \| None` | `None` | `None` | `Any \| None` |
| assign an int to `timeout` | no error | no error | **error** `assignment` | **error** `reportAttributeAccessIssue` | no error |
| reveal: `retries = 3` | `int` | `int` | `int` | `int` | `int` |
| assign a str to `retries` | **error** `invalid-assignment` | **error** `bad-assignment` | **error** `assignment` | **error** `reportAttributeAccessIssue` | **error** `assignment` |
<!-- /typecompare -->

ty, Pyrefly and Zuban keep an attribute initialized to `None` open, so assigning `30` later is not an error. mypy and Pyright fix its type as `None`. For `retries = 3`, every checker infers `int` and reports the string. The January version said Pyrefly reports the `timeout` assignment. That was true of Pyrefly 0.42.0, the version it named, but by the end of January (0.50.1) Pyrefly gave `Unknown | None` and allowed it.

To make ty or Pyrefly report the reassignment, annotate the attribute: `timeout: None = None`.

### 2. Container literal inference: still differs

<!-- typecompare:code case=d2_container_inference -->
```python
"""Container literal inference.

A list literal with no annotation, later given an element of another type.
Some checkers fix the element type from the literal and report the append;
ty widens the element type from later method calls on the same name and
reports the list where it is used instead.
"""

from typing import reveal_type


def takes_ints(values: list[int]) -> None:
    print(values)


numbers = [1, 2, 3]
numbers.append("four")  # probe: `numbers.append("four")`
reveal_type(numbers)  # reveal: `numbers` after the append
takes_ints(numbers)  # probe: pass `numbers` to a `list[int]` parameter

original = [1, 2, 3]
alias = original
alias.append("four")  # probe: append through an alias

empty = []
empty.append(1)
reveal_type(empty)  # reveal: `[]` then `.append(1)`
```
<!-- /typecompare -->

<!-- typecompare:table case=d2_container_inference checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| `numbers.append("four")` | no error | **error** `bad-argument-type` | **error** `arg-type` | **error** `reportArgumentType` | **error** `arg-type` |
| reveal: `numbers` after the append | `list[str \| int]` | `list[int]` | `list[int]` | `list[int]` | `list[int]` |
| pass `numbers` to a `list[int]` parameter | **error** `invalid-argument-type` | no error | no error | no error | no error |
| append through an alias | **error** `invalid-argument-type` | **error** `bad-argument-type` | **error** `arg-type` | **error** `reportArgumentType` | **error** `arg-type` |
| reveal: `[]` then `.append(1)` | `list[int]` | `list[int]` | `list[int]` | `list[Unknown]` | `list[int]` |
<!-- /typecompare -->

Pyrefly, mypy, Pyright and Zuban take `list[int]` from the literal's elements and report the `append`. ty widens the element type from later method calls on the same name: `numbers` becomes `list[str | int]`, the `append` is allowed, and the error moves to where the list is passed to a `list[int]` parameter. The tracking has limits. An append through an alias, as in the table, or `+= ["four"]` isn't tracked and is reported against `list[int]` ([ruff#25279](https://github.com/astral-sh/ruff/pull/25279) lists them).

For an empty list, Pyright and basedpyright leave the element type unknown. The others infer `list[int]` from the first `append`; Pyrefly's setting for this is `infer-with-first-use`, on by default.

### 3. Return type through `Any`: differs by default

<!-- typecompare:code case=d3_any_return_inference -->
```python
"""Return type inference through `Any`.

A function with an `Any` parameter and no return annotation. Checkers that
infer return types from the body see `str`; ty treats the unannotated return
as unknown unless `analysis.return-type-inference` is turned on.
"""

from typing import Any, reveal_type


def to_text(value: Any):
    return str(value)


text = to_text(123)
reveal_type(text)  # reveal: `to_text(123)`
total = text + 1  # probe: `text + 1`
```
<!-- /typecompare -->

<!-- typecompare:table case=d3_any_return_inference checkers=ty,ty-return-inference,pyrefly,mypy,pyright,zuban -->
| Line | ty | ty + return inference | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|---|
| reveal: `to_text(123)` | `Unknown` | `str` | `str` | `Any` | `str` | `str` |
| `text + 1` | no error | **error** `unsupported-operator` | **error** `unsupported-operation` | no error | **error** `reportOperatorIssue` | **error** `operator` |
<!-- /typecompare -->

By default ty doesn't infer return types for unannotated functions, so `to_text` returns `Unknown` and `text + 1` passes. Pyrefly, Pyright and Zuban infer `str` from the body and report it. mypy gives `Any` because the function has no return annotation. With `analysis.return-type-inference = "always"`, ty behaves like Pyrefly here (the second column).

### 4. Mixed-type list: converged, Pyright is the outlier

<!-- typecompare:code case=d4_heterogeneous_collection -->
```python
"""Heterogeneous list literal.

A list literal mixing `int`, `str` and `None`. Checkers that infer the union
catch the possible `None * 2`.
"""

from typing import reveal_type

items = [1, "b", None]
item = items.pop(1)
reveal_type(item)  # reveal: `items.pop(1)`
doubled = item * 2  # probe: `item * 2`
```
<!-- /typecompare -->

<!-- typecompare:table case=d4_heterogeneous_collection checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| reveal: `items.pop(1)` | `int \| str \| None` | `int \| str \| None` | `object` | `Unknown` | `int \| str \| None` |
| `item * 2` | **error** `unsupported-operator` | **error** `unsupported-operation` | **error** `operator` | no error | **error** `operator` |
<!-- /typecompare -->

ty, Pyrefly and Zuban infer `int | str | None` and report the possible `None * 2`. mypy joins the element types to `object` and reports that instead. Pyright leaves the type unknown and reports nothing (basedpyright reports it). The January version said ty allows this; ty 0.0.14 already reported it.

### 5. Intersection and negation types: negation is ty only

<!-- typecompare:code case=d5_intersection_negation -->
```python
"""Intersection and negation types.

Narrowing that needs intersection (`A & B`) or negation (`~A`) types to
express. A `hasattr` check on a union that includes a `@final` class without
the attribute can rule that class out.
"""

from typing import final, reveal_type


class WithX:
    x: int = 0


@final
class Other:
    pass


def has_attribute(obj: WithX | Other) -> None:
    if hasattr(obj, "x"):
        reveal_type(obj)  # reveal: `WithX | Other` after `hasattr(obj, "x")`


class Base: ...


class Sub(Base): ...


def not_instance(obj: Base) -> None:
    if not isinstance(obj, Sub):
        reveal_type(obj)  # reveal: `Base` after `not isinstance(obj, Sub)`


class A: ...


class B: ...


def both(obj: A) -> None:
    if isinstance(obj, B):
        reveal_type(obj)  # reveal: `A` after `isinstance(obj, B)`
```
<!-- /typecompare -->

<!-- typecompare:table case=d5_intersection_negation checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| reveal: `WithX \| Other` after `hasattr(obj, "x")` | `WithX` | `Other \| WithX (_.x: int \| Unknown)` | `WithX \| Other` | `WithX \| Other` | `WithX \| Other` |
| reveal: `Base` after `not isinstance(obj, Sub)` | `Base & ~Sub` | `Base` | `Base` | `Base` | `Base` |
| reveal: `A` after `isinstance(obj, B)` | `A & B` | `A & B` | `<subclass of "A" and "B">` | `<subclass of A and B>` | `<subclass of "A" and "B">` |
<!-- /typecompare -->

ty is the only checker here with negation types (`Base & ~Sub`). It is also the only one that rules out a `@final` class lacking the attribute after `hasattr`. Pyrefly also prints intersections (`A & B`), and the others name an anonymous subclass. Intersection types are not part of the typing spec yet; a draft is under discussion.

### 6. Narrowing: one Pyrefly-only pattern left

<!-- typecompare:code case=n1_narrowing -->
```python
"""Narrowing patterns.

Three narrowing patterns the January doc listed as Pyrefly highlights.
"""

from dataclasses import dataclass
from typing import Literal, reveal_type


class Config:
    def __init__(self, flag: bool) -> None:
        self.flag = flag


def by_getattr(config: Config) -> None:
    if getattr(config, "flag"):
        reveal_type(config.flag)  # reveal: `config.flag` after `if getattr(config, "flag")`


type XY = tuple[float, float]
type RGB = tuple[int, int, int]


def by_length(value: XY | RGB) -> None:
    if len(value) == 2:
        reveal_type(value)  # reveal: `XY | RGB` after `len(value) == 2`


@dataclass
class Dog:
    kind: Literal["dog"]
    bark_volume: int


@dataclass
class Cat:
    kind: Literal["cat"]
    purr_frequency: float


def by_tag(pet: Dog | Cat) -> None:
    if pet.kind == "dog":
        reveal_type(pet)  # reveal: `Dog | Cat` after `pet.kind == "dog"`
```
<!-- /typecompare -->

<!-- typecompare:table case=n1_narrowing checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| reveal: `config.flag` after `if getattr(config, "flag")` | `bool` | `Literal[True]` | `bool` | `bool` | `bool` |
| reveal: `XY \| RGB` after `len(value) == 2` | `tuple[float, float]` | `tuple[float, float]` | `tuple[float, float]` | `tuple[float, float]` | `tuple[float, float]` |
| reveal: `Dog \| Cat` after `pet.kind == "dog"` | `Dog` | `Dog (_.kind: Literal['dog'])` | `Dog` | `Dog` | `Dog` |
<!-- /typecompare -->

Only Pyrefly narrows `config.flag` to `Literal[True]` after `if getattr(config, "flag")`. Every checker now narrows by tuple length and by a literal tag field, which the January version listed as Pyrefly highlights (ty 0.0.14 did neither). Pyrefly's reveal output also notes the narrowed attribute, as in `Dog (_.kind: Literal['dog'])`.

### 7. Soundness: conjoined predicates

<!-- typecompare:code case=s1_conjoined_predicates -->
```python
"""Conjoined predicates (soundness).

From the ty 1.0 announcement (https://astral.sh/blog/ty-1.0). `valid_batch`
needs an argument that is both `Sized` and `Iterable[int]`: a list works, and
an iterator raises `TypeError` at runtime because it has no length.
"""

from collections.abc import Callable, Iterable, Sized
from typing import reveal_type


def satisfies_all[T](*predicates: Callable[[T], bool]) -> Callable[[T], bool]:
    return lambda x: all(p(x) for p in predicates)


def large_enough(batch: Sized) -> bool:
    return len(batch) >= 3


def all_positive(batch: Iterable[int]) -> bool:
    return all(n > 0 for n in batch)


valid_batch = satisfies_all(large_enough, all_positive)  # probe: combine the two predicates
reveal_type(valid_batch)  # reveal: `valid_batch`
valid_batch([1, 2, 3])  # probe: call with a list (valid at runtime)
valid_batch(iter([1, 2, 3]))  # probe: call with an iterator (TypeError at runtime)
```
<!-- /typecompare -->

<!-- typecompare:table case=s1_conjoined_predicates checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| combine the two predicates | no error | no error | no error | **error** `reportArgumentType` | **error** `arg-type` |
| reveal: `valid_batch` | `(Sized & Iterable[int], /) -> bool` | `(Iterable[int] \| Sized) -> bool` | `def (Never) -> bool` | `(Sized) -> bool` | `def (Any) -> bool` |
| call with a list (valid at runtime) | no error | no error | **error** `arg-type` | no error | no error |
| call with an iterator (TypeError at runtime) | **error** `invalid-argument-type` | no error | **error** `arg-type` | **error** `reportArgumentType` | no error |
<!-- /typecompare -->

This example is from the ty 1.0 announcement. The combined predicate needs an argument that is both `Sized` and `Iterable[int]`. Only ty infers that type (an intersection), accepts the list and rejects the iterator, which fails at runtime. Pyrefly infers a union of the two and accepts both calls. mypy infers `Never` and rejects both calls, including the valid one. Pyright and Zuban reject the call to `satisfies_all` itself; Zuban then accepts the iterator.

### 8. Generics and variance: converged

<!-- typecompare:code case=g1_generics_variance -->
```python
"""Generics and variance.

Cases the January doc said ty and Pyrefly handled differently.
"""

from collections.abc import Callable
from typing import reveal_type


class Holder[T]:
    value: T


holder: Holder[int] = Holder()
reveal_type(holder.value)  # reveal: `Holder[int]()` with no constructor argument


def apply[F: Callable[[int], int]](function: F, number: int) -> F:
    reveal_type(function(number))  # reveal: call a type variable bounded by `Callable[[int], int]`
    return function


class Reader[T]:
    def get(self) -> T:
        raise NotImplementedError


class Cell[T]:
    def __init__(self, item: T) -> None:
        self.item = item


def widen_reader(reader: Reader[bool]) -> Reader[int]:
    return reader  # probe: `Reader[bool]` as `Reader[int]` (covariant)


def widen_cell(cell: Cell[bool]) -> Cell[int]:
    return cell  # probe: `Cell[bool]` as `Cell[int]` (invariant)
```
<!-- /typecompare -->

<!-- typecompare:table case=g1_generics_variance checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| reveal: `Holder[int]()` with no constructor argument | `int` | `int` | `int` | `int` | `int` |
| reveal: call a type variable bounded by `Callable[[int], int]` | `int` | `int` | `int` | `int` | `int` |
| `Reader[bool]` as `Reader[int]` (covariant) | no error | no error | no error | no error | no error |
| `Cell[bool]` as `Cell[int]` (invariant) | **error** `invalid-explicit-return` | **error** `bad-return` | **error** `return-value` | **error** `reportReturnType` | **error** `return-value` |
<!-- /typecompare -->

The January version listed these as Pyrefly advantages and claimed both tools rejected the covariant case. Every checker now agrees. ty already handled the bounded callable in January.

### 9. Python 3.15 typing features: mypy lags

<!-- typecompare:code case=p1_python_315_features -->
```python
"""Typing features new in Python 3.15.

PEP 661 sentinels, PEP 728 `TypedDict` extra items and PEP 747 `TypeForm`.
Every line here except the two marked invalid is valid.
"""

from typing import TypedDict, TypeForm, reveal_type

MISSING = sentinel("MISSING")


def get(value: int | MISSING = MISSING) -> int:
    if value is MISSING:
        return 0
    reveal_type(value)  # reveal: `int | MISSING` after `value is MISSING` returns
    return value


class Movie(TypedDict, extra_items=int):  # probe: `TypedDict` with `extra_items=int`
    name: str


valid: Movie = {"name": "Blade Runner", "year": 1982}  # probe: extra `int` item (valid)
invalid: Movie = {"name": "Blade Runner", "year": "1982"}  # probe: extra `str` item (invalid)


def show(form: TypeForm[int | str]) -> None:
    print(form)


show(int | str)  # probe: pass `int | str` as `TypeForm[int | str]` (valid)
show(bytes)  # probe: pass `bytes` as `TypeForm[int | str]` (invalid)
```
<!-- /typecompare -->

<!-- typecompare:table case=p1_python_315_features checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| reveal: `int \| MISSING` after `value is MISSING` returns | `int` | `int` | `int` | `int` | `int` |
| `TypedDict` with `extra_items=int` | no error | no error | **error** `call-arg` | no error | no error |
| extra `int` item (valid) | no error | no error | **error** `typeddict-unknown-key` | no error | no error |
| extra `str` item (invalid) | **error** `invalid-argument-type` | **error** `bad-assignment` | **error** `typeddict-unknown-key` | **error** `reportAssignmentType` | **error** `typeddict-item` |
| pass `int \| str` as `TypeForm[int \| str]` (valid) | no error | no error | no error | no error | no error |
| pass `bytes` as `TypeForm[int \| str]` (invalid) | **error** `invalid-argument-type` | **error** `bad-argument-type` | **error** `arg-type` | **error** `reportArgumentType` | **error** `arg-type` |
<!-- /typecompare -->

PEP 661 sentinels, PEP 728 `extra_items` and PEP 747 `TypeForm` are in Python 3.15. Every checker handles these sentinel and `TypeForm` examples, though the conformance suite marks Pyright partial on sentinels and mypy partial on `TypeForm`. mypy 2.4 doesn't support `extra_items`, so it rejects the class definition and the valid extra item.

### 10. Pydantic

<!-- typecompare:code case=f1_pydantic -->
```python
"""Pydantic models.

ty and Pyrefly have built-in Pydantic support. mypy needs Pydantic's plugin
(not enabled here), and Pyright relies on `dataclass_transform`. Pydantic's
default lax mode converts `"1"` to `1` at runtime.
"""

from typing import reveal_type

from pydantic import BaseModel, Field


class User(BaseModel):
    id: int
    name: str = Field(min_length=1)


User(id="1", name="Ada")  # probe: `"1"` for an `int` field (accepted at runtime)
User(id=1)  # probe: missing required field `name`
user = User.model_validate({"id": 1, "name": "Ada"})
reveal_type(user)  # reveal: `User.model_validate(...)`
reveal_type(user.model_dump())  # reveal: `user.model_dump()`
```
<!-- /typecompare -->

<!-- typecompare:table case=f1_pydantic checkers=core -->
| Line | ty | Pyrefly | mypy | Pyright | Zuban |
|---|---|---|---|---|---|
| `"1"` for an `int` field (accepted at runtime) | no error | no error | **error** `arg-type` | **error** `reportArgumentType` | **error** `arg-type` |
| missing required field `name` | **error** `missing-argument` | **error** `missing-argument` | **error** `call-arg` | **error** `reportCallIssue` | **error** `call-arg` |
| reveal: `User.model_validate(...)` | `User` | `User` | `User` | `User` | `User` |
| reveal: `user.model_dump()` | `dict[str, Any]` | `dict[str, Any]` | `dict[str, Any]` | `Dict[str, Any]` | `dict[str, Any]` |
<!-- /typecompare -->

ty and Pyrefly know Pydantic's default lax mode and accept `"1"` for an `int` field, as Pydantic does at runtime. mypy (without Pydantic's plugin), Pyright and Zuban treat the model as a plain `dataclass_transform` class and reject it. Every checker catches the missing field.

### 11. Error messages

The same wrong argument, in each tool's default output format:

ty:

<!-- typecompare:sample case=e1_error_message checker=ty -->
```text
error[invalid-argument-type]: Argument to function `add` is incorrect
  --> cases/e1_error_message.py:11:17
   |
11 | result = add(1, "hello")  # probe: `add(1, "hello")`
   |                 ^^^^^^^ Expected `int`, found `Literal["hello"]`
info: Function defined here
 --> cases/e1_error_message.py:7:5
  |
7 | def add(a: int, b: int) -> int:
  |     ^^^         ------ Parameter declared here

Found 1 diagnostic
```
<!-- /typecompare -->

Pyrefly:

<!-- typecompare:sample case=e1_error_message checker=pyrefly -->
```text
ERROR Argument `Literal['hello']` is not assignable to parameter `b` with type `int` in function `add` [bad-argument-type]
  --> cases/e1_error_message.py:11:17
   |
11 | result = add(1, "hello")  # probe: `add(1, "hello")`
   |                 ^^^^^^^
```
<!-- /typecompare -->

Pyright:

<!-- typecompare:sample case=e1_error_message checker=pyright -->
```text
cases/e1_error_message.py
  cases/e1_error_message.py:11:17 - error: Argument of type "Literal['hello']" cannot be assigned to parameter "b" of type "int" in function "add"
    "Literal['hello']" is not assignable to "int" (reportArgumentType)
1 error, 0 warnings, 0 informations
```
<!-- /typecompare -->

mypy and Zuban print one line:

<!-- typecompare:sample case=e1_error_message checker=mypy -->
```text
cases/e1_error_message.py:11: error: Argument 2 to "add" has incompatible type "str"; expected "int"  [arg-type]
Found 1 error in 1 file (checked 1 source file)
```
<!-- /typecompare -->

ty adds a second code frame pointing at the parameter's declaration. Pyrefly prints a code frame too, and for operator errors it labels each operand's type. (The January version described Pyrefly's errors as single-line, which was wrong even then.)

## Configuration changes the answer

### Pyrefly presets

Pyrefly 1.0 added presets: `off`, `basic`, `legacy`, `default` and `strict`. 1.1 added `all` and the `--preset` flag. With no `pyrefly.toml`, `.pyrefly.toml` or `[tool.pyrefly]` table, Pyrefly migrates a nearby mypy or Pyright configuration. If it finds none, it falls back to `basic`, which reports only a short list of high-confidence errors (syntax, missing imports, unknown names and similar). Most errors in this doc disappear under `basic` (revealed types don't change):

<!-- typecompare:table case=e1_error_message checkers=pyrefly,pyrefly-basic -->
| Line | Pyrefly | Pyrefly basic preset |
|---|---|---|
| `add(1, "hello")` | **error** `bad-argument-type` | no error |
<!-- /typecompare -->

<!-- typecompare:table case=d4_heterogeneous_collection checkers=pyrefly,pyrefly-basic -->
| Line | Pyrefly | Pyrefly basic preset |
|---|---|---|
| reveal: `items.pop(1)` | `int \| str \| None` | `int \| str \| None` |
| `item * 2` | **error** `unsupported-operation` | no error |
<!-- /typecompare -->

So any claim about what Pyrefly reports should say which preset it ran under. This project sets `preset = "default"` explicitly.

### Zuban's two modes

`zuban check` infers like Pyright (unions, checked unannotated bodies, return inference); `zuban mypy` imitates mypy. Zuban's language server and `zuban check --mode=auto` switch to mypy mode when they find a mypy configuration; plain `zuban check` doesn't:

<!-- typecompare:table case=d3_any_return_inference checkers=zuban,zuban-mypy,mypy -->
| Line | Zuban | Zuban mypy mode | mypy |
|---|---|---|---|
| reveal: `to_text(123)` | `str` | `Any` | `Any` |
| `text + 1` | **error** `operator` | no error | no error |
<!-- /typecompare -->

### Example configurations

Both examples load without errors in the versions above.

ty, in `pyproject.toml`:

```toml
[tool.ty.environment]
python-version = "3.15"

[tool.ty.analysis]
return-type-inference = "always"   # infer unannotated return types (default: "never")

[tool.ty.rules]
possibly-unresolved-reference = "warn"
unsound-return = "error"           # off by default

[tool.ty.terminal]
error-on-warning = false           # don't fail `ty check` on warnings alone

# Path-specific rules
[[tool.ty.overrides]]
include = ["tests/**"]

[tool.ty.overrides.rules]
invalid-argument-type = "ignore"
```

Pyrefly, in `pyproject.toml` (or the same keys without `tool.pyrefly` in `pyrefly.toml`):

```toml
[tool.pyrefly]
preset = "default"
project-includes = ["src", "tests"]
python-version = "3.15"
check-unannotated-defs = true      # replaces the deprecated untyped-def-behavior
infer-return-types = "checked"

[tool.pyrefly.errors]
implicit-any = "warn"

# Path-specific settings
[[tool.pyrefly.sub-config]]
matches = "tests/**"
preset = "basic"
```

Things that changed since January:

- ty renamed several rules (for example `unresolved-import` to `import-not-found`, and `empty-body` to `invalid-implicit-return-in-function-with-stub-body`); the old names still work with a warning.
- Since 0.0.52, `ty check` exits 1 when there are only warnings. Use `--exit-zero-on-warning` or `terminal.error-on-warning = false` to keep warnings from failing CI.
- Both tools now have baselines, which record existing errors so that only new ones fail: ty's is in preview (`--update-baseline`), and Pyrefly has `--baseline`, `--update-baseline` and `--prune-baseline`.

## Conformance

The typing spec's [conformance suite](https://github.com/python/typing/tree/main/conformance/results) has 146 test files. Results at commit `80b3583` (2026-12-08 UTC), counting each file's `conformant` field, or `conformance_automated` where that is absent (the rule the suite's own report uses):

| Checker (version tested there) | Pass | Partial | Unsupported |
|---|---|---|---|
| Pyrefly 1.5.0 | 145 | 1 | 0 |
| Zuban 0.10.2 | 144 | 2 | 0 |
| ty 1.0.0 | 137 | 9 | 0 |
| Pyright 1.1.414 | 137 | 6 | 3 |
| pycroscope 0.5.0 | 132 | 13 | 1 |
| mypy 2.4.0 | 83 | 55 | 8 |

The January version reported about 58% for Pyrefly and 15% for ty. The suite tests spec corner cases more than everyday code, but the gap among the top four is now small.

## Performance

[`benchmarks.md`](benchmarks.md) has cold full-project timings measured on one machine with `scripts/bench.py`, which anyone can rerun. Published numbers, all from interested parties:

- **Astral** ([ty 1.0 post](https://astral.sh/blog/ty-1.0), [raw data](https://github.com/astral-sh/ty/blob/main/BENCHMARKS.md); M3 Max):
  - ty was fastest on 16 of 18 projects.
  - By geometric mean, ty was 1.46x faster than Pyrefly (18 projects) and 3.56x faster than Zuban (17 projects; Zuban timed out on NumPy).
  - Pyrefly was fastest on PyTorch.
  - For editor diagnostics after an edit, ty was 7.73x faster than Pyrefly (17 projects).
- **Pyrefly** ([speed and memory comparison](https://pyrefly.org/blog/speed-and-memory-comparison/), and its 1.1 and 1.5 release posts) reports similar speeds to ty on most projects, and better on some large ones, such as PyTorch and SymPy.
- **Pyright's CI benchmark** ([typecheck-benchmark](https://microsoft.github.io/pyright/typecheck-benchmark/)) times 13 packages with every checker. Each checker runs on a separate hosted runner, so the page presents trends, not a ranking.

The January version's full-check numbers came from a 2025 [blog post](https://blog.edward-li.com/tech/comparing-pyrefly-vs-ty/) that tested a ty alpha, and its incremental numbers from Astral's December 2025 [beta announcement](https://astral.sh/blog/ty). Both predate the 1.x releases.

## Ecosystem

- **Frameworks.** Neither tool has a plugin system.
  - ty has built-in support for attrs, Django (with `django-stubs` 6.1.3 or later installed) and Pydantic.
  - Pyrefly has built-in support for Pydantic, Django, attrs and DataFrames (pandas, Polars, Narwhals), plus partial SQLAlchemy checks.
  - mypy synthesizes Pydantic models' `__init__` without a plugin (case 10); Pydantic's mypy plugin adds stricter options, and Django needs the django-stubs plugin.
- **Annotating code.** `pyrefly infer` adds inferred annotations to files. ty's `--fix` applies fixes for some rules but doesn't add annotations.
- **Suppressions.** `ty check --add-ignore` and `pyrefly suppress` insert ignore comments for existing errors. `pyrefly suppress --remove-unused` removes unused ones.
- **Output formats:**
  - ty: `full`, `concise`, `gitlab`, `github`, `junit` and `sarif`.
  - Pyrefly: `min-text`, `full-text`, `json`, `github`, `junit-xml`, `sarif` and others.
- **Editors:**
  - ty has an official VS Code extension and is built into Zed. PyCharm supports it natively, and Neovim and other LSP clients can use `ty server`.
  - Pyrefly has VS Code and Open VSX extensions and supports Neovim, Zed and other LSP clients. It can also run inside Pylance through TSP.
  - Both support notebooks.
- **Ruff.** Type-aware lint rules in Ruff backed by ty are still on Astral's "what's next" list, not shipped.

## Choosing

Choose **ty** if you want:

- Defaults built on the gradual guarantee: fewer errors in unannotated code, with stricter inference available as settings.
- Intersection and negation types, and the soundness they buy (cases 5 and 7).
- Speed, especially in the editor (by Astral's benchmarks), and integration with uv.
- Diagnostics with extra context.

Choose **Pyrefly** if you want:

- Inference-driven errors in unannotated code by default, closer to Pyright (cases 2 and 3).
- The highest conformance score today, and checking of DataFrame schemas.
- `pyrefly infer` to add annotations to legacy code.
- Presets for an incremental rollout, or Pylance integration through TSP.

Also consider **Zuban** if you need mypy compatibility with Rust speed and the AGPL (or a commercial license) suits you. Stay on **mypy** if you depend on its plugins. Treat **Pyright** as maintained but slowing.

The two tools cost little to try on your own code:

```bash
uvx ty check
uvx pyrefly check --preset default   # without --preset, Pyrefly may fall back to `basic`
```

## Sources

- ty 1.0: https://astral.sh/blog/ty-1.0; changelog: https://github.com/astral-sh/ty/blob/main/CHANGELOG.md; docs: https://docs.astral.sh/ty/ (llms.txt: https://docs.astral.sh/ty/llms.txt)
- Astral joins OpenAI: https://astral.sh/blog/openai
- Pyrefly 1.0: https://pyrefly.org/blog/v1.0/; configuration and presets: https://pyrefly.org/en/docs/configuration/; docs: https://pyrefly.org/en/docs/ (llms.txt: https://pyrefly.org/llms.txt)
- Google adopts Pyrefly: https://opensource.googleblog.com/2026/10/adopting-pyrefly-as-the-python-type-checker-at-google.html
- Type Server Protocol: https://devblogs.microsoft.com/python/announcing-tsp/
- State of Pyright: https://github.com/microsoft/pyright/discussions/11250
- basedpyright maintenance mode: https://detachhead.codeberg.page/workproperly/blog/2026/11/24/the-state-of-python-type-checking-and-the-future-of-basedpyright/
- mypy changelog: https://github.com/python/mypy/blob/master/CHANGELOG.md
- Zuban: https://zubanls.com/ and https://docs.zubanls.com/
- Typing conformance results: https://github.com/python/typing/tree/main/conformance/results
- The December 2026 audit of the January version: [`2026-12-14-update-audit.md`](2026-12-14-update-audit.md)
