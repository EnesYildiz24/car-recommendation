"""Kandidatengenerierung: ~15 konkrete Fahrzeugvarianten zum Profil.

Die KI benennt Varianten mit Motor, Getriebe und Bauzeitraum sowie grobe
Marktpreise für die Vorfilterung — aber noch keine Zuverlässigkeitsscores.
"""

import json
import logging
import time

from pydantic import BaseModel

from app.config import settings
from app.llm.client import (
    FIXTURE_DIR,
    anthropic_structured,
    get_anthropic_client,
    get_client,
    resolve_provider,
)
from app.schemas.requirements import UserRequirements
from app.schemas.vehicle import CandidateVariant

logger = logging.getLogger(__name__)


class CandidateList(BaseModel):
    candidates: list[CandidateVariant]


PROMPT = """Du bist ein Experte für den deutschen Gebrauchtwagenmarkt.
Erzeuge etwa 15 konkrete Fahrzeugvarianten, die zum Anforderungsprofil passen.

Regeln:
- Jede Variante eindeutig: Generation, Motorname (falls bekannt Motorcode),
  Getriebeart und Bauzeitraum. Nicht "VW Golf", sondern z. B.
  "VW Golf VII, 1.4 TSI 92 kW, DSG DQ200, 2014–2017".
- fuel_type: benzin | diesel | hybrid; gearbox: automatik | schaltung;
  body_type: kleinwagen | kompakt | kombi | limousine | suv | van |
  cabrio | coupe | sportwagen | pickup.
- Gib typische aktuelle Gebrauchtpreise in Deutschland als Spanne an.
- identification_confidence: wie sicher die Variante eindeutig bestimmt ist.
- Vergib KEINE Zuverlässigkeits- oder Qualitätsbewertungen.
- Nur Benziner, Diesel und Vollhybride (keine E-Autos, keine Plug-in-Hybride).

Anforderungsprofil:
{requirements}"""


def generate_candidates(req: UserRequirements) -> list[CandidateVariant]:
    provider = resolve_provider()
    if provider == "mock":
        with open(FIXTURE_DIR / "candidates.json", encoding="utf-8") as f:
            return CandidateList.model_validate({"candidates": json.load(f)}).candidates

    prompt = PROMPT.format(requirements=req.model_dump_json(indent=2))

    if provider == "anthropic":
        client = get_anthropic_client()
        result = anthropic_structured(
            client,
            model=settings.anthropic_model,
            max_tokens=4096,  # ~15 Kandidaten reichen deutlich unter 16000
            schema_model=CandidateList,
            messages=[{"role": "user", "content": prompt}],
            tool_name="candidate_list",
        )
        if result is None:
            raise RuntimeError("Kandidatengenerierung lieferte kein gültiges Ergebnis")
        return result.candidates

    client = get_client()
    started = time.monotonic()
    response = client.responses.parse(
        model=settings.openai_model,
        input=prompt,
        text_format=CandidateList,
    )
    logger.info(
        "OpenAI 'candidate_list': %.1fs | tokens in=%d out=%d",
        time.monotonic() - started,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return response.output_parsed.candidates
