"""Kandidatengenerierung: ~15 konkrete Fahrzeugvarianten zum Profil.

Die KI benennt Varianten mit Motor, Getriebe und Bauzeitraum sowie grobe
Marktpreise für die Vorfilterung — aber noch keine Zuverlässigkeitsscores.
"""

import json

from pydantic import BaseModel

from app.config import settings
from app.llm.client import FIXTURE_DIR, get_client, is_mock
from app.schemas.requirements import UserRequirements
from app.schemas.vehicle import CandidateVariant


class CandidateList(BaseModel):
    candidates: list[CandidateVariant]


PROMPT = """Du bist ein Experte für den deutschen Gebrauchtwagenmarkt.
Erzeuge etwa 15 konkrete Fahrzeugvarianten, die zum Anforderungsprofil passen.

Regeln:
- Jede Variante eindeutig: Generation, Motorname (falls bekannt Motorcode),
  Getriebeart und Bauzeitraum. Nicht "VW Golf", sondern z. B.
  "VW Golf VII, 1.4 TSI 92 kW, DSG DQ200, 2014–2017".
- Gib typische aktuelle Gebrauchtpreise in Deutschland als Spanne an.
- identification_confidence: wie sicher die Variante eindeutig bestimmt ist.
- Vergib KEINE Zuverlässigkeits- oder Qualitätsbewertungen.
- Nur Benziner, Diesel und Vollhybride (keine E-Autos, keine Plug-in-Hybride).

Anforderungsprofil:
{requirements}"""


def generate_candidates(req: UserRequirements) -> list[CandidateVariant]:
    if is_mock():
        with open(FIXTURE_DIR / "candidates.json", encoding="utf-8") as f:
            return CandidateList.model_validate({"candidates": json.load(f)}).candidates

    client = get_client()
    response = client.responses.parse(
        model=settings.openai_model,
        input=PROMPT.format(requirements=req.model_dump_json(indent=2)),
        text_format=CandidateList,
    )
    return response.output_parsed.candidates
