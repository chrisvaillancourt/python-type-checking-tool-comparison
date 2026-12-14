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
