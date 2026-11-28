from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Config:
    claude_api_key: str = os.environ.get("ANTHROPIC_API_KEY", "")
    gemini_api_key: str = os.environ.get("GEMINI_API_KEY", "")
    claude_model: str = "claude-haiku-4-5-20251001"
    gemini_model: str = "gemini-3.8-flash"
    timeout: int = 30
    project_id: str = os.environ.get("GOOGLE_CLOUD_PROJECT", "")


def load_config() -> Config:
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
    has_any = bool(anthropic_key) or bool(os.environ.get("GEMINI_API_KEY"))
    if not has_any:
        raise ValueError("No AI provider configured. Set ANTHROPIC_API_KEY or GEMINI_API_KEY.")
    return Config(
        claude_api_key=anthropic_key,
        gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
        project_id=os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
    )
