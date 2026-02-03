"""Divergence 5: Intersection and Negation Types (ty exclusive)

Document claims:
- ty narrows `obj` to `WithX` after hasattr check
- Pyrefly keeps it as `Other | WithX` (unchanged)
"""

from typing import final


class WithX:
    x: int


@final
class Other:
    pass


def foo(obj: WithX | Other):
    if hasattr(obj, "x"):
        reveal_type(obj)  # Document claims: ty narrows to WithX


# Negation example
class MyClass:
    ...


class MySubclass(MyClass):
    ...


def bar(obj: MyClass):
    if not isinstance(obj, MySubclass):
        reveal_type(obj)  # Document claims: ty shows MyClass & ~MySubclass
