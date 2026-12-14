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
