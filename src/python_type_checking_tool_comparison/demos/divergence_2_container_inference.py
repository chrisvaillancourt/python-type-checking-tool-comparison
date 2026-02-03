"""Divergence 2: Container Type Inference

Document claims:
- Pyrefly: infers `list[int]`, errors on append("foo")
- ty: infers `list[Unknown]`, allows append("foo")
"""

my_list = [1, 2, 3]
reveal_type(my_list)
my_list.append("foo")  # Document claims: Pyrefly errors, ty allows
