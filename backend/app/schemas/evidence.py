from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

Frequency = Literal["haeufig", "gelegentlich", "selten", "unknown"]


class SourceTier(str, Enum):
    """Quellenhierarchie. A = KBA/Hersteller/Euro NCAP, B = ADAC/TÜV,
    C = etablierte Fachmedien, D = Foren und Nutzerberichte."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"


class EvidenceClaim(BaseModel):
    claim: str
    # z. B. "zuverlaessigkeit", "sicherheit", "kosten", "alltag", "rueckruf"
    category: str
    affected_variants: list[str] = []
    production_period: str | None = None
    # 0 = nicht anwendbar (z. B. bei section=strength, wo es keine
    # Problemschwere gibt); 1-5 = Schwere bei known_issue/recall/safety.
    severity: int = Field(ge=0, le=5)
    frequency: Frequency = "unknown"
    repair_cost_min: int | None = None
    repair_cost_max: int | None = None
    source_url: str
    source_name: str
    source_type: SourceTier
    publication_date: str | None = None  # ISO-Datum, None wenn unbekannt
    # 0–100: Wie exakt passt die Quelle zur konkreten Variante (Motor,
    # Getriebe, Bauzeitraum) statt nur zum Modell allgemein?
    exact_variant_match: int = Field(ge=0, le=100)
    confidence: int = Field(ge=0, le=100)
    # Optionale strukturierte Messwerte, z. B. metric_name="euro_ncap_sterne"
    # mit metric_value=5 oder "verbrauch_l_100km" mit 4.5.
    metric_name: str | None = None
    metric_value: float | None = None
