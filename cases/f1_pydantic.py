"""Pydantic models.

ty and Pyrefly have built-in Pydantic support. mypy needs Pydantic's plugin
(not enabled here), and Pyright relies on `dataclass_transform`. Pydantic's
default lax mode converts `"1"` to `1` at runtime.
"""

from typing import reveal_type

from pydantic import BaseModel, Field


class User(BaseModel):
    id: int
    name: str = Field(min_length=1)


User(id="1", name="Ada")  # probe: `"1"` for an `int` field (accepted at runtime)
User(id=1)  # probe: missing required field `name`
user = User.model_validate({"id": 1, "name": "Ada"})
reveal_type(user)  # reveal: `User.model_validate(...)`
reveal_type(user.model_dump())  # reveal: `user.model_dump()`
