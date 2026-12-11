"""Strict contracts for incoming requests and structured assistant responses."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    question: StrictStr = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must contain non-whitespace text")
        return value


class AssistantResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["answered", "uncertain", "rejected", "error"]
    answer: StrictStr = Field(min_length=1, max_length=3000)
    source_ids: list[StrictStr] = Field(max_length=8)
    uncertainty: StrictStr = Field(max_length=1000)
    reason: StrictStr = Field(max_length=1000)

    @field_validator("answer")
    @classmethod
    def answer_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("answer must contain non-whitespace text")
        return value

    @field_validator("source_ids")
    @classmethod
    def source_ids_must_be_unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("source_ids must be unique")
        return value
