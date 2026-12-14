"""Narrowing patterns.

Three narrowing patterns the January doc listed as Pyrefly highlights.
"""

from dataclasses import dataclass
from typing import Literal, reveal_type


class Config:
    def __init__(self, flag: bool) -> None:
        self.flag = flag


def by_getattr(config: Config) -> None:
    if getattr(config, "flag"):
        reveal_type(config.flag)  # reveal: `config.flag` after `if getattr(config, "flag")`


type XY = tuple[float, float]
type RGB = tuple[int, int, int]


def by_length(value: XY | RGB) -> None:
    if len(value) == 2:
        reveal_type(value)  # reveal: `XY | RGB` after `len(value) == 2`


@dataclass
class Dog:
    kind: Literal["dog"]
    bark_volume: int


@dataclass
class Cat:
    kind: Literal["cat"]
    purr_frequency: float


def by_tag(pet: Dog | Cat) -> None:
    if pet.kind == "dog":
        reveal_type(pet)  # reveal: `Dog | Cat` after `pet.kind == "dog"`
