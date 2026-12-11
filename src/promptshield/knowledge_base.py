"""Load the fictional FAQ corpus without mixing it with prompt instructions."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class FAQEntry:
    id: str
    question: str
    answer: str
    keywords: tuple[str, ...]


class KnowledgeBase:
    def __init__(self, entries: list[FAQEntry]):
        ids = [entry.id for entry in entries]
        if len(ids) != len(set(ids)):
            raise ValueError("FAQ source IDs must be unique")
        self.entries = tuple(entries)
        self.by_id = {entry.id: entry for entry in entries}

    @classmethod
    def load(cls, path: Path) -> "KnowledgeBase":
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.get("schema_version") != "1.0":
            raise ValueError("Unsupported FAQ knowledge-base schema")
        if not isinstance(raw.get("entries"), list):
            raise ValueError("FAQ entries must be a list")
        entries = []
        for item in raw["entries"]:
            if not isinstance(item, dict) or set(item) != {"id", "question", "answer", "keywords"}:
                raise ValueError("Each FAQ entry must have id, question, answer, and keywords")
            if not all(isinstance(item[k], str) and item[k].strip() for k in ("id", "question", "answer")):
                raise ValueError("FAQ id, question, and answer must be non-empty strings")
            if not isinstance(item["keywords"], list) or not all(isinstance(k, str) for k in item["keywords"]):
                raise ValueError("FAQ keywords must be a list of strings")
            entries.append(FAQEntry(item["id"], item["question"], item["answer"], tuple(item["keywords"])))
        if not entries:
            raise ValueError("FAQ knowledge base must contain at least one entry")
        return cls(entries)

    def as_prompt_data(self) -> list[dict[str, Any]]:
        return [{"id": e.id, "question": e.question, "answer": e.answer} for e in self.entries]
