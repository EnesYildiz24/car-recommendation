"""Extrahiert Fahrzeug-Identifikation und Eckdaten (Preis, Laufleistung,
Erstzulassung) aus einem frei eingefügten Gebrauchtwagen-Inserat."""

import logging
import time

from app.config import settings
from app.llm.client import anthropic_structured, get_anthropic_client, get_client, resolve_provider
from app.schemas.listing import ListingFacts
from app.schemas.vehicle import VehicleVariant

logger = logging.getLogger(__name__)


PROMPT = """Du bist ein Experte für den deutschen Gebrauchtwagenmarkt.
Analysiere das folgende Gebrauchtwagen-Inserat und identifiziere Fahrzeug
und Eckdaten so genau wie möglich.

Regeln:
- variant: identifiziere Marke, Modell, Generation, Motorname (falls
  erkennbar Motorcode), Leistung, Kraftstoffart, Getriebeart und den
  Bauzeitraum der GENERATION (nicht nur des konkreten Fahrzeugjahrs).
  fuel_type: benzin | diesel | hybrid; gearbox: automatik | schaltung;
  body_type: kleinwagen | kompakt | kombi | limousine | suv | van |
  cabrio | coupe | sportwagen | pickup.
- identification_confidence (0-100): wie sicher du Marke/Modell/Motor/
  Getriebe aus dem Text bestimmen konntest. Bei Unklarheit niedrig
  ansetzen, nicht raten und trotzdem hoch angeben.
- price: Angebotspreis in Euro (nur Zahl, ohne Zusatzkosten/Überführung).
- mileage_km: Kilometerstand.
- first_registration_year: Jahr der Erstzulassung (4-stellig).
- seller_type: privat | haendler | unbekannt.
- Steht ein Wert nicht im Text: null eintragen und in extraction_notes
  vermerken. Niemals schätzen oder erfinden.
- WICHTIG: Du hast keinen Zugriff auf Links — eine URL im Text ist nur
  eine Zeichenkette, kein abrufbarer Inhalt. Enthält der Text kaum mehr
  als einen Link (z. B. nur ein Modellname in der URL, aber keine
  echten Angaben zu Preis/Kilometerstand/Erstzulassung im Fließtext),
  dann price/mileage_km/first_registration_year = null setzen und in
  extraction_notes vermerken, dass der Text keine verwertbaren Eckdaten
  enthielt. NIEMALS Preis, Kilometerstand oder Baujahr aus der URL-
  Struktur, dem Modellnamen oder allgemeinem Wissen über das Modell
  ableiten oder schätzen.

Inserat:
{listing_text}"""


def _mock_listing_facts(listing_text: str) -> ListingFacts:
    if "golf" in listing_text.lower():
        return ListingFacts(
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
            price=12500,
            mileage_km=68000,
            first_registration_year=2015,
            seller_type="haendler",
        )
    return ListingFacts(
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


def extract_listing_facts(listing_text: str) -> ListingFacts:
    provider = resolve_provider()
    if provider == "mock":
        return _mock_listing_facts(listing_text)

    prompt = PROMPT.format(listing_text=listing_text)

    if provider == "anthropic":
        client = get_anthropic_client()
        facts = anthropic_structured(
            client,
            model=settings.anthropic_model,
            max_tokens=2048,
            schema_model=ListingFacts,
            messages=[{"role": "user", "content": prompt}],
            tool_name="listing_facts",
        )
        if facts is None:
            raise RuntimeError("Inserat-Extraktion lieferte kein gültiges Ergebnis")
        return facts

    client = get_client()
    started = time.monotonic()
    response = client.responses.parse(
        model=settings.openai_model,
        input=prompt,
        text_format=ListingFacts,
    )
    logger.info(
        "OpenAI 'listing_facts': %.1fs | model=%s | tokens in=%d out=%d",
        time.monotonic() - started,
        settings.openai_model,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return response.output_parsed
