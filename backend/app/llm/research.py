"""Research-Pipeline: erstellt pro Fahrzeugvariante ein Evidence-Dossier.

Verarbeitungsregeln (siehe Scope-Dokument):
- Jede Aussage braucht eine Quelle mit URL; die KI vergibt keine Endscores.
- Unbekannte Häufigkeit bleibt "unknown", es wird nichts geschätzt.
- Widersprüche werden sichtbar gespeichert, fehlende Evidence benannt.
"""

import json

from pydantic import BaseModel

from app.config import settings
from app.llm.client import FIXTURE_DIR, get_client, is_mock
from app.schemas.evidence import EvidenceClaim
from app.schemas.vehicle import VehicleDossier, VehicleVariant


class DossierExtraction(BaseModel):
    strengths: list[EvidenceClaim] = []
    known_issues: list[EvidenceClaim] = []
    recalls: list[EvidenceClaim] = []
    safety_evidence: list[EvidenceClaim] = []
    cost_evidence: list[EvidenceClaim] = []
    missing_evidence: list[str] = []
    contradictions: list[str] = []


def build_queries(variant: VehicleVariant) -> list[str]:
    name = f"{variant.make} {variant.model} {variant.generation}"
    engine = f"{name} {variant.engine_name}"
    return [
        f"{engine} bekannte Probleme",
        f"{name} Rückruf Deutschland",
        f"{name} ADAC Pannenstatistik",
        f"{name} TÜV Report Mängel",
        f"{name} Euro NCAP",
        f"{name} Gebrauchtwagen Schwachstellen",
        f"{engine} Reparaturkosten Verbrauch",
    ]


RESEARCH_PROMPT = """Recherchiere die folgende Fahrzeugvariante für den deutschen
Gebrauchtwagenmarkt und extrahiere strukturierte Evidence-Claims.

Variante: {variant}

Nutze die Websuche mit Suchanfragen wie:
{queries}

Regeln:
- Jeder Claim braucht source_url, source_name und die Quellenstufe:
  A = KBA, Hersteller, Euro NCAP; B = ADAC, TÜV, lizenzierte Fahrzeugdaten;
  C = etablierte Fachmedien und Langzeittests; D = Foren und Nutzerberichte.
- exact_variant_match: Wie genau passt die Quelle zu Motor, Getriebe und
  Bauzeitraum dieser Variante (nicht nur zum Modell allgemein)?
- Ist die Häufigkeit eines Problems unbekannt, setze frequency="unknown".
  Schätze niemals Häufigkeiten oder Reparaturkosten.
- Vergib keine Gesamtbewertungen oder Scores.
- Trage widersprüchliche Aussagen in contradictions ein.
- Trage fehlende wichtige Informationen in missing_evidence ein.
- Für Euro-NCAP-Ergebnisse: metric_name="euro_ncap_sterne", metric_value=Sterne.
- Für Verbrauchswerte: metric_name="verbrauch_l_100km", metric_value=Liter."""


def _mock_dossier(variant: VehicleVariant) -> VehicleDossier:
    fixture = FIXTURE_DIR / "dossiers" / f"{variant.variant_key}.json"
    if fixture.exists():
        with open(fixture, encoding="utf-8") as f:
            dossier = VehicleDossier.model_validate(json.load(f))
        dossier.search_queries = build_queries(variant)
        return dossier
    return VehicleDossier(
        variant=variant,
        missing_evidence=[
            "Keine Recherchedaten vorhanden (Mock-Modus ohne Fixture für diese Variante)"
        ],
        search_queries=build_queries(variant),
    )


def research_variant(variant: VehicleVariant) -> VehicleDossier:
    if is_mock():
        return _mock_dossier(variant)

    queries = build_queries(variant)
    client = get_client()
    response = client.responses.parse(
        model=settings.openai_model,
        input=RESEARCH_PROMPT.format(
            variant=variant.display_name, queries="\n".join(f"- {q}" for q in queries)
        ),
        tools=[{"type": "web_search"}],
        text_format=DossierExtraction,
    )
    extraction = response.output_parsed
    return VehicleDossier(
        variant=variant,
        search_queries=queries,
        **extraction.model_dump(),
    )
