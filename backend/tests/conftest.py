import os
import tempfile
from datetime import date

import pytest

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["MOCK_LLM"] = "true"

from app.schemas.requirements import UserRequirements  # noqa: E402
from app.scoring.policy import load_policy  # noqa: E402

# Festes Referenzdatum: hält Aktualitäts-Scores in Tests deterministisch.
REF_DATE = date(2026, 7, 1)

# Beispielprofil für Tests — vorher in app/llm/intake.py (dem inzwischen
# entfernten Chat-Intake, den das Formular-Frontend nicht mehr nutzt).
MOCK_REQUIREMENTS = UserRequirements(
    budget_max=18000,
    annual_km=15000,
    usage_city_percent=70,
    usage_highway_percent=30,
    passengers=5,
    body_types=["kompakt", "limousine"],
    fuel_preferences=["benzin", "hybrid"],
    gearbox_preferences=["automatik"],
    minimum_year=2015,
    maximum_mileage=100000,
    must_have_features=["sitzheizung"],
    excluded_features=["cabrio"],
    hard_constraints=["maximal 18.000 €", "mindestens fünf Sitzplätze", "Automatik"],
    priorities={"zuverlaessigkeit": 1, "sicherheit": 2, "laufende_kosten": 3},
    risk_tolerance="niedrig",
    planned_holding_years=6,
)


@pytest.fixture
def policy():
    return load_policy()


@pytest.fixture
def requirements():
    return MOCK_REQUIREMENTS.model_copy(deep=True)
