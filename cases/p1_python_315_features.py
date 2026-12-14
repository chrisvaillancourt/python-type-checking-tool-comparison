"""Typing features new in Python 3.15.

PEP 661 sentinels, PEP 728 `TypedDict` extra items and PEP 747 `TypeForm`.
Every line here except the two marked invalid is valid.
"""

from typing import TypedDict, TypeForm, reveal_type

MISSING = sentinel("MISSING")


def get(value: int | MISSING = MISSING) -> int:
    if value is MISSING:
        return 0
    reveal_type(value)  # reveal: `int | MISSING` after `value is MISSING` returns
    return value


class Movie(TypedDict, extra_items=int):  # probe: `TypedDict` with `extra_items=int`
    name: str


valid: Movie = {"name": "Blade Runner", "year": 1982}  # probe: extra `int` item (valid)
invalid: Movie = {"name": "Blade Runner", "year": "1982"}  # probe: extra `str` item (invalid)


def show(form: TypeForm[int | str]) -> None:
    print(form)


show(int | str)  # probe: pass `int | str` as `TypeForm[int | str]` (valid)
show(bytes)  # probe: pass `bytes` as `TypeForm[int | str]` (invalid)
