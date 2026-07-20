import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, computed_field

from app.schemas.evidence import EvidenceClaim

# Feste Wertebereiche statt freiem Text — sowohl Kandidatengenerierung als
# auch Bedarfsermittlung sind unabhängige LLM-Aufrufe. Bei freiem list[str]
# schreibt das eine z. B. "Automatik" (Nutzer-Wortlaut übernommen) und das
# andere "automatik", und ein reiner String-Vergleich im Prefilter/Scoring
# lehnt dann jede Variante ab, obwohl sie inhaltlich passt. Literal erzwingt
# über die Structured-Outputs-Grammatik dieselbe Schreibweise auf beiden Seiten.
BodyType = Literal[
    "kleinwagen",
    "kompakt",
    "kombi",
    "limousine",
    "suv",
    "van",
    "cabrio",
    "coupe",
    "sportwagen",
    "pickup",
]
# Wasserstoff (Brennstoffzelle) bewusst nicht dabei — technisch näher an
# E-Autos (Elektromotor, eigene Policy nötig) und am deutschen Gebraucht-
# markt verschwindend selten, gleicher Grund wie der E-Auto-Ausschluss.
FuelType = Literal["benzin", "diesel", "hybrid", "autogas", "erdgas"]
# Halbautomatik: automatisiertes Schaltgetriebe / sequenzielles Getriebe
# (z. B. SMG, Selespeed) — eigene Kategorie auf AutoScout24/mobile.de,
# technisch und im Fahrgefühl klar von Wandlerautomatik/DSG unterschieden.
Gearbox = Literal["automatik", "halbautomatik", "schaltung"]


class VehicleVariant(BaseModel):
    """Eindeutige Fahrzeugvariante — bewertet wird nie nur "VW Golf",
    sondern z. B. "VW Golf VII 1.4 TSI 92 kW DSG DQ200, 2014–2017"."""

    make: str
    model: str
    generation: str
    body_type: BodyType
    engine_name: str
    engine_code: str | None = None
    power_kw: int | None = None
    fuel_type: FuelType
    gearbox: Gearbox
    production_start: int
    production_end: int | None = None
    identification_confidence: int = Field(ge=0, le=100)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def variant_key(self) -> str:
        raw = f"{self.make}-{self.model}-{self.generation}-{self.engine_name}-{self.gearbox}"
        return re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")

    @property
    def display_name(self) -> str:
        end = self.production_end or "heute"
        return (
            f"{self.make} {self.model} {self.generation}, {self.engine_name}, "
            f"{self.gearbox_label}, Baujahre {self.production_start}–{end}"
        )

    @property
    def gearbox_label(self) -> str:
        return {"automatik": "Automatik", "halbautomatik": "Halbautomatik", "schaltung": "Schaltung"}[self.gearbox]


class CandidateVariant(BaseModel):
    """Kandidat aus der Generierungsphase, inklusive grober Marktdaten
    für die Vorfilterung — noch ohne Zuverlässigkeitsbewertung."""

    variant: VehicleVariant
    typical_price_min: int | None = None
    typical_price_max: int | None = None
    seats: int | None = None
    notes: str | None = None


class VehicleDossier(BaseModel):
    variant: VehicleVariant
    # Grobe visuelle Orientierung (Baureihe, nicht exakte Variante) —
    # kein Beleg wie die Evidence-Claims, daher separat vom Scoring.
    image_urls: list[str] = []
    strengths: list[EvidenceClaim] = []
    known_issues: list[EvidenceClaim] = []
    recalls: list[EvidenceClaim] = []
    safety_evidence: list[EvidenceClaim] = []
    cost_evidence: list[EvidenceClaim] = []
    missing_evidence: list[str] = []
    contradictions: list[str] = []
    search_queries: list[str] = []
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def all_claims(self) -> list[EvidenceClaim]:
        return (
            self.strengths
            + self.known_issues
            + self.recalls
            + self.safety_evidence
            + self.cost_evidence
        )
