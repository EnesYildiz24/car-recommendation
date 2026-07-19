"""Evidence Score: bewertet die Qualität der Beweislage eines Dossiers.

Wichtig: Der Evidence Score fließt nicht in den Fahrzeugscore ein.
Er bestimmt nur den Status (evidenzgestützt / vorläufig / unzureichend).
"""

from datetime import date
from statistics import fmean
from urllib.parse import urlparse

from app.schemas.results import EvidenceBreakdown
from app.schemas.vehicle import VehicleDossier
from app.scoring.policy import ScoringPolicy


def _domain(url: str) -> str:
    netloc = urlparse(url).netloc.lower()
    return netloc.removeprefix("www.")


def _parse_date(value: str) -> date | None:
    """Quellen und Extraktion liefern oft nur Jahr oder Jahr-Monat statt
    eines vollen ISO-Datums (z. B. "2025-06" oder "2025") — date.fromisoformat
    akzeptiert nur YYYY-MM-DD und würde sonst crashen."""
    parts = value.split("-")
    try:
        if len(parts) == 1:
            return date(int(parts[0]), 1, 1)
        if len(parts) == 2:
            return date(int(parts[0]), int(parts[1]), 1)
        return date.fromisoformat(value)
    except ValueError:
        return None


def _recency_score(publication_date: str | None, reference_date: date, policy: ScoringPolicy) -> float:
    if not publication_date:
        return 50.0
    published = _parse_date(publication_date)
    if published is None:
        return 50.0
    months = (reference_date.year - published.year) * 12 + (reference_date.month - published.month)
    full = policy.recency.full_score_months
    zero = policy.recency.zero_score_months
    if months <= full:
        return 100.0
    if months >= zero:
        return 0.0
    return 100.0 * (zero - months) / (zero - full)


def status_for(total: float, policy: ScoringPolicy) -> str:
    if total >= policy.evidence_status["evidenzgestuetzt"]:
        return "evidenzgestuetzt"
    if total >= policy.evidence_status["vorlaeufig"]:
        return "vorlaeufig"
    return "unzureichend"


def compute_evidence(
    dossier: VehicleDossier, policy: ScoringPolicy, reference_date: date
) -> EvidenceBreakdown:
    claims = dossier.all_claims()
    if not claims:
        return EvidenceBreakdown(
            quellenqualitaet=0,
            variantenuebereinstimmung=0,
            unabhaengige_bestaetigung=0,
            abdeckung=0,
            aktualitaet=0,
            total=0,
            status="unzureichend",
        )

    quality = fmean(policy.source_tier_quality[c.source_type.value] for c in claims)
    variant_match = fmean(c.exact_variant_match for c in claims)

    # Unabhängige Bestätigung: ein negativer Claim gilt als bestätigt, wenn
    # seine Kategorie von mindestens zwei verschiedenen Domains belegt ist.
    # Identisch abgeschriebene Artikel derselben Domain zählen so nicht doppelt.
    negatives = dossier.known_issues + dossier.recalls
    if negatives:
        confirmed = 0
        for issue in negatives:
            domains = {_domain(c.source_url) for c in claims if c.category == issue.category}
            if len(domains) >= 2:
                confirmed += 1
        confirmation = 100.0 * confirmed / len(negatives)
    else:
        domains = {_domain(c.source_url) for c in claims}
        confirmation = min(len(domains) / 4.0, 1.0) * 100.0

    dimension_lists = [
        dossier.strengths,
        dossier.known_issues,
        dossier.recalls,
        dossier.safety_evidence,
        dossier.cost_evidence,
    ]
    coverage = 100.0 * sum(1 for lst in dimension_lists if lst) / len(dimension_lists)

    recency = fmean(_recency_score(c.publication_date, reference_date, policy) for c in claims)

    w = policy.evidence_weights
    total = (
        quality * w["quellenqualitaet"]
        + variant_match * w["variantenuebereinstimmung"]
        + confirmation * w["unabhaengige_bestaetigung"]
        + coverage * w["abdeckung"]
        + recency * w["aktualitaet"]
    )

    return EvidenceBreakdown(
        quellenqualitaet=round(quality, 1),
        variantenuebereinstimmung=round(variant_match, 1),
        unabhaengige_bestaetigung=round(confirmation, 1),
        abdeckung=round(coverage, 1),
        aktualitaet=round(recency, 1),
        total=round(total, 1),
        status=status_for(total, policy),
    )
