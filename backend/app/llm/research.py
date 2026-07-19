"""Research-Pipeline: erstellt pro Fahrzeugvariante ein Evidence-Dossier.

Verarbeitungsregeln (siehe Scope-Dokument):
- Jede Aussage braucht eine Quelle mit URL; die KI vergibt keine Endscores.
- Unbekannte Häufigkeit bleibt "unknown", es wird nichts geschätzt.
- Widersprüche werden sichtbar gespeichert, fehlende Evidence benannt.

Anthropic-Provider arbeitet zweistufig: (1) Websuche sammelt Belege als Text
mit Quellen-URLs, (2) ein Parse-Schritt extrahiert strukturierte Claims.
"""

import json
import logging
import time
from typing import Literal

from pydantic import BaseModel

from app.config import settings
from app.llm.client import (
    FIXTURE_DIR,
    anthropic_structured,
    get_anthropic_client,
    get_client,
    resolve_provider,
)
from app.schemas.evidence import EvidenceClaim
from app.schemas.vehicle import VehicleDossier, VehicleVariant

logger = logging.getLogger(__name__)


class DossierExtraction(BaseModel):
    strengths: list[EvidenceClaim] = []
    known_issues: list[EvidenceClaim] = []
    recalls: list[EvidenceClaim] = []
    safety_evidence: list[EvidenceClaim] = []
    cost_evidence: list[EvidenceClaim] = []
    missing_evidence: list[str] = []
    contradictions: list[str] = []


class FlatClaim(EvidenceClaim):
    section: Literal["strength", "known_issue", "recall", "safety", "cost"]


class FlatExtraction(BaseModel):
    """Abgeflachtes Extraktionsschema für Anthropic Structured Outputs —
    fünf parallele EvidenceClaim-Listen überschreiten dort das
    Schema-Komplexitätslimit ("Schema is too complex")."""

    claims: list[FlatClaim] = []
    missing_evidence: list[str] = []
    contradictions: list[str] = []

    def to_extraction(self) -> DossierExtraction:
        buckets: dict[str, list[EvidenceClaim]] = {
            "strength": [],
            "known_issue": [],
            "recall": [],
            "safety": [],
            "cost": [],
        }
        for flat in self.claims:
            buckets[flat.section].append(
                EvidenceClaim.model_validate(flat.model_dump(exclude={"section"}))
            )
        return DossierExtraction(
            strengths=buckets["strength"],
            known_issues=buckets["known_issue"],
            recalls=buckets["recall"],
            safety_evidence=buckets["safety"],
            cost_evidence=buckets["cost"],
            missing_evidence=self.missing_evidence,
            contradictions=self.contradictions,
        )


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
        # Explizit nach Jahrgangs-/Motorwechseln innerhalb der Generation
        # suchen (z. B. "nach Facelift X anderer, unzuverlässigerer Motor")
        # — das ist der häufigste Fall, in dem ein pauschales Modellurteil
        # in die Irre führt.
        f"{name} welche Baujahre meiden Motor Getriebe Problem",
        f"{name} Facelift Änderungen Zuverlässigkeit Unterschiede",
    ]


EXTRACTION_RULES = """Regeln für Evidence-Claims:
- section: strength (Stärke) | known_issue (bekanntes Problem) |
  recall (Rückruf) | safety (Sicherheitsbewertung) | cost (Verbrauch/Kosten).
- Jeder Claim braucht source_url, source_name und die Quellenstufe source_type:
  A = KBA, Hersteller, Euro NCAP; B = ADAC, TÜV, lizenzierte Fahrzeugdaten;
  C = etablierte Fachmedien und Langzeittests; D = Foren und Nutzerberichte.
- exact_variant_match (0–100): Wie genau passt die Quelle zu Motor, Getriebe
  und Bauzeitraum dieser Variante (nicht nur zum Modell allgemein)?
- production_period: Betrifft ein Problem nur einen TEIL des Bauzeitraums
  dieser Variante (z. B. nur frühe Baujahre vor einem Facelift, nur bis zu
  einem Motor-/Getriebewechsel), trage GENAU diesen Teilzeitraum ein
  (z. B. "2013–2015"), nicht den vollen Zeitraum der Variante. Nur wenn ein
  Problem den gesamten Bauzeitraum betrifft, production_period leer lassen.
  Das ist der wichtigste Unterschied zwischen "dieses Modell hat Problem X"
  und "nur die Baujahre 2013–2015 dieses Modells haben Problem X" — Nutzer
  verlassen sich darauf, um gezielt bestimmte Baujahre zu meiden.
- Ist die Häufigkeit eines Problems unbekannt, setze frequency="unknown".
  Schätze niemals Häufigkeiten oder Reparaturkosten.
- Vergib keine Gesamtbewertungen oder Scores.
- Trage widersprüchliche Aussagen in contradictions ein.
- Trage fehlende wichtige Informationen in missing_evidence ein.
- Für Euro-NCAP-Ergebnisse: metric_name="euro_ncap_sterne", metric_value=Sterne.
- Für Verbrauchswerte: metric_name="verbrauch_l_100km", metric_value=Liter."""

RESEARCH_PROMPT = """Recherchiere die folgende Fahrzeugvariante für den deutschen
Gebrauchtwagenmarkt. Nutze die Websuche gründlich (mehrere Suchanfragen) und
sammle Belege zu: bekannte Probleme, Rückrufe, ADAC-Pannenstatistik, TÜV-Report,
Euro NCAP, Verbrauch und Reparaturkosten.

Variante: {variant}

Beispiele für Suchanfragen:
{queries}

PFLICHTAUFGABE, nicht optional: Prüfe gezielt, ob es INNERHALB des angegebenen
Bauzeitraums Änderungen gab, die bestimmte Baujahre riskanter oder gerade
empfehlenswerter machen als andere — z. B. ein Motor- oder Getriebewechsel,
ein Facelift mit anderer/besserer Technik, ein bekannter "Montagsmotor"-
Jahrgang, oder eine Serie, die nach einem bestimmten Baujahr durch
Nachbesserungen deutlich zuverlässiger wurde. Wenn du so etwas findest, nenne
explizit ab/bis welchem Baujahr es gilt. Wenn du gezielt danach gesucht und
nichts gefunden hast, sag das (kein Rätselraten, keine Erfindung).

Fasse am Ende alle Befunde als Liste zusammen. Nenne für JEDEN Befund die
konkrete Quelle mit vollständiger URL, den Namen der Quelle und — falls
erkennbar — das Veröffentlichungsdatum. Kennzeichne, wie genau jede Quelle zur
konkreten Variante (Motor, Getriebe, Bauzeitraum) passt. Erfinde nichts:
Was du nicht findest, benenne explizit als fehlend."""

PARSE_PROMPT = """Extrahiere aus dem folgenden Rechercheergebnis strukturierte
Evidence-Claims für die Fahrzeugvariante "{variant}".

{rules}

Rechercheergebnis:
{research}"""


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


def _anthropic_research(variant: VehicleVariant, queries: list[str]) -> VehicleDossier:
    client = get_anthropic_client()

    # Phase 1: Websuche. pause_turn heißt: serverseitige Tool-Schleife ist
    # noch nicht fertig — Antwort anhängen und weiterlaufen lassen.
    messages = [
        {
            "role": "user",
            "content": RESEARCH_PROMPT.format(
                variant=variant.display_name,
                queries="\n".join(f"- {q}" for q in queries),
            ),
        }
    ]
    response = None
    started = time.monotonic()
    for round_num in range(6):
        try:
            response = client.with_options(timeout=120.0).messages.create(
                model=settings.anthropic_model,
                # Zusammenfassung mehrerer Quellen als Fließtext — braucht mehr
                # Raum als Intake/Kandidaten, aber 16000 war unnötig und hat
                # messbar Latenz gekostet (siehe intake.py).
                max_tokens=8192,
                tools=[
                    {
                        # _20260209 (dynamische Filterung) verlangt laut Anthropic
                        # mindestens Opus 4.6/Sonnet 4.6 — auf Haiku 4.5 (unser
                        # Standardmodell) schlägt er mit 400 "does not support
                        # programmatic tool calling" fehl. Basis-Variante läuft
                        # auf allen Modellstufen.
                        "type": "web_search_20250305",
                        "name": "web_search",
                        "max_uses": settings.research_max_searches,
                    }
                ],
                messages=messages,
            )
        except Exception:
            logger.exception(
                "Websuche für %s fehlgeschlagen nach %.1fs (Runde %d)",
                variant.display_name,
                time.monotonic() - started,
                round_num + 1,
            )
            raise
        logger.info(
            "Websuche %s, Runde %d: stop_reason=%s | tokens in=%d out=%d",
            variant.variant_key,
            round_num + 1,
            response.stop_reason,
            response.usage.input_tokens,
            response.usage.output_tokens,
        )
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})
    logger.info(
        "Websuche %s abgeschlossen nach %.1fs", variant.variant_key, time.monotonic() - started
    )

    if response is None or response.stop_reason == "refusal":
        return VehicleDossier(
            variant=variant,
            missing_evidence=["Recherche wurde vom Modell abgelehnt"],
            search_queries=queries,
        )

    research_text = "\n".join(
        block.text for block in response.content if block.type == "text"
    )
    if not research_text.strip():
        return VehicleDossier(
            variant=variant,
            missing_evidence=["Websuche lieferte kein verwertbares Ergebnis"],
            search_queries=queries,
        )

    # Phase 2: strukturierte Extraktion (getrennter Call, ohne Websuche-Tool —
    # Tool-Use-basierte Struktur-Ausgabe statt output_config.format, siehe
    # anthropic_structured()).
    flat = anthropic_structured(
        client,
        model=settings.anthropic_model,
        max_tokens=8192,  # potenziell viele Claims — mehr Puffer als Intake/Kandidaten
        schema_model=FlatExtraction,
        messages=[
            {
                "role": "user",
                "content": PARSE_PROMPT.format(
                    variant=variant.display_name,
                    rules=EXTRACTION_RULES,
                    research=research_text,
                ),
            }
        ],
        tool_name="dossier_extraction",
    )
    if flat is None:
        return VehicleDossier(
            variant=variant,
            missing_evidence=["Extraktion der Rechercheergebnisse fehlgeschlagen"],
            contradictions=[],
            search_queries=queries,
        )
    return VehicleDossier(
        variant=variant,
        search_queries=queries,
        **flat.to_extraction().model_dump(),
    )


def _openai_research(variant: VehicleVariant, queries: list[str]) -> VehicleDossier:
    client = get_client()
    prompt = (
        RESEARCH_PROMPT.format(
            variant=variant.display_name,
            queries="\n".join(f"- {q}" for q in queries),
        )
        + "\n\n"
        + EXTRACTION_RULES
    )
    response = client.responses.parse(
        model=settings.openai_model,
        input=prompt,
        tools=[{"type": "web_search"}],
        text_format=DossierExtraction,
    )
    extraction = response.output_parsed
    return VehicleDossier(
        variant=variant,
        search_queries=queries,
        **extraction.model_dump(),
    )


def research_variant(variant: VehicleVariant) -> VehicleDossier:
    provider = resolve_provider()
    if provider == "mock":
        return _mock_dossier(variant)

    queries = build_queries(variant)
    logger.info("Recherchiere (%s): %s", provider, variant.display_name)
    if provider == "anthropic":
        return _anthropic_research(variant, queries)
    return _openai_research(variant, queries)
