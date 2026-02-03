"""Divergence 1: Untyped Class Attributes

Document claims:
- Pyrefly: reveals `None`, errors on reassignment
- ty: reveals `Unknown | None`, allows reassignment
"""


class MyClass:
    attr = None


foo = MyClass()
reveal_type(foo.attr)
foo.attr = 1  # Document claims: Pyrefly errors, ty allows
