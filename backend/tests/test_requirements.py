import pytest

from app.schemas.requirements import UserRequirements


def test_passengers_max_below_min_rejected(requirements):
    data = requirements.model_dump()
    data["passengers_min"] = 5
    data["passengers_max"] = 4
    with pytest.raises(ValueError, match="passengers_max"):
        UserRequirements(**data)


def test_passengers_max_equal_or_above_min_accepted(requirements):
    data = requirements.model_dump()
    data["passengers_min"] = 4
    data["passengers_max"] = 5
    assert UserRequirements(**data).passengers_max == 5
