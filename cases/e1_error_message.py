"""Error message format.

One wrong argument, used to compare how each checker explains an error.
"""


def add(a: int, b: int) -> int:
    return a + b


result = add(1, "hello")  # probe: `add(1, "hello")`
