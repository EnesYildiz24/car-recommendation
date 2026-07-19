"""Schritt 2 der Roadmap: Inseratprüfer. Prüft ein konkretes Inserat gegen
das recherchierte Dossier der erkannten Fahrzeugvariante — nutzt denselben
Dossier-Cache wie der Modellberater, kostet also keine erneute Websuche,
wenn das Modell schon einmal recherchiert wurde."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.results import EvidenceBreakdown, SourceRef
from app.schemas.vehicle import VehicleVariant

SellerType = Literal["privat", "haendler", "unbekannt"]


class VariantIdentification(BaseModel):
    """Was die KI aus dem Inserat beiträgt — nur die Fahrzeug-Identifikation,
    die echtes Weltwissen braucht (Generation/Motor/Bauzeitraum). Preis,
    Laufleistung, Erstzulassung und Verkäufertyp kommen per Regex aus dem
    Text (app/scoring/listing_extraction.py) — dafür braucht es keine KI,
    und Regex kann diese Werte prinzipbedingt nicht erfinden."""

    variant: VehicleVariant
    extraction_notes: list[str] = []


class ListingFacts(BaseModel):
    variant: VehicleVariant
    price: int | None = None
    mileage_km: int | None = None
    first_registration_year: int | None = None
    seller_type: SellerType = "unbekannt"
    # z. B. "Preis nicht im Text gefunden" — nichts wird geschätzt.
    extraction_notes: list[str] = []


class ListingCheckResult(BaseModel):
    listing_facts: ListingFacts
    mileage_assessment: str
    evidence: EvidenceBreakdown
    strengths: list[str] = []
    relevant_known_issues: list[str] = []
    relevant_recalls: list[str] = []
    avoid: list[str] = []
    check_points: list[str] = []
    seller_questions: list[str] = []
    missing_evidence: list[str] = []
    contradictions: list[str] = []
    sources: list[SourceRef] = []
    warnings: list[str] = []
