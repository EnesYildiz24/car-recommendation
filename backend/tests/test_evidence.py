"""Evidence Score: Statusgrenzen, fehlende Evidence, Top-Empfehlungs-Sperre."""

from app.scoring.evidence import compute_evidence, status_for
from app.scoring.engine import rank_candidates, score_candidate
from app.schemas.evidence import SourceTier
from tests.conftest import REF_DATE
from tests.helpers import make_candidate, make_claim, make_dossier, make_variant


def test_empty_dossier_is_insufficient(policy):
    dossier = make_dossier(safety_evidence=[])
    breakdown = compute_evidence(dossier, policy, REF_DATE)
    assert breakdown.total == 0
    assert breakdown.status == "unzureichend"


def test_status_thresholds(policy):
    assert status_for(75, policy) == "evidenzgestuetzt"
    assert status_for(74.9, policy) == "vorlaeufig"
    assert status_for(50, policy) == "vorlaeufig"
    assert status_for(49.9, policy) == "unzureichend"


def test_forum_only_evidence_scores_low(policy):
    claims = [
        make_claim(
            source_type=SourceTier.D,
            source_url="https://www.motor-talk.de/forum/a",
            exact_variant_match=50,
            publication_date="2020-01-01",
        )
    ]
    dossier = make_dossier(known_issues=claims, safety_evidence=[])
    breakdown = compute_evidence(dossier, policy, REF_DATE)
    assert breakdown.status == "unzureichend"


def test_weak_evidence_never_top_recommendation(requirements, policy):
    """Kandidat mit Evidence Score < 50 darf keine Top-Empfehlung sein,
    auch wenn sein Fahrzeugscore hoch wäre."""
    weak_variant = make_variant(model="Duenn", generation="II")
    weak_dossier = make_dossier(
        variant=weak_variant,
        safety_evidence=[],
        known_issues=[
            make_claim(
                source_type=SourceTier.D,
                source_url="https://www.motor-talk.de/forum/b",
                exact_variant_match=40,
                publication_date="2019-06-01",
                severity=1,
            )
        ],
    )
    # Safety-Gate für diesen Test deaktivieren, damit wirklich die
    # Evidence-Regel greift und nicht der Hard Gate.
    policy_no_gate = policy.model_copy(deep=True)
    policy_no_gate.hard_gates.require_safety_evidence = False

    strong_dossier = make_dossier(
        strengths=[make_claim(claim="Sehr zuverlässig", severity=1)],
        cost_evidence=[make_claim(category="kosten", severity=1)],
        known_issues=[make_claim(severity=2)],
    )

    scored = [
        score_candidate(requirements, make_candidate(v.variant), v, policy_no_gate, REF_DATE)
        for v in (weak_dossier, strong_dossier)
    ]
    result = rank_candidates(scored, policy_no_gate, [])

    recommended_keys = {s.variant.variant_key for s in result.recommendations}
    assert weak_variant.variant_key not in recommended_keys
    rejected = next(
        s for s in result.rejected if s.variant.variant_key == weak_variant.variant_key
    )
    assert any("Unzureichende Beweislage" in r for r in rejected.exclusion_reasons)


def test_missing_evidence_is_visible(requirements, policy):
    dossier = make_dossier(missing_evidence=["Keine TÜV-Daten gefunden"])
    scored = score_candidate(
        requirements, make_candidate(dossier.variant), dossier, policy, REF_DATE
    )
    assert "Keine TÜV-Daten gefunden" in scored.missing_evidence


def test_recency_lowers_evidence(policy):
    fresh = make_dossier(known_issues=[make_claim(publication_date="2026-01-01")])
    stale = make_dossier(known_issues=[make_claim(publication_date="2018-01-01")])
    fresh_score = compute_evidence(fresh, policy, REF_DATE)
    stale_score = compute_evidence(stale, policy, REF_DATE)
    assert fresh_score.aktualitaet > stale_score.aktualitaet
    assert fresh_score.total > stale_score.total
