"""Divergence 3: Return Type Inference Through `Any`

Document claims:
- Pyrefly: infers return as `str`, errors on `a + 1`
- ty: infers return as `Unknown`, allows `a + 1`
"""

from typing import Any


def foo(imp: Any):
    return str(imp)


a = foo(123)
reveal_type(a)
a + 1  # Document claims: Pyrefly errors, ty allows
