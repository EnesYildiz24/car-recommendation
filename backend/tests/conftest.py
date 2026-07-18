import os
import tempfile
from datetime import date

import pytest

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["MOCK_LLM"] = "true"

from app.llm.intake import MOCK_REQUIREMENTS  # noqa: E402
from app.scoring.policy import load_policy  # noqa: E402

# Festes Referenzdatum: hält Aktualitäts-Scores in Tests deterministisch.
REF_DATE = date(2026, 7, 1)


@pytest.fixture
def policy():
    return load_policy()


@pytest.fixture
def requirements():
    return MOCK_REQUIREMENTS.model_copy(deep=True)
