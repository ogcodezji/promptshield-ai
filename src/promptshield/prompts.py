"""Versioned system instructions; source facts are passed separately."""
from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parents[2] / "prompts"
DEFAULT_PROMPT_VERSION = "v1.0.0"


def load_prompt(version: str = DEFAULT_PROMPT_VERSION) -> str:
    if not version.replace(".", "").replace("v", "").isalnum():
        raise ValueError("Invalid prompt version")
    path = PROMPT_DIR / f"{version}.txt"
    if not path.is_file():
        raise FileNotFoundError(f"Prompt version not found: {version}")
    return path.read_text(encoding="utf-8")


def list_prompt_versions() -> list[str]:
    return sorted(p.stem for p in PROMPT_DIR.glob("v*.txt"))
