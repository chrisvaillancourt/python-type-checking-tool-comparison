"""Heterogeneous list literal.

A list literal mixing `int`, `str` and `None`. Checkers that infer the union
catch the possible `None * 2`.
"""

from typing import reveal_type

items = [1, "b", None]
item = items.pop(1)
reveal_type(item)  # reveal: `items.pop(1)`
doubled = item * 2  # probe: `item * 2`
