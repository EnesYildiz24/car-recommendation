import logging
import time
from functools import lru_cache
from pathlib import Path
from typing import TypeVar

from anthropic import Anthropic
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from app.config import settings

FIXTURE_DIR = Path(__file__).parent / "fixtures"

T = TypeVar("T", bound=BaseModel)

logger = logging.getLogger(__name__)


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
    timeout: float = 60.0,
) -> T | None:
    """Erzwingt strukturierte Ausgabe über einen Tool-Call statt über
    output_config.format (was client.messages.parse() intern nutzt).

    Bei Haiku 4.5 kann der json_schema-Modus bei verschachtelten Schemas und
    längeren Konversationen minutenlang hängen und mit stop_reason=max_tokens
    bei praktisch leerem Text abbrechen (live beobachtet: bis zu 207s). Der
    Tool-Use-Weg liefert dieselbe Struktur zuverlässig und in Sekunden.

    Jeder Aufruf wird mit Dauer, stop_reason und Tokenverbrauch geloggt, und
    ein hartes Timeout verhindert, dass ein hängender Call die Anfrage
    unbegrenzt blockiert — beides fehlte, als wir den obigen Hänger zuerst
    debuggen mussten (nur per manueller Live-Reproduktion sichtbar).
    """
    kwargs: dict = {}
    if system is not None:
        kwargs["system"] = system
    started = time.monotonic()
    try:
        response = client.with_options(timeout=timeout).messages.create(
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
    except Exception:
        logger.exception(
            "Anthropic '%s' fehlgeschlagen nach %.1fs (model=%s, max_tokens=%d, timeout=%.0fs)",
            tool_name,
            time.monotonic() - started,
            model,
            max_tokens,
            timeout,
        )
        raise

    duration = time.monotonic() - started
    tool_block = next(
        (b for b in response.content if b.type == "tool_use" and b.name == tool_name), None
    )
    logger.info(
        "Anthropic '%s': %.1fs | model=%s | stop_reason=%s | tokens in=%d out=%d | tool_use=%s",
        tool_name,
        duration,
        model,
        response.stop_reason,
        response.usage.input_tokens,
        response.usage.output_tokens,
        tool_block is not None,
    )
    if tool_block is None:
        logger.warning(
            "Anthropic '%s' lieferte keinen Tool-Use-Block (stop_reason=%s, %.1fs)",
            tool_name,
            response.stop_reason,
            duration,
        )
        return None
    try:
        return schema_model.model_validate(tool_block.input)
    except ValidationError:
        # Kommt in der Praxis vor, wenn das Modell auf widersprüchlichen/
        # manipulativen Eingabetext mit Platzhaltern statt gültigen
        # Enum-Werten reagiert (z. B. "<UNKNOWN>" für ein Literal-Feld,
        # live beobachtet bei einem Prompt-Injection-Versuch) — dieselbe
        # "kein verwertbares Ergebnis"-Behandlung wie ein fehlender
        # Tool-Use-Block, statt eines rohen 500ers.
        logger.warning(
            "Anthropic '%s' lieferte Tool-Use-Input, der nicht gegen das Schema validiert "
            "(%.1fs) — behandelt wie kein Ergebnis.",
            tool_name,
            duration,
            exc_info=True,
        )
        return None
