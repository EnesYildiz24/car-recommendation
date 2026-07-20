"""Deterministische Scoring-Engine.

Die KI liefert nur strukturierte Fakten (EvidenceClaims). Jeder Score wird
hier in Python berechnet: gleiche Eingaben und gleiche Evidence ergeben
immer denselben Score.
"""

from datetime import date
from statistics import fmean
from urllib.parse import quote

from app.schemas.evidence import EvidenceClaim
from app.schemas.requirements import UserRequirements
from app.schemas.results import RunResult, ScoredCandidate, SourceRef, SubScores
from app.schemas.vehicle import CandidateVariant, VehicleDossier
from app.scoring.evidence import compute_evidence
from app.scoring.policy import ScoringPolicy


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _issue_penalty(issue: EvidenceClaim, policy: ScoringPolicy, weight: float = 1.0) -> float:
    return (
        issue.severity
        * policy.frequency_factors[issue.frequency]
        * policy.source_tier_factors[issue.source_type.value]
        * (issue.exact_variant_match / 100.0)
        * weight
    )


# ---------------------------------------------------------------- Hard Gates


def apply_hard_gates(
    req: UserRequirements, cand: CandidateVariant, dossier: VehicleDossier, policy: ScoringPolicy
) -> list[str]:
    reasons: list[str] = []
    v = dossier.variant
    gates = policy.hard_gates

    if v.identification_confidence < gates.min_identification_confidence:
        reasons.append("Fahrzeugvariante nicht ausreichend sicher identifiziert")
    if cand.seats is not None and cand.seats < req.passengers_min:
        reasons.append(f"Zu wenige Sitzplätze ({cand.seats} statt {req.passengers_min})")
    if req.passengers_max is not None and cand.seats is not None and cand.seats > req.passengers_max:
        reasons.append(f"Mehr Sitzplätze als gewünscht ({cand.seats} statt max. {req.passengers_max})")
    if req.gearbox_preferences and v.gearbox not in req.gearbox_preferences:
        reasons.append(f"Getriebe ({v.gearbox_label}) entspricht nicht der Vorgabe")
    if req.minimum_year and v.production_end and v.production_end < req.minimum_year:
        reasons.append(f"Bauzeitraum endet vor Mindestbaujahr {req.minimum_year}")
    if cand.typical_price_min and cand.typical_price_min > req.budget_max * gates.budget_tolerance:
        reasons.append(
            f"Mit hoher Sicherheit außerhalb des Budgets "
            f"(typisch ab {cand.typical_price_min} €)"
        )

    # Kritisches Problem, das exakt zur Variante passt. Foren (Stufe D)
    # allein dürfen nie zum Ausschluss führen — Tier-Vergleich als String
    # funktioniert, weil A < B < C < D alphabetisch geordnet ist.
    for issue in dossier.known_issues + dossier.recalls:
        if (
            issue.severity >= gates.critical_issue_severity
            and issue.exact_variant_match >= gates.critical_issue_min_variant_match
            and issue.source_type.value <= gates.critical_issue_max_tier
        ):
            reasons.append(f"Kritisches bekanntes Problem: {issue.claim} ({issue.source_name})")

    if gates.require_safety_evidence and not dossier.safety_evidence:
        reasons.append("Wesentliche Sicherheitsinformationen fehlen")

    return reasons


# ---------------------------------------------------------------- Teilscores


def _reliability_score(dossier: VehicleDossier, policy: ScoringPolicy) -> float:
    r = policy.reliability
    bonus = sum(
        r.strength_bonus * (s.confidence / 100.0)
        for s in dossier.strengths
        if s.category == "zuverlaessigkeit"
    )
    score = r.baseline + min(r.strength_bonus_cap, bonus)
    for issue in dossier.known_issues:
        if issue.category == "zuverlaessigkeit":
            score -= _issue_penalty(issue, policy)
    # Behobene Rückrufe wiegen halb so schwer wie offene Serienprobleme.
    for recall in dossier.recalls:
        score -= _issue_penalty(recall, policy, weight=0.5)
    return _clamp(score)


def _safety_score(dossier: VehicleDossier, policy: ScoringPolicy) -> float:
    ratings = [
        c.metric_value / 5.0 * 100.0
        for c in dossier.safety_evidence
        if c.metric_name == "euro_ncap_sterne" and c.metric_value is not None
    ]
    score = fmean(ratings) if ratings else (60.0 if dossier.safety_evidence else 50.0)
    for issue in dossier.known_issues:
        if issue.category == "sicherheit":
            score -= _issue_penalty(issue, policy)
    return _clamp(score)


def _cost_score(dossier: VehicleDossier, policy: ScoringPolicy) -> float:
    k = policy.kosten
    repair = k.baseline
    for c in dossier.cost_evidence + dossier.known_issues:
        if c.repair_cost_max:
            repair -= min(k.repair_cost_penalty_cap, c.repair_cost_max / k.repair_cost_penalty_divisor)
    repair += sum(k.strength_bonus for s in dossier.strengths if s.category == "kosten")
    repair = _clamp(repair)

    verbrauch = next(
        (
            c.metric_value
            for c in dossier.cost_evidence
            if c.metric_name == "verbrauch_l_100km" and c.metric_value is not None
        ),
        None,
    )
    if verbrauch is None:
        return repair
    fuel = _clamp(100.0 - (verbrauch - k.verbrauch_ideal) * k.verbrauch_penalty_per_liter)
    return k.verbrauch_weight * fuel + (1.0 - k.verbrauch_weight) * repair


def _alltag_score(dossier: VehicleDossier, policy: ScoringPolicy) -> float:
    a = policy.alltag
    categories = ("alltag", "komfort")
    bonus = sum(a.strength_bonus for s in dossier.strengths if s.category in categories)
    score = a.baseline + min(a.strength_bonus_cap, bonus)
    score -= sum(
        i.severity * a.issue_penalty_per_severity
        for i in dossier.known_issues
        if i.category in categories
    )
    return _clamp(score)


def _fit_score(req: UserRequirements, cand: CandidateVariant) -> tuple[float, str]:
    v = cand.variant
    sentences: list[str] = []

    if not req.body_types:
        body = 80.0
    elif v.body_type in req.body_types:
        body = 100.0
        sentences.append(f"Die Karosserieform ({v.body_type}) entspricht deinem Wunsch.")
    else:
        body = 40.0

    if not req.gearbox_preferences:
        gearbox = 80.0
    elif v.gearbox in req.gearbox_preferences:
        gearbox = 100.0
        sentences.append(f"{v.gearbox_label} wie gewünscht.")
    else:
        gearbox = 0.0

    if not req.fuel_preferences:
        fuel = 80.0
    elif v.fuel_type in req.fuel_preferences:
        fuel = 100.0
    else:
        fuel = 50.0

    if cand.seats is None:
        seats = 70.0
    elif cand.seats >= req.passengers_min:
        seats = 100.0
        sentences.append(f"Bietet Platz für {cand.seats} Personen.")
    else:
        seats = 0.0

    if v.fuel_type == "hybrid" and req.usage_city_percent >= 60:
        sentences.append(
            f"Der Vollhybrid passt gut zum hohen Stadtanteil ({req.usage_city_percent} %)."
        )
    if v.fuel_type == "diesel" and req.usage_highway_percent >= 60:
        sentences.append("Der Diesel passt zum hohen Autobahnanteil.")

    score = 0.30 * body + 0.25 * gearbox + 0.20 * fuel + 0.25 * seats
    return score, " ".join(sentences)


def _fahrspass_score(cand: CandidateVariant) -> float:
    """Reine Leistung (power_kw) als Näherung für Fahrspaß — kein
    Auspuffklang o. Ä., dafür gibt es keine belastbare Datenquelle.
    Nur relevant, wenn der Nutzer diese Priorität explizit setzt
    (Basisgewicht 0 in der Policy), daher kein Boni-System nötig."""
    kw = cand.variant.power_kw
    if kw is None:
        return 50.0
    return _clamp(kw * 0.4)  # 250 kW (≈340 PS) -> 100 Punkte


def _price_score(req: UserRequirements, cand: CandidateVariant) -> float:
    if not (cand.typical_price_min and cand.typical_price_max):
        return 60.0
    mid = (cand.typical_price_min + cand.typical_price_max) / 2.0
    utilization = mid / req.budget_max
    if utilization > 1.0:
        return _clamp(100.0 - (utilization - 1.0) * 300.0)
    if utilization >= 0.7:
        return 90.0 + (utilization - 0.7) / 0.3 * 10.0
    return 85.0


def _risk_penalty(dossier: VehicleDossier, policy: ScoringPolicy) -> float:
    rp = policy.risk_penalty
    penalty = 0.0
    for issue in dossier.known_issues + dossier.recalls:
        if issue.severity >= rp.min_severity and issue.exact_variant_match >= rp.min_variant_match:
            penalty += (
                (issue.severity - rp.min_severity + 1)
                * policy.frequency_factors[issue.frequency]
                * policy.source_tier_factors[issue.source_type.value]
                * (issue.exact_variant_match / 100.0)
                * rp.factor
            )
    return round(penalty, 1)


# ------------------------------------------------------------- Aufbereitung


def _search_links(req: UserRequirements, cand: CandidateVariant) -> list[str]:
    v = cand.variant
    make = quote(v.make.lower().replace(" ", "-"))
    model = quote(v.model.lower().replace(" ", "-"))
    year = max(v.production_start, req.minimum_year or 0)
    return [
        f"https://www.autoscout24.de/lst/{make}/{model}"
        f"?fregfrom={year}&priceto={req.budget_max}&sort=standard",
        f"https://www.kleinanzeigen.de/s-autos/{make}-{model}/k0c216",
    ]


def check_points(dossier: VehicleDossier) -> list[str]:
    points = ["Servicehistorie und HU-Protokolle vorlegen lassen", "Probefahrt mit kaltem Motor"]
    if dossier.variant.fuel_type == "hybrid":
        points.append("Zustand der Hybridbatterie prüfen lassen")
    if dossier.variant.fuel_type in ("autogas", "erdgas"):
        points.append("Gasanlagen-TÜV (alle 2 Jahre) und Tankventil-Prüfdatum vorlegen lassen")
    for issue in sorted(dossier.known_issues, key=lambda i: -i.severity):
        if issue.severity >= 3:
            points.append(f"Gezielt prüfen: {issue.claim}")
    for recall in dossier.recalls:
        points.append(f"Rückruf erledigt? {recall.claim}")
    return points[:8]


def avoid_list(dossier: VehicleDossier) -> list[str]:
    avoid = []
    for issue in dossier.known_issues + dossier.recalls:
        if issue.severity >= 4 and issue.affected_variants:
            period = f" ({issue.production_period})" if issue.production_period else ""
            avoid.append(f"Meiden: {', '.join(issue.affected_variants)}{period}")
    return sorted(set(avoid))


# ------------------------------------------------------------------- Kernel


def _effective_weights(req: UserRequirements, policy: ScoringPolicy) -> dict[str, float]:
    """Wendet die vom Nutzer gerankten Prioritäten (Rang 1 = wichtigste) als
    Bonus auf die Basisgewichtung an. Der Bonus wird den unpriorisierten
    Dimensionen proportional entzogen (nicht durch simples Renormieren aller
    Gewichte), damit jede priorisierte Dimension garantiert über ihren
    Basiswert steigt — sonst könnte eine niedrige Priorität (Rang 3) durch
    gleichzeitig hoch priorisierte andere Dimensionen sogar unter ihren
    Basiswert fallen, was der Nutzererwartung widerspricht."""
    weights = dict(policy.weights)
    boosts = {
        key: policy.priority_boost.get(f"rank_{rank}", 0.0)
        for key, rank in req.priorities.items()
        if key in weights
    }
    boost_total = sum(boosts.values())
    if boost_total <= 0:
        return weights

    non_prioritized = [k for k in weights if k not in boosts]
    non_prioritized_total = sum(weights[k] for k in non_prioritized)
    shrink_factor = max(0.0, (non_prioritized_total - boost_total) / non_prioritized_total) if non_prioritized_total > 0 else 0.0

    for key, boost in boosts.items():
        weights[key] += boost
    for key in non_prioritized:
        weights[key] *= shrink_factor
    return weights


def score_candidate(
    req: UserRequirements,
    cand: CandidateVariant,
    dossier: VehicleDossier,
    policy: ScoringPolicy,
    reference_date: date,
    researched: bool = True,
) -> ScoredCandidate:
    evidence = compute_evidence(dossier, policy, reference_date)
    exclusion_reasons = apply_hard_gates(req, cand, dossier, policy)

    fit, fit_explanation = _fit_score(req, cand)
    subscores = SubScores(
        nutzerpassung=round(fit, 1),
        zuverlaessigkeit=round(_reliability_score(dossier, policy), 1),
        sicherheit=round(_safety_score(dossier, policy), 1),
        laufende_kosten=round(_cost_score(dossier, policy), 1),
        alltagstauglichkeit=round(_alltag_score(dossier, policy), 1),
        preispassung=round(_price_score(req, cand), 1),
        fahrspass=round(_fahrspass_score(cand), 1),
    )
    w = _effective_weights(req, policy)
    base = (
        subscores.nutzerpassung * w["nutzerpassung"]
        + subscores.zuverlaessigkeit * w["zuverlaessigkeit"]
        + subscores.sicherheit * w["sicherheit"]
        + subscores.laufende_kosten * w["laufende_kosten"]
        + subscores.alltagstauglichkeit * w["alltagstauglichkeit"]
        + subscores.preispassung * w["preispassung"]
        + subscores.fahrspass * w["fahrspass"]
    )
    # Endscore aus den gerundeten Anzeigwerten, damit die Rechnung
    # base_score − risk_penalty für den Nutzer exakt nachvollziehbar ist.
    base = round(base, 1)
    penalty = _risk_penalty(dossier, policy)
    total = _clamp(round(base - penalty, 1))

    seen_urls: set[str] = set()
    sources = []
    for c in dossier.all_claims():
        if c.source_url not in seen_urls:
            seen_urls.add(c.source_url)
            sources.append(SourceRef(name=c.source_name, url=c.source_url, tier=c.source_type.value))

    strengths = [s.claim for s in sorted(dossier.strengths, key=lambda s: -s.confidence)][:5]
    risks = [
        i.claim
        for i in sorted(dossier.known_issues + dossier.recalls, key=lambda i: -i.severity)
    ][:5]

    return ScoredCandidate(
        variant=dossier.variant,
        image_urls=dossier.image_urls,
        total_score=total,
        base_score=base,
        risk_penalty=penalty,
        subscores=subscores,
        evidence=evidence,
        strengths=strengths,
        risks=risks,
        avoid=avoid_list(dossier),
        fit_explanation=fit_explanation,
        missing_evidence=dossier.missing_evidence,
        contradictions=dossier.contradictions,
        sources=sources,
        search_links=_search_links(req, cand),
        check_points=check_points(dossier),
        excluded=bool(exclusion_reasons),
        exclusion_reasons=exclusion_reasons,
        researched=researched,
    )


def rank_candidates(
    scored: list[ScoredCandidate], policy: ScoringPolicy, prefilter_log: list[str]
) -> RunResult:
    """Erzeugt das Endergebnis. Kandidaten mit Evidence Score unter der
    "vorläufig"-Schwelle dürfen nie als Top-Empfehlung erscheinen.
    Noch nicht recherchierte Kandidaten (researched=False) landen unabhängig
    von ihrem vorläufigen Score im Browsing-Topf, nicht bei "abgelehnt" —
    sie wurden ja noch nicht wirklich bewertet, nur provisorisch verortet."""
    unresearched = [s for s in scored if not s.researched]
    researched = [s for s in scored if s.researched]

    min_evidence = policy.evidence_status["vorlaeufig"]
    eligible = [s for s in researched if not s.excluded and s.evidence.total >= min_evidence]
    weak = [s for s in researched if not s.excluded and s.evidence.total < min_evidence]
    excluded = [s for s in researched if s.excluded]

    # Bei Score-Gleichstand gewinnt die bessere Beweislage; variant_key
    # als letzter Tie-Break hält die Reihenfolge deterministisch.
    eligible.sort(key=lambda s: (-s.total_score, -s.evidence.total, s.variant.variant_key))
    recommendations = eligible[: policy.results.max_recommendations]

    rejected = excluded + eligible[policy.results.max_recommendations :]
    for s in weak:
        s.exclusion_reasons = [
            f"Unzureichende Beweislage (Evidence Score {s.evidence.total}/100) — "
            "keine belastbare Empfehlung möglich"
        ]
    rejected += weak
    rejected.sort(key=lambda s: (-s.total_score, s.variant.variant_key))
    unresearched.sort(key=lambda s: (-s.total_score, s.variant.variant_key))

    return RunResult(
        recommendations=recommendations,
        rejected=rejected,
        unresearched=unresearched,
        prefilter_log=prefilter_log,
        policy_version=policy.version,
    )
