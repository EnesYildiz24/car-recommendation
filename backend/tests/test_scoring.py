"""Abnahmekriterien: Determinismus, Hard Gates, Forenregel."""

from app.schemas.evidence import SourceTier
from app.scoring.engine import apply_hard_gates, score_candidate
from tests.conftest import REF_DATE
from tests.helpers import make_candidate, make_claim, make_dossier, make_variant


def test_same_input_same_score(requirements, policy):
    dossier = make_dossier(
        known_issues=[make_claim(severity=3, frequency="gelegentlich")],
        strengths=[make_claim(claim="Zuverlässig laut TÜV", severity=1)],
    )
    cand = make_candidate(variant=dossier.variant)
    first = score_candidate(requirements, cand, dossier, policy, REF_DATE)
    second = score_candidate(requirements, cand, dossier, policy, REF_DATE)
    assert first == second
    assert first.total_score == second.total_score


def test_critical_issue_with_exact_match_excludes(requirements, policy):
    dossier = make_dossier(
        known_issues=[
            make_claim(
                claim="Getriebeschaden in Serie",
                severity=5,
                frequency="haeufig",
                exact_variant_match=90,
                source_type=SourceTier.B,
            )
        ]
    )
    reasons = apply_hard_gates(requirements, make_candidate(dossier.variant), dossier, policy)
    assert any("Kritisches bekanntes Problem" in r for r in reasons)


def test_forum_report_alone_never_excludes(requirements, policy):
    """Ein Forenbeitrag (Stufe D) allein darf kein Fahrzeug ausschließen."""
    dossier = make_dossier(
        known_issues=[
            make_claim(
                claim="Angeblicher Serienschaden laut Forum",
                severity=5,
                frequency="haeufig",
                exact_variant_match=95,
                source_type=SourceTier.D,
                source_url="https://www.motor-talk.de/forum/x",
                source_name="Motor-Talk Forum",
            )
        ]
    )
    reasons = apply_hard_gates(requirements, make_candidate(dossier.variant), dossier, policy)
    assert not any("Kritisches bekanntes Problem" in r for r in reasons)
    # ...aber als Risiko sichtbar bleiben muss er trotzdem
    scored = score_candidate(
        requirements, make_candidate(dossier.variant), dossier, policy, REF_DATE
    )
    assert any("Forum" in r or "Serienschaden" in r for r in scored.risks)


def test_gearbox_hard_constraint(requirements, policy):
    variant = make_variant(gearbox="schaltung")
    dossier = make_dossier(variant=variant)
    reasons = apply_hard_gates(requirements, make_candidate(variant), dossier, policy)
    assert any("Getriebe" in r for r in reasons)


def test_passengers_max_hard_constraint(requirements, policy):
    requirements.passengers_min = 1
    requirements.passengers_max = 5
    dossier = make_dossier()
    reasons = apply_hard_gates(requirements, make_candidate(dossier.variant, seats=7), dossier, policy)
    assert any("Mehr Sitzplätze als gewünscht" in r for r in reasons)


def test_passengers_max_none_allows_more_seats(requirements, policy):
    assert requirements.passengers_max is None
    dossier = make_dossier()
    reasons = apply_hard_gates(requirements, make_candidate(dossier.variant, seats=7), dossier, policy)
    assert not any("Mehr Sitzplätze" in r for r in reasons)


def test_low_identification_confidence_excludes(requirements, policy):
    variant = make_variant(identification_confidence=40)
    dossier = make_dossier(variant=variant)
    reasons = apply_hard_gates(requirements, make_candidate(variant), dossier, policy)
    assert any("nicht ausreichend sicher identifiziert" in r for r in reasons)


def test_missing_safety_evidence_excludes(requirements, policy):
    dossier = make_dossier(safety_evidence=[])
    reasons = apply_hard_gates(requirements, make_candidate(dossier.variant), dossier, policy)
    assert any("Sicherheitsinformationen fehlen" in r for r in reasons)


def test_budget_gate(requirements, policy):
    cand = make_candidate(typical_price_min=25000, typical_price_max=30000)
    dossier = make_dossier(variant=cand.variant)
    reasons = apply_hard_gates(requirements, cand, dossier, policy)
    assert any("außerhalb des Budgets" in r for r in reasons)


def test_score_within_bounds_and_penalty_applied(requirements, policy):
    dossier = make_dossier(
        known_issues=[
            make_claim(severity=4, frequency="haeufig", exact_variant_match=85)
        ]
    )
    scored = score_candidate(
        requirements, make_candidate(dossier.variant), dossier, policy, REF_DATE
    )
    assert 0 <= scored.total_score <= 100
    assert scored.risk_penalty > 0
    assert scored.total_score == max(0, min(100, round(scored.base_score - scored.risk_penalty, 1)))
