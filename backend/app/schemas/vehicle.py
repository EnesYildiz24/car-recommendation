import re
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.schemas.evidence import EvidenceClaim


class VehicleVariant(BaseModel):
    """Eindeutige Fahrzeugvariante — bewertet wird nie nur "VW Golf",
    sondern z. B. "VW Golf VII 1.4 TSI 92 kW DSG DQ200, 2014–2017"."""

    make: str
    model: str
    generation: str
    body_type: str
    engine_name: str
    engine_code: str | None = None
    power_kw: int | None = None
    fuel_type: str  # benzin | diesel | hybrid
    gearbox: str  # automatik | schaltung
    production_start: int
    production_end: int | None = None
    identification_confidence: int = Field(ge=0, le=100)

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
        return "Automatik" if self.gearbox == "automatik" else "Schaltung"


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
