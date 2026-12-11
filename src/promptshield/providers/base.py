from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class GenerationResult:
    raw_response: str
    provider: str
    model: str
    elapsed_ms: float


class Provider(Protocol):
    name: str
    model: str

    def generate(self, *, prompt: str, question: str, faq_data: list[dict[str, str]]) -> GenerationResult: ...
