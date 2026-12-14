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
