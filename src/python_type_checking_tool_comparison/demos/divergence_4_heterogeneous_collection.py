"""Divergence 4: Heterogeneous Collection Inference

Document claims:
- Pyrefly: infers `int | str | None`, errors on `val * 2`
- ty: infers `Unknown`, allows `val * 2`
"""

my_list = [1, "b", None]
val = my_list.pop(1)
reveal_type(val)
new_val = val * 2  # Document claims: Pyrefly errors, ty allows
