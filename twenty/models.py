from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Reply(BaseModel):
    answer: Literal["yes", "no", "sometimes", "unclear"]

    @field_validator("answer", mode="before")
    @classmethod
    def tidy(cls, value):
        if isinstance(value, str):
            value = value.strip().strip(".!").lower()
            return {"unsure": "unclear", "maybe": "sometimes"}.get(value, value)
        return value


class Hint(BaseModel):
    hint: str = Field(max_length=200)
