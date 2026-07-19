from functools import lru_cache
from pathlib import Path
from typing import TypeVar

from anthropic import Anthropic
from openai import OpenAI
from pydantic import BaseModel

from app.config import settings

FIXTURE_DIR = Path(__file__).parent / "fixtures"

T = TypeVar("T", bound=BaseModel)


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


def anthropic_structured(
    client: Anthropic,
    *,
    model: str,
    max_tokens: int,
    schema_model: type[T],
    messages: list[dict],
    system: str | None = None,
    tool_name: str = "extract",
) -> T | None:
    """Erzwingt strukturierte Ausgabe über einen Tool-Call statt über
    output_config.format (was client.messages.parse() intern nutzt).

    Bei Haiku 4.5 kann der json_schema-Modus bei verschachtelten Schemas und
    längeren Konversationen minutenlang hängen und mit stop_reason=max_tokens
    bei praktisch leerem Text abbrechen (live beobachtet: bis zu 207s). Der
    Tool-Use-Weg liefert dieselbe Struktur zuverlässig und in Sekunden.
    """
    kwargs: dict = {}
    if system is not None:
        kwargs["system"] = system
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        tools=[
            {
                "name": tool_name,
                "description": "Liefert das Ergebnis in strukturierter Form.",
                "input_schema": schema_model.model_json_schema(),
            }
        ],
        tool_choice={"type": "tool", "name": tool_name},
        messages=messages,
        **kwargs,
    )
    for block in response.content:
        if block.type == "tool_use" and block.name == tool_name:
            return schema_model.model_validate(block.input)
    return None
