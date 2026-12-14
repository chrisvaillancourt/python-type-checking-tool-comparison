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
