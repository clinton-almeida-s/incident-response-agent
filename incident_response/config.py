from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


# Load .env from project root if it exists (one-time, safe to call repeatedly)
_load_dotenv_done = False


def _ensure_env_loaded() -> None:
    global _load_dotenv_done
    if _load_dotenv_done:
        return
    _load_dotenv_done = True
    # Walk up from this file's package to find the repo root
    here = Path(__file__).resolve()
    for parent in [here] + list(here.parents):
        env_file = parent / ".env"
        if env_file.exists():
            load_dotenv(env_file)
            break


@dataclass(frozen=True)
class Config:
    claude_api_key: str = ""
    gemini_api_key: str = ""
    claude_model: str = "claude-haiku-4-5-20251001"
    gemini_model: str = "gemini-3.8-flash"
    timeout: int = 30
    project_id: str = ""


def load_config() -> Config:
    _ensure_env_loaded()
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
    has_any = bool(anthropic_key) or bool(os.environ.get("GEMINI_API_KEY"))
    if not has_any:
        raise ValueError(
            "No AI provider configured. Set ANTHROPIC_API_KEY or GEMINI_API_KEY.\n"
            "Create a .env file in the project root with:\n"
            "  ANTHROPIC_API_KEY=sk-ant-...\n"
            "Or export it in your shell before running."
        )
    return Config(
        claude_api_key=anthropic_key,
        gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
        project_id=os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
    )
