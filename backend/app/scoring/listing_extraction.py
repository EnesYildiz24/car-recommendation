"""Deterministische Extraktion von Preis/Laufleistung/Erstzulassung/
Verkäufertyp aus Inseratstext per Regex — statt die KI danach zu fragen.

Grund: diese Werte folgen in deutschen Inseraten festen Textmustern
(Zahl + "€"/"km", "EZ"/"Erstzulassung" + Jahr, "privat"/"Händler") und
Regex kann sie im Gegensatz zum LLM prinzipbedingt nicht erfinden — bei
Mehrdeutigkeit oder fehlendem Treffer gibt es konsequent None zurück,
nie eine Schätzung. Live reproduzierter Anlass: ein bloßer mobile.de-
Link führte dazu, dass die KI einen plausibel klingenden Preis erfand.
Die KI wird dadurch nur noch für die Fahrzeug-Identifikation gebraucht,
die echtes Weltwissen erfordert.
"""

import re
from dataclasses import dataclass, field

_PRICE_LABELED_RE = re.compile(
    r"(?:kaufpreis|angebotspreis|preis)\s*:?\s*€?\s*(\d{1,3}(?:[.\s]\d{3})+|\d{3,6})(?:,-)?\s*€?",
    re.IGNORECASE,
)
_PRICE_BARE_RE = re.compile(
    r"€\s*(\d{1,3}(?:[.\s]\d{3})+|\d{3,6})|(\d{1,3}(?:[.\s]\d{3})+|\d{3,6})\s*(?:€|eur\b)",
    re.IGNORECASE,
)
_MILEAGE_RE = re.compile(
    r"(\d{1,3}(?:[.\s]\d{3})+|\d{4,6})\s*(?:km|kilometer)\b",
    re.IGNORECASE,
)
_REG_YEAR_RE = re.compile(r"(?:erstzulassung|EZ)[^\d]{0,10}?(?:\d{1,2}[./])?\s*(\d{4})\b", re.IGNORECASE)
_BAUJAHR_RE = re.compile(r"baujahr[^\d]{0,10}?(?:\d{1,2}[./])?\s*(\d{4})\b", re.IGNORECASE)
# Deutsche Komposita ("Händlerfahrzeug", "Privatverkauf") haben keinen
# Wortzwischenraum — daher keine Wortgrenze nach dem Suchbegriff verlangen,
# nur davor (gegen Treffer mitten in einem anderen Wort).
_PRIVAT_RE = re.compile(r"\bprivat", re.IGNORECASE)
_HAENDLER_RE = re.compile(r"\bh[aä]ndler|\bgewerblich|\bautohaus|\bvertragsh[aä]ndler", re.IGNORECASE)

_CURRENT_YEAR = 2026  # grobe Plausibilitätsgrenze, kein Live-Datum nötig


@dataclass
class ExtractedListingNumbers:
    price: int | None = None
    mileage_km: int | None = None
    first_registration_year: int | None = None
    seller_type: str = "unbekannt"
    notes: list[str] = field(default_factory=list)


def _to_int(raw: str) -> int:
    return int(re.sub(r"[.\s]", "", raw))


def _extract_price(text: str) -> tuple[int | None, str | None]:
    labeled = _PRICE_LABELED_RE.findall(text)
    if labeled:
        return _to_int(labeled[0]), None

    matches = {_to_int(a or b) for a, b in _PRICE_BARE_RE.findall(text)}
    plausible = {m for m in matches if 500 <= m <= 500_000}
    if len(plausible) == 1:
        return plausible.pop(), None
    if len(plausible) > 1:
        return None, "Mehrere mögliche Preisangaben im Text gefunden — nicht eindeutig, daher nicht übernommen."
    return None, None


def _extract_mileage(text: str) -> tuple[int | None, str | None]:
    matches = {_to_int(m) for m in _MILEAGE_RE.findall(text)}
    if len(matches) == 1:
        return matches.pop(), None
    if len(matches) > 1:
        return None, "Mehrere unterschiedliche Kilometerstände im Text gefunden — nicht eindeutig."
    return None, None


def _extract_registration_year(text: str) -> tuple[int | None, str | None]:
    for pattern in (_REG_YEAR_RE, _BAUJAHR_RE):
        matches = {int(y) for y in pattern.findall(text)}
        plausible = {y for y in matches if 1980 <= y <= _CURRENT_YEAR}
        if len(plausible) == 1:
            return plausible.pop(), None
        if len(plausible) > 1:
            return None, "Mehrere unterschiedliche Jahresangaben zur Erstzulassung gefunden — nicht eindeutig."
    return None, None


def _extract_seller_type(text: str) -> str:
    is_privat = bool(_PRIVAT_RE.search(text))
    is_haendler = bool(_HAENDLER_RE.search(text))
    if is_privat and not is_haendler:
        return "privat"
    if is_haendler and not is_privat:
        return "haendler"
    return "unbekannt"


def extract_listing_numbers(text: str) -> ExtractedListingNumbers:
    price, price_note = _extract_price(text)
    mileage, mileage_note = _extract_mileage(text)
    year, year_note = _extract_registration_year(text)
    return ExtractedListingNumbers(
        price=price,
        mileage_km=mileage,
        first_registration_year=year,
        seller_type=_extract_seller_type(text),
        notes=[n for n in (price_note, mileage_note, year_note) if n],
    )
