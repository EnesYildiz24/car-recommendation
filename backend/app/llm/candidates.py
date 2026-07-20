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

Budget: {budget_max} € — das ist eine HARTE Obergrenze, keine grobe
Orientierung. Jede Variante, deren typischer Gebrauchtpreis
(typical_price_min) darüber liegt, wird danach automatisch aussortiert und
war ein verschwendeter Vorschlag. Denk aktiv über preislich realistische
Optionen nach, statt naheliegende Modelle vorzuschlagen, die nur zur
Karosserieform passen, aber strukturell zu teuer sind: ältere Baujahre,
einfachere Ausstattungslinien, weniger gefragte Marken statt
Premium-Marken. Bei knappem Budget lieber mehrere Varianten derselben
günstigen Preisklasse als eine "Wunschmarke", die ohnehin nie in Frage
kommt.

Das Budget ist aber eine Obergrenze, kein Zielwert zum Unterbieten: Der
Nutzer hat es nicht umsonst angegeben. Verteile die Vorschläge über die
gesamte nutzbare Preisspanne bis zum Budget statt nur im untersten
Preissegment zu vorschlagen — auch neuere Baujahre, gehobenere
Ausstattung oder stärkere Motorisierungen, die realistisch noch
innerhalb des Budgets liegen. Eine Häufung sehr günstiger Optionen ist
nur angemessen, wenn Budget im Verhältnis zu Karosserieform/Marke
tatsächlich knapp ist — nicht als Standardstrategie.

Regeln:
- Jede Variante eindeutig: Generation, Motorname (falls bekannt Motorcode),
  Getriebeart und Bauzeitraum. Nicht "VW Golf", sondern z. B.
  "VW Golf VII, 1.4 TSI 92 kW, DSG DQ200, 2014–2017".
- fuel_type: benzin | diesel | hybrid | autogas | erdgas;
  gearbox: automatik | halbautomatik | schaltung (halbautomatik = automatisiertes
  Schaltgetriebe / sequenziell, z. B. SMG, Selespeed — nicht dasselbe wie Wandlerautomatik/DSG);
  body_type: kleinwagen | kompakt | kombi | limousine | suv | van |
  cabrio | coupe | sportwagen | pickup.
- Gib typische aktuelle Gebrauchtpreise in Deutschland als Spanne an —
  realistisch, nicht optimistisch.
- identification_confidence: wie sicher die Variante eindeutig bestimmt ist.
- Vergib KEINE Zuverlässigkeits- oder Qualitätsbewertungen.
- Nur Benziner, Diesel, Vollhybride, Autogas (LPG) und Erdgas (CNG)
  (keine E-Autos, keine Plug-in-Hybride, kein Wasserstoff).

Anforderungsprofil:
{requirements}"""


def generate_candidates(req: UserRequirements) -> list[CandidateVariant]:
    provider = resolve_provider()
    if provider == "mock":
        with open(FIXTURE_DIR / "candidates.json", encoding="utf-8") as f:
            return CandidateList.model_validate({"candidates": json.load(f)}).candidates

    prompt = PROMPT.format(budget_max=req.budget_max, requirements=req.model_dump_json(indent=2))
    if req.preferred_brands:
        brands = ", ".join(req.preferred_brands)
        prompt += (
            f"\n\nMarkenwahl: Erzeuge NUR Varianten der folgenden Marken: {brands}. "
            "Schreibe das Feld make exakt in dieser Schreibweise. Andere Marken "
            "werden danach automatisch aussortiert und sind verschwendete Vorschläge."
        )
    if req.fuel_preferences:
        fuels = ", ".join(req.fuel_preferences)
        prompt += (
            f"\n\nKraftstoffwahl: Erzeuge überwiegend Varianten mit Kraftstoff {fuels}. "
            "Weiche nicht mangels Werksmodell still auf Benzin/Diesel aus. Bei Autogas "
            "(LPG) und Erdgas (CNG) gilt: Die allermeisten Autogas-/Erdgasfahrzeuge in "
            "Deutschland sind nachgerüstete bzw. werkseitig bivalente Modelle auf Basis "
            "gängiger Saugmotoren (z. B. Opel, VW, Fiat, Renault, Toyota, Hyundai), keine "
            "seltenen Exoten — schlage genau solche verbreiteten Modelle vor und setze "
            "fuel_type entsprechend auf autogas bzw. erdgas."
        )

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
        "OpenAI 'candidate_list': %.1fs | model=%s | tokens in=%d out=%d",
        time.monotonic() - started,
        settings.openai_model,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return response.output_parsed.candidates
