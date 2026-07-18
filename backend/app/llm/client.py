from functools import lru_cache
from pathlib import Path

from anthropic import Anthropic
from openai import OpenAI

from app.config import settings

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def resolve_provider() -> str:
    """anthropic | openai | mock. "auto" nimmt den Provider, für den ein
    API-Key gesetzt ist (Anthropic vor OpenAI); ohne Key bleibt es beim Mock."""
    if settings.mock_llm:
        return "mock"
    if settings.llm_provider != "auto":
        return settings.llm_provider
    if settings.anthropic_api_key:
        return "anthropic"
    if settings.openai_api_key:
        return "openai"
    return "mock"


def is_mock() -> bool:
    return resolve_provider() == "mock"


@lru_cache
def get_anthropic_client() -> Anthropic:
    return Anthropic(api_key=settings.anthropic_api_key)


def get_client() -> OpenAI:
    return OpenAI(api_key=settings.openai_api_key)
