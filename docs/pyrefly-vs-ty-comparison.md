# Pyrefly vs. ty: A Comprehensive Comparison of Python's Next-Generation Type Checkers

## Background

2025 saw the emergence of two major Rust-based Python type checkers, both aiming to replace the older generation of tools (mypy, Pyright) with dramatically faster and more capable alternatives:

- **Pyrefly** — from Meta (Facebook), the successor to their OCaml-based Pyre type checker. Open-sourced under the MIT license. Currently in **Beta** (v0.42.0+, with weekly releases).
- **ty** — from Astral (the team behind `uv` and `ruff`), formerly known as Red-Knot. Also MIT-licensed. Currently in **Beta** (v0.0.8+).

Both are written in Rust, both use Ruff's parser for AST generation, and both provide CLI type checking plus a full Language Server Protocol (LSP) implementation for IDE integration. But beneath these surface similarities, they embody fundamentally different philosophies about what a type checker should do.

---

## Philosophy: The Core Divide

The deepest difference between these tools is their answer to a deceptively simple question: **what should a type checker do with code that has no annotations?**

### Pyrefly: Aggressive Inference

Pyrefly takes the stance that a type checker should infer as much as possible, even when the programmer hasn't provided explicit annotations. If Pyrefly can figure out the types, it will — and it will flag errors based on those inferred types. This is the same general approach taken by mypy and Pyright.

### ty: The Gradual Guarantee

ty follows what they call **the gradual guarantee**: in a well-typed program, removing a type annotation should never *introduce* a type error. Put differently, you should never need to *add* new type annotations to working code just to silence the type checker. If ty reports an error, it should indicate an actual flaw in the code's logic — not a gap in annotations.

This philosophical split cascades into nearly every behavioral difference between the tools. Here's where it shows up in practice:

---

## Divergence 1: Untyped Class Attributes

```python
class MyClass:
    attr = None

foo = MyClass()
reveal_type(foo.attr)
foo.attr = 1
```

| Tool     | `reveal_type(foo.attr)` | `foo.attr = 1` |
|----------|------------------------|-----------------|
| **Pyrefly** | `None` | ❌ ERROR: `Literal[1]` not assignable to `None` |
| **ty**      | `Unknown \| None` | ✅ No error |
| mypy     | `None` | ❌ ERROR |
| Pyright  | `None` | ❌ ERROR |

**What's happening:** Pyrefly, mypy, and Pyright all look at `attr = None` and conclude the attribute's type is `None` — period. So assigning `1` to it is an error.

ty reasons differently. Since there's no explicit annotation, the programmer hasn't declared the type to be `None`. The assignment `attr = None` only tells ty that `None` is *one possible* value. ty represents this as `Unknown | None`, where `Unknown` is ty's way of saying "we don't know what else this could be." This allows the subsequent `foo.attr = 1` assignment without error.

**The trade-off:** Pyrefly catches the bug if you *intended* `attr` to always be `None`. ty avoids the false positive if you *intended* `attr` to be set to something else later. ty lets you opt into strictness by adding an annotation: `attr: None = None` would make ty flag the reassignment too.

---

## Divergence 2: Container Type Inference

```python
my_list = [1, 2, 3]
reveal_type(my_list)
my_list.append("foo")
```

| Tool     | `reveal_type(my_list)` | `my_list.append("foo")` |
|----------|----------------------|-------------------------|
| **Pyrefly** | `list[int]` | ❌ ERROR: `"foo"` not assignable to `int` |
| **ty**      | `list[Unknown]` | ✅ No error |
| mypy     | `list[int]` | ❌ ERROR |
| Pyright  | `list[int]` | ❌ ERROR |

**What's happening:** Pyrefly infers `list[int]` from the initial values and locks that in. ty treats the list's element type as `Unknown` because no annotation was provided, preserving the freedom to append different types later.

> **Note:** The ty team has clarified that this specific behavior stems from incomplete inference of generic container literals, not a deliberate design choice. Future versions of ty may infer `list[int]` here. However, the *gradual guarantee* principle would still allow `my_list.append("foo")` if the list had no annotation — ty would likely represent it as `list[int | Unknown]` or similar.

**The trade-off:** Pyrefly catches accidental mixed-type lists. ty allows idiomatic Python patterns where containers hold heterogeneous values without forcing you to spell out the union type.

---

## Divergence 3: Return Type Inference Through `Any`

```python
from typing import Any

def foo(imp: Any):
    return str(imp)

a = foo(123)
reveal_type(a)
a + 1
```

| Tool     | `reveal_type(a)` | `a + 1` |
|----------|------------------|---------|
| **Pyrefly** | `str` | ❌ ERROR: `+` not supported between `str` and `int` |
| **ty**      | `Unknown` | ✅ No error |
| mypy     | `Any` | ✅ No error |
| Pyright  | `str` | ❌ ERROR |

**What's happening:** Even though the parameter `imp` is typed as `Any`, Pyrefly (and Pyright) trace through the function body, see the `str()` call, and infer the return type as `str`. This lets them catch the `a + 1` bug downstream.

ty treats the result as `Unknown` because the function takes `Any` — the *gradual guarantee* means ty won't infer specifics that could introduce new errors in calling code.

**The trade-off:** Pyrefly provides deeper checking across function boundaries. ty avoids cascading false positives when `Any` types propagate through a codebase (common in legacy code or when using untyped third-party libraries).

---

## Divergence 4: Heterogeneous Collection Inference

```python
my_list = [1, "b", None]
val = my_list.pop(1)
reveal_type(val)
new_val = val * 2
```

| Tool     | `reveal_type(val)` | `val * 2` |
|----------|-------------------|-----------|
| **Pyrefly** | `int \| str \| None` | ❌ ERROR: `*` not supported between `None` and `int` |
| **ty**      | `Unknown` | ✅ No error |
| mypy     | `object` | ❌ ERROR (but for wrong reason) |
| Pyright  | `Unknown` | ✅ No error |

**What's happening:** Pyrefly correctly infers the union `int | str | None` from the heterogeneous list, and catches the potential `None * 2` operation. This is one of Pyrefly's showcase features — it resolves exact types through complex data flow even without annotations.

---

## Divergence 5: Intersection and Negation Types (ty exclusive)

ty is currently the only Python type checker with first-class support for **intersection** (`A & B`) and **negation** (`~A`) types. These enable significantly more precise narrowing:

```python
from typing import final

class WithX:
    x: int

@final
class Other:
    pass

def foo(obj: WithX | Other):
    if hasattr(obj, "x"):
        reveal_type(obj)
```

| Tool     | `reveal_type(obj)` |
|----------|-------------------|
| **Pyrefly** | `Other \| WithX` (unchanged) |
| **ty**      | `WithX` ✅ |
| mypy     | `WithX \| Other` (unchanged) |
| Pyright  | `WithX \| Other` (unchanged) |

**How ty reasons:** Since `Other` is `@final` (cannot be subclassed), and `Other` doesn't have an `x` attribute, it is impossible for `obj` to be `Other` inside the `hasattr` guard. ty uses intersection types internally:

```
(WithX | Other) & <Protocol with 'x'>
→ (WithX & <Protocol with 'x'>) | (Other & <Protocol with 'x'>)
→ WithX | Never
→ WithX
```

### Negation Type Example

```python
class MyClass:
    ...

class MySubclass(MyClass):
    ...

def bar(obj: MyClass):
    if not isinstance(obj, MySubclass):
        reveal_type(obj)
```

| Tool     | `reveal_type(obj)` |
|----------|-------------------|
| **Pyrefly** | `MyClass` |
| **ty**      | `MyClass & ~MySubclass` ✅ |
| mypy     | `MyClass` |
| Pyright  | `MyClass` |

ty tracks that `obj` is specifically "a `MyClass` that is not a `MySubclass`" — a distinction no other checker currently expresses.

---

## Divergence 6: Generics Resolution

Pyrefly invested heavily in generics from the start. Several cases where Pyrefly resolves generics that ty does not:

```python
from typing import Callable

# Case 1: Generic class with explicit type param, no constructor arg
class C[T]:
    x: T

c: C[int] = C()
reveal_type(c.x)
# Pyrefly: int  ✅
# ty:      Unknown  ➖

# Case 2: Bounded type with callable
def func[T: Callable[[int], int]](a: T, b: int) -> T:
    reveal_type(a(b))
    # Pyrefly: int  ✅
    # ty:      ERROR (Object of type T is not callable)  ➖
    return a
```

However, both tools currently struggle with covariance/contravariance:

```python
class A[X]:
    def f(self) -> "B[X]": ...

class B[Y]:
    def h(self) -> "B[Y]": ...

def cast_a(a: A[bool]) -> A[int]:
    return a  # Should be allowed (bool is subtype of int)
# Pyrefly: ❌ ERROR
# ty:      ❌ ERROR
# mypy:    ✅ No error
# Pyright: ✅ No error
```

---

## Performance Comparison

Both tools are dramatically faster than their predecessors, but they differ measurably. Independent benchmarks on a MacBook M4 (from Edward Li's PyCon 2025 analysis):

### PyTorch (`torch/` subdirectory)

| Tool     | Time  | Relative |
|----------|-------|----------|
| **ty**      | 1.1s  | 1× |
| **Pyrefly** | 2.3s  | 2.1× |
| mypy     | 24.7s | 22× |
| Pyright  | 48.1s | 43× |

### Django (full repository)

| Tool     | Time  | Relative |
|----------|-------|----------|
| **ty**      | 0.58s | 1× |
| **Pyrefly** | 0.91s | 1.6× |
| Pyright  | 16.3s | 28× |

### Incremental Performance (after editing one file)

ty's advantage grows dramatically for incremental updates. After editing a file in the PyTorch repository:

| Tool     | Incremental Update |
|----------|-------------------|
| **ty**      | 4.7ms |
| Pyright  | 386ms |
| **Pyrefly** | 2.38s |

This is because ty uses **fine-grained incrementality** via the Salsa framework (the same system powering rust-analyzer). Changing a single function triggers re-analysis of only that function and its dependents.

Pyrefly uses **module-level incrementality** with a custom engine. Changing a single function re-analyzes the entire module plus dependent modules. The Pyrefly team's rationale: module-level incrementality is already fast enough in Rust, and fine-grained tracking adds significant codebase complexity with diminishing returns.

---

## Type Narrowing: Different Strengths

Both tools support advanced narrowing, but with different emphases.

### Pyrefly's Narrowing Highlights

Pyrefly supports several narrowing patterns that are unique or more complete:

```python
from typing import Literal, assert_type

# Tuple length narrowing
type XY = tuple[float, float]
type RGB = tuple[int, int, int]
type Vec = XY | RGB

def describe(v: Vec) -> None:
    if len(v) == 2:
        assert_type(v, XY)   # Pyrefly knows it can't be RGB
    else:
        assert_type(v, RGB)  # Pyrefly knows it can't be XY

# Tagged union narrowing
from dataclasses import dataclass

@dataclass
class Dog:
    kind: Literal["dog"]
    bark_volume: int

@dataclass
class Cat:
    kind: Literal["cat"]
    purr_frequency: float

def describe(pet: Dog | Cat):
    if pet.kind == "dog":
        assert_type(pet, Dog)  # Narrowed by tag field

# getattr-based narrowing
class C:
    flag: bool

def func(x: C) -> None:
    if getattr(x, "flag"):
        assert_type(x.flag, Literal[True])
```

### ty's Narrowing Highlights

ty's intersection/negation foundation enables narrowing that other checkers cannot express:

```python
# hasattr narrowing with final classes (shown above)
# isinstance negation (MyClass & ~MySubclass)

# Reachability analysis
import sys

def platform_specific():
    if sys.platform == "win32":
        import winreg  # ty knows this is reachable only on Windows
    else:
        import posixpath  # ty knows this is reachable only on non-Windows
```

---

## Error Messages

ty places significant emphasis on diagnostic quality, drawing inspiration from the Rust compiler. ty's error messages include multi-file context, span annotations, and explanations of *why* something is wrong:

**ty error example (function argument mismatch):**
```
error[invalid-argument-type]: Argument to this parameter is incorrect
  --> src/main.py:5:12
  |
5 |     result = add(1, "hello")
  |                     ^^^^^^^ Expected `int`, found `str`
  |
  --> src/main.py:1:22
  |
1 | def add(a: int, b: int) -> int:
  |                    ^^^ Parameter declared as `int` here
```

Pyrefly's errors are more traditional single-line diagnostics, comparable to mypy and Pyright:
```
ERROR: Argument `Literal["hello"]` is not assignable to parameter `b`
  with type `int` in function `add`
```

---

## Configuration and Ecosystem Integration

### Pyrefly

- Config in `pyrefly.toml` or `[tool.pyrefly]` in `pyproject.toml`
- Can import existing mypy/Pyright configs via `pyrefly init`
- Per-error toggling: `[errors]` section lets you enable/disable specific error codes
- Supports `untyped-def-behavior` setting to control inference aggressiveness
- IDE: VS Code extension, Neovim, Zed, Helix, Emacs, Positron, JupyterLab

```toml
# pyrefly.toml
python-version = "3.12"
project-includes = ["src"]
untyped-def-behavior = "check-and-infer-return-type"

[errors]
bad-assignment = true
missing-return-type = false
```

### ty

- Config in `[tool.ty]` in `pyproject.toml`
- Granular rule configuration with per-rule severity (`error`, `warn`, `ignore`)
- `[[tool.ty.overrides]]` sections for path-specific rule configurations
- Designed for gradual adoption — start with warnings, promote to errors
- IDE: VS Code/Cursor extension, Neovim, PyCharm, other LSP-compatible editors

```toml
# pyproject.toml
[tool.ty.environment]
python-version = "3.12"

[tool.ty.rules]
unresolved-reference = "error"
invalid-assignment = "error"
invalid-argument-type = "warn"    # start as warning
possibly-unresolved-reference = "warn"

# Stricter rules for core modules
[[tool.ty.overrides]]
include = ["src/core/**"]

[tool.ty.overrides.rules]
invalid-argument-type = "error"   # promote to error
deprecated = "error"

# Relaxed rules for tests
[[tool.ty.overrides]]
include = ["tests/**"]

[tool.ty.overrides.rules]
invalid-assignment = "ignore"
```

---

## Framework and Library Support

### Pyrefly

- Built-in support for **Pydantic** and **Django** (no plugins, no config)
- Automatic type stubs for popular third-party libraries
- Jupyter notebook support
- `pyrefly autotype` command to auto-add type annotations to untyped code

### ty

- No plugin system by design (Astral considers cross-tool interchangeability a feature)
- Plans to implement popular framework support directly
- Jupyter notebook support with cross-cell analysis
- Long-term roadmap includes integration with Ruff for dead code elimination, unused dependency detection, type-aware linting, and more

---

## The `Unknown` Type (ty-specific concept)

ty introduces a distinction between **explicit `Any`** and **implicit `Unknown`**:

- `Any` — the programmer *deliberately* opted out of typing (e.g., `x: Any`)
- `Unknown` — the type checker *couldn't determine* the type (no annotation provided)

This distinction matters because `Any` propagates silently (by design), while `Unknown` can be combined with other type information using unions:

```python
class Message:
    data = None  # No annotation

msg = Message()
reveal_type(msg.data)
# ty: Unknown | None
# (Unknown = "we don't know what else this could be")
# (None = "but we know None is definitely possible")

msg.data = {"color": "blue"}  # Allowed — Unknown permits this
```

Pyrefly doesn't make this distinction — unannotated values either get inferred to a specific type or fall back to the standard `Any`.

---

## Conformance with the Typing Specification

The Python Typing Council maintains a conformance test suite. As of late 2025:

| Tool     | Conformance |
|----------|------------|
| Pyright  | ~69% |
| **Pyrefly** | ~58% |
| **ty**      | ~15% |
| mypy     | ~50% |

However, these numbers are misleading. The conformance suite focuses heavily on edge cases and advanced typing features. Many tests target scenarios most developers never encounter. In practice, ty performs well for everyday Python code despite the low conformance score.

Both tools are rapidly improving their conformance, with weekly releases closing gaps.

---

## Summary: When to Choose Which

### Choose Pyrefly if:

- You want **maximum inference** — catching bugs even in untyped code
- You work on a **large monorepo** where Meta-scale performance matters
- You're migrating from **mypy or Pyright** and want similar error behavior
- You use **Pydantic or Django** and want built-in support now
- You want an **autotype** command to bootstrap annotations in legacy code
- You value **higher typing spec conformance** today

### Choose ty if:

- You prefer **fewer false positives** and adding types gradually
- You want **best-in-class incremental performance** (sub-5ms IDE updates)
- You're already in the **Astral ecosystem** (uv, ruff) and want tool cohesion
- You want **intersection and negation types** for the most precise narrowing
- You value **high-quality error messages** with multi-file context
- You want **path-specific rule overrides** for gradual adoption
- You care about the **long-term Ruff integration** roadmap (dead code, type-aware linting)

### The Bigger Picture

These tools aren't just competing — they're pushing each other forward. Pyrefly's aggressive inference and ty's gradual guarantee represent two valid points on a spectrum, and both teams have indicated their feature sets will likely converge over time.

For most developers, the practical advice is: **try both** and see which philosophy matches your codebase and workflow. Both are free, both install with `pip` or `uv`, and both will get significantly better every week.

```bash
# Try Pyrefly
pip install pyrefly   # or: uvx pyrefly check
pyrefly check

# Try ty
pip install ty        # or: uvx ty check
ty check
```
