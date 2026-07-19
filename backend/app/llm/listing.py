"""Identifiziert die Fahrzeugvariante aus einem frei eingefügten
Gebrauchtwagen-Inserat. Preis/Laufleistung/Erstzulassung/Verkäufertyp
kommen NICHT von hier — die extrahiert app/scoring/listing_extraction.py
per Regex, deterministisch und ohne Halluzinationsrisiko. Die KI wird nur
noch für das gebraucht, was echtes Weltwissen erfordert: Marke/Modell/
Generation/Motor aus einer meist unvollständigen Beschreibung ableiten."""

import logging
import time

from app.config import settings
from app.llm.client import anthropic_structured, get_anthropic_client, get_client, resolve_provider
from app.schemas.listing import VariantIdentification
from app.schemas.vehicle import VehicleVariant

logger = logging.getLogger(__name__)


PROMPT = """Du bist ein Experte für den deutschen Gebrauchtwagenmarkt.
Identifiziere aus dem folgenden Gebrauchtwagen-Inserat die Fahrzeugvariante
so genau wie möglich. Ignoriere Preis, Kilometerstand, Erstzulassungsdatum
und Verkäufertyp — die werden hier nicht gebraucht.

Regeln:
- variant: identifiziere Marke, Modell, Generation, Motorname (falls
  erkennbar Motorcode), Leistung, Kraftstoffart, Getriebeart und den
  Bauzeitraum der GENERATION (nicht nur des konkreten Fahrzeugjahrs).
  fuel_type: benzin | diesel | hybrid | autogas | erdgas; gearbox: automatik | schaltung;
  body_type: kleinwagen | kompakt | kombi | limousine | suv | van |
  cabrio | coupe | sportwagen | pickup.
- identification_confidence (0-100): wie sicher du Marke/Modell/Motor/
  Getriebe aus dem Text bestimmen konntest. Bei Unklarheit niedrig
  ansetzen, nicht raten und trotzdem hoch angeben.
- extraction_notes: Unklarheiten bei der Identifikation vermerken (z. B.
  "Motorcode nicht angegeben"). Niemals Werte erfinden.
- WICHTIG: Du hast keinen Zugriff auf Links — eine URL im Text ist nur
  eine Zeichenkette, kein abrufbarer Inhalt. Enthält der Text nur eine
  URL ohne Fließtext, darfst du das Fahrzeug höchstens aus den Wörtern
  in der URL selbst identifizieren (z. B. Modellname im Pfad) und musst
  identification_confidence entsprechend niedrig ansetzen.

Inserat:
{listing_text}"""


def _mock_variant(listing_text: str) -> VariantIdentification:
    if "golf" in listing_text.lower():
        return VariantIdentification(
            variant=VehicleVariant(
                make="VW",
                model="Golf",
                generation="VII",
                body_type="kompakt",
                engine_name="1.4 TSI",
                engine_code="CZCA",
                power_kw=92,
                fuel_type="benzin",
                gearbox="automatik",
                production_start=2014,
                production_end=2017,
                identification_confidence=85,
            ),
        )
    return VariantIdentification(
        variant=VehicleVariant(
            make="Unbekannt",
            model="Unbekannt",
            generation="?",
            body_type="kompakt",
            engine_name="unbekannt",
            fuel_type="benzin",
            gearbox="automatik",
            production_start=2000,
            identification_confidence=0,
        ),
        extraction_notes=["Mock-Modus: Fahrzeug im Testtext nicht erkannt"],
    )


def identify_variant(listing_text: str) -> VariantIdentification:
    provider = resolve_provider()
    if provider == "mock":
        return _mock_variant(listing_text)

    prompt = PROMPT.format(listing_text=listing_text)

    if provider == "anthropic":
        client = get_anthropic_client()
        result = anthropic_structured(
            client,
            model=settings.anthropic_model,
            max_tokens=1024,
            schema_model=VariantIdentification,
            messages=[{"role": "user", "content": prompt}],
            tool_name="variant_identification",
        )
        if result is None:
            raise RuntimeError("Fahrzeug-Identifikation lieferte kein gültiges Ergebnis")
        return result

    client = get_client()
    started = time.monotonic()
    response = client.responses.parse(
        model=settings.openai_model,
        input=prompt,
        text_format=VariantIdentification,
    )
    logger.info(
        "OpenAI 'variant_identification': %.1fs | model=%s | tokens in=%d out=%d",
        time.monotonic() - started,
        settings.openai_model,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return response.output_parsed
