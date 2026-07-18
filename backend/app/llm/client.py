from pathlib import Path

from openai import OpenAI

from app.config import settings

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def is_mock() -> bool:
    return settings.mock_llm or not settings.openai_api_key


def get_client() -> OpenAI:
    return OpenAI(api_key=settings.openai_api_key)
