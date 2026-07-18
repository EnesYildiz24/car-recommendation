import json

from app.llm.client import FIXTURE_DIR
from app.llm.candidates import CandidateList
from app.prefilter import prefilter


def load_fixture_candidates():
    with open(FIXTURE_DIR / "candidates.json", encoding="utf-8") as f:
        return CandidateList.model_validate({"candidates": json.load(f)}).candidates


def test_prefilter_removes_over_budget_and_wrong_gearbox(requirements, policy):
    candidates = load_fixture_candidates()
    kept, log = prefilter(requirements, candidates, policy)

    kept_names = [c.variant.display_name for c in kept]
    assert not any("BMW" in n for n in kept_names), "BMW liegt über dem Budget"
    assert all(c.variant.gearbox == "automatik" for c in kept)
    assert len(kept) == 6
    assert len(log) == 2
    assert any("über Budget" in entry for entry in log)
    assert any("Getriebe" in entry for entry in log)


def test_prefilter_removes_duplicates(requirements, policy):
    candidates = load_fixture_candidates()
    duplicated = candidates + [candidates[0]]
    kept, log = prefilter(requirements, duplicated, policy)
    keys = [c.variant.variant_key for c in kept]
    assert len(keys) == len(set(keys))
    assert any("Doppelte" in entry for entry in log)
