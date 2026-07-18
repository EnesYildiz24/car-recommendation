from app.schemas.evidence import EvidenceClaim, SourceTier
from app.schemas.vehicle import CandidateVariant, VehicleDossier, VehicleVariant


def make_variant(**overrides) -> VehicleVariant:
    data = dict(
        make="Testmarke",
        model="Testmodell",
        generation="I",
        body_type="kompakt",
        engine_name="1.5 Benzin",
        fuel_type="benzin",
        gearbox="automatik",
        production_start=2018,
        production_end=2021,
        identification_confidence=90,
    )
    data.update(overrides)
    return VehicleVariant(**data)


def make_claim(**overrides) -> EvidenceClaim:
    data = dict(
        claim="Testaussage",
        category="zuverlaessigkeit",
        severity=2,
        frequency="unknown",
        source_url="https://www.adac.de/test",
        source_name="ADAC",
        source_type=SourceTier.B,
        publication_date="2025-01-01",
        exact_variant_match=85,
        confidence=85,
    )
    data.update(overrides)
    return EvidenceClaim(**data)


def make_safety_claim(**overrides) -> EvidenceClaim:
    data = dict(
        claim="Euro NCAP 5 Sterne",
        category="sicherheit",
        severity=1,
        source_url="https://www.euroncap.com/de/results/test",
        source_name="Euro NCAP",
        source_type=SourceTier.A,
        publication_date="2024-01-01",
        exact_variant_match=90,
        confidence=95,
        metric_name="euro_ncap_sterne",
        metric_value=5,
    )
    data.update(overrides)
    return EvidenceClaim(**data)


def make_dossier(variant=None, **overrides) -> VehicleDossier:
    data = dict(
        variant=variant or make_variant(),
        strengths=[],
        known_issues=[],
        recalls=[],
        safety_evidence=[make_safety_claim()],
        cost_evidence=[],
    )
    data.update(overrides)
    return VehicleDossier(**data)


def make_candidate(variant=None, **overrides) -> CandidateVariant:
    data = dict(
        variant=variant or make_variant(),
        typical_price_min=13000,
        typical_price_max=16000,
        seats=5,
    )
    data.update(overrides)
    return CandidateVariant(**data)
