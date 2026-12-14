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
