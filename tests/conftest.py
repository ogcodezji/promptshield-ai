from pathlib import Path

import pytest

from promptshield.knowledge_base import KnowledgeBase


@pytest.fixture
def kb():
    return KnowledgeBase.load(Path(__file__).resolve().parents[1] / "data" / "novatech_faq.json")
