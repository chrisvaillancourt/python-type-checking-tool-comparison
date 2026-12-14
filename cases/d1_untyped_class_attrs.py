"""Untyped class attributes.

Class attributes initialized without an annotation, then reassigned with a
value of another type. A checker that treats the initializer as the declared
type reports the reassignment; one that keeps the attribute open does not.
"""

from typing import reveal_type


class Settings:
    timeout = None
    retries = 3


settings = Settings()
reveal_type(settings.timeout)  # reveal: `timeout = None`
settings.timeout = 30  # probe: assign an int to `timeout`
reveal_type(settings.retries)  # reveal: `retries = 3`
settings.retries = "3"  # probe: assign a str to `retries`
