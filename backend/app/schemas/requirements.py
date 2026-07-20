from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.vehicle import BodyType, FuelType, Gearbox

RiskTolerance = Literal["niedrig", "mittel", "hoch"]


class UserRequirements(BaseModel):
    """Strukturiertes Anforderungsprofil aus der Bedarfsermittlung.

    Harte Bedingungen (führen zum Ausschluss): budget_max, passengers_min/-max,
    gearbox_preferences (falls gesetzt), minimum_year, excluded_features.
    Alles andere ist weich und fließt in die Nutzerpassung ein.
    """

    budget_max: int = Field(gt=0)
    annual_km: int = Field(ge=0)
    usage_city_percent: int = Field(ge=0, le=100)
    usage_highway_percent: int = Field(ge=0, le=100)
    passengers_min: int = Field(ge=1, le=9)
    # Optional — z. B. "4 bis 5 Personen": mehr Sitzplätze als nötig sind
    # meist unnötig groß/teuer, deshalb ein eigenes Ausschlusskriterium statt
    # nur einer weichen Präferenz.
    passengers_max: int | None = Field(default=None, ge=1, le=9)
    body_types: list[BodyType] = []
    preferred_brands: list[str] = []
    fuel_preferences: list[FuelType] = []
    gearbox_preferences: list[Gearbox] = []
    minimum_year: int | None = None
    maximum_mileage: int | None = None
    must_have_features: list[str] = []
    excluded_features: list[str] = []
    hard_constraints: list[str] = []
    # Prioritäten: 1 = wichtigste. Schlüssel entsprechen Score-Dimensionen,
    # z. B. "zuverlaessigkeit", "sicherheit", "laufende_kosten".
    priorities: dict[str, int] = {}
    risk_tolerance: RiskTolerance = "mittel"
    planned_holding_years: int = Field(default=5, ge=1, le=30)

    @model_validator(mode="after")
    def _check_passengers_range(self) -> "UserRequirements":
        if self.passengers_max is not None and self.passengers_max < self.passengers_min:
            raise ValueError("passengers_max darf nicht kleiner als passengers_min sein")
        return self
