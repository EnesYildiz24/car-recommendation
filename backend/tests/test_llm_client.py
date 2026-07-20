"""anthropic_structured darf bei einer Antwort, die syntaktisch ein
Tool-Use-Block ist, aber nicht gegen das Zielschema validiert (z. B. ein
Literal-Feld mit einem Platzhalterwert wie "<UNKNOWN>" statt eines
gültigen Enum-Werts — live beobachtet bei einem Prompt-Injection-
Versuch), nicht mit einer rohen ValidationError crashen, sondern wie
"kein Ergebnis" behandelt werden (None), damit der Aufrufer die
bestehende None-Behandlung greift statt eines unkontrollierten 500ers."""
from types import SimpleNamespace
from typing import Literal

from pydantic import BaseModel

from app.llm.client import anthropic_structured


def _make_fake_client(tool_input: dict, tool_name: str = "extract"):
    block = SimpleNamespace(type="tool_use", name=tool_name, input=tool_input)
    response = SimpleNamespace(
        content=[block],
        stop_reason="tool_use",
        usage=SimpleNamespace(input_tokens=10, output_tokens=5),
    )

    class _FakeMessages:
        def create(self, **kwargs):
            return response

    class _FakeClientWithOptions:
        def with_options(self, **kwargs):
            return SimpleNamespace(messages=_FakeMessages())

    return _FakeClientWithOptions()


class _StrictSchema(BaseModel):
    body_type: Literal["kleinwagen", "suv"]


def test_returns_none_on_schema_validation_error_instead_of_raising():
    client = _make_fake_client({"body_type": "<UNKNOWN>"}, tool_name="extract")
    result = anthropic_structured(
        client,
        model="claude-haiku-4-5",
        max_tokens=100,
        schema_model=_StrictSchema,
        messages=[{"role": "user", "content": "test"}],
        tool_name="extract",
    )
    assert result is None


def test_returns_valid_model_on_conforming_input():
    client = _make_fake_client({"body_type": "suv"}, tool_name="extract")
    result = anthropic_structured(
        client,
        model="claude-haiku-4-5",
        max_tokens=100,
        schema_model=_StrictSchema,
        messages=[{"role": "user", "content": "test"}],
        tool_name="extract",
    )
    assert result is not None
    assert result.body_type == "suv"
