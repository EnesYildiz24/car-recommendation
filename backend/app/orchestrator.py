"""Zentraler Orchestrator: führt einen Recommendation Run durch.

Zweistufig, damit nur recherchiert wird, was den Nutzer wirklich
interessiert (Kostenkontrolle):

1. execute_candidates_stage: Kandidaten erzeugen, vorfiltern, provisorisch
   bewerten (nur Nutzerpassung/Preis — kostet keine Websuche). Der Run
   bleibt im Status "kandidaten_bereit" zum Durchstöbern.
2. execute_variant_research: recherchiert EIN Fahrzeug auf Klick und
   aktualisiert dessen Eintrag im gespeicherten Ergebnis.

Statusmodell: profil → kandidaten → kandidaten_bereit (bei Fehlern: fehler).
"""

import hashlib
import json
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.llm.candidates import generate_candidates
from app.llm.listing import identify_variant
from app.llm.research import research_variant
from app.models_db import CandidateCache, DossierCache, Run
from app.prefilter import prefilter
from app.schemas.listing import ListingCheckResult, ListingFacts
from app.security import detect_injection_markers
from app.schemas.requirements import UserRequirements
from app.schemas.results import RunResult, SourceRef
from app.schemas.vehicle import CandidateVariant, VehicleDossier, VehicleVariant
from app.scoring.engine import avoid_list, check_points, rank_candidates, score_candidate
from app.scoring.evidence import compute_evidence
from app.scoring.listing import mileage_assessment, relevant_claims, seller_questions
from app.scoring.listing_extraction import extract_listing_numbers
from app.scoring.policy import load_policy

logger = logging.getLogger(__name__)


def _cache_is_fresh(last_updated: datetime, max_age_days: int) -> bool:
    last = last_updated if last_updated.tzinfo else last_updated.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - last < timedelta(days=max_age_days)


def _requirements_hash(req: UserRequirements) -> str:
    payload = json.dumps(req.model_dump(mode="json"), sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def _get_or_generate_candidates(db: Session, req: UserRequirements) -> list[CandidateVariant]:
    """Kandidatenlisten sind pro Anforderungsprofil gecacht — identisches
    Profil (Reload, "Neu starten", zweiter Versuch) kostet keinen erneuten
    Kandidatengenerierungs-Call."""
    key = _requirements_hash(req)
    cached = db.get(CandidateCache, key)
    if cached is not None and _cache_is_fresh(cached.last_updated, settings.candidate_cache_max_age_days):
        logger.info("Kandidaten-Cache-Treffer: %s", key)
        return [CandidateVariant.model_validate(c) for c in cached.candidates]

    candidates = generate_candidates(req)
    payload = [c.model_dump(mode="json") for c in candidates]
    if cached is None:
        db.add(CandidateCache(requirements_hash=key, candidates=payload))
    else:
        cached.candidates = payload
        cached.last_updated = datetime.now(timezone.utc)
    db.commit()
    return candidates


def _get_or_research_dossier(db: Session, variant: VehicleVariant) -> VehicleDossier:
    key = variant.variant_key
    cached = db.get(DossierCache, key)
    if cached is not None and _cache_is_fresh(cached.last_updated, settings.dossier_max_age_days):
        logger.info("Dossier-Cache-Treffer: %s", key)
        return VehicleDossier.model_validate(cached.dossier)

    logger.info("Recherchiere Variante: %s", key)
    try:
        dossier = research_variant(variant)
    except Exception:
        # Eine fehlgeschlagene Recherche darf den Run nicht kippen — die
        # Variante läuft mit leerem Dossier weiter und fällt über die
        # Evidence-/Safety-Regeln sichtbar aus der Empfehlung.
        logger.exception("Recherche fehlgeschlagen: %s", key)
        return VehicleDossier(
            variant=variant,
            missing_evidence=["Recherche fehlgeschlagen — keine Evidence verfügbar"],
        )
    payload = dossier.model_dump(mode="json")
    if cached is None:
        db.add(DossierCache(variant_key=key, dossier=payload))
    else:
        cached.dossier = payload
        cached.last_updated = datetime.now(timezone.utc)
    db.commit()
    return dossier


def _set_status(db: Session, run: Run, status: str) -> None:
    run.status = status
    db.commit()
    logger.info("Run %s: Status %s", run.id, status)


def execute_candidates_stage(run_id: str) -> None:
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is None:
            return
        req = UserRequirements.model_validate(run.requirements)
        policy = load_policy()
        run.policy_version = policy.version

        _set_status(db, run, "kandidaten")
        candidates = _get_or_generate_candidates(db, req)
        kept, prefilter_log = prefilter(req, candidates, policy)
        run.candidates = [c.model_dump(mode="json") for c in candidates]
        run.prefilter_log = prefilter_log
        db.commit()

        # Provisorische Bewertung ohne Recherche — Nutzerpassung/Preis sind
        # deterministisch aus dem Anforderungsprofil ableitbar, alles
        # Evidenzbasierte (Zuverlässigkeit/Sicherheit/Kosten) bleibt bis zur
        # echten Recherche auf neutralem Basiswert stehen.
        today = date.today()
        scored = [
            score_candidate(
                req,
                cand,
                VehicleDossier(variant=cand.variant),
                policy,
                reference_date=today,
                researched=False,
            )
            for cand in kept
        ]
        result = rank_candidates(scored, policy, prefilter_log)
        run.result = result.model_dump(mode="json")
        _set_status(db, run, "kandidaten_bereit")
    except Exception:
        logger.exception("Run %s (Kandidatenstufe) fehlgeschlagen", run_id)
        db.rollback()
        run = db.get(Run, run_id)
        if run is not None:
            run.status = "fehler"
            run.error = "Interner Fehler bei der Kandidatengenerierung"
            db.commit()
    finally:
        db.close()


def research_and_rescore_variant(run_id: str, variant_key: str) -> RunResult | None:
    """Recherchiert EIN Fahrzeug und schreibt das aktualisierte Ergebnis in
    den Run zurück. Läuft synchron im Request — Tavily + ein Extraktions-Call
    brauchen Sekunden bis niedrige Zehnersekunden, keine offene
    Agentenschleife mehr wie bei der providereigenen Websuche."""
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is None or run.result is None or run.candidates is None:
            return None

        req = UserRequirements.model_validate(run.requirements)
        policy = load_policy()

        candidates = [CandidateVariant.model_validate(c) for c in run.candidates]
        cand = next((c for c in candidates if c.variant.variant_key == variant_key), None)
        if cand is None:
            return None

        dossier = _get_or_research_dossier(db, cand.variant)
        today = date.today()
        updated = score_candidate(
            req, cand, dossier, policy, reference_date=today, researched=True
        )

        result = RunResult.model_validate(run.result)
        all_candidates = [
            c
            for c in (result.recommendations + result.rejected + result.unresearched)
            if c.variant.variant_key != variant_key
        ]
        all_candidates.append(updated)

        new_result = rank_candidates(all_candidates, policy, result.prefilter_log)
        run.result = new_result.model_dump(mode="json")
        db.commit()
        logger.info("Variante %s recherchiert und neu eingeordnet (Run %s)", variant_key, run_id)
        return new_result
    except Exception:
        logger.exception("Recherche für Variante %s (Run %s) fehlgeschlagen", variant_key, run_id)
        db.rollback()
        return None
    finally:
        db.close()


def check_listing(listing_text: str) -> ListingCheckResult:
    """Inseratprüfer (Schritt 2): identifiziert Fahrzeug und Eckdaten aus
    einem frei eingefügten Inserat, holt/recherchiert das Dossier der
    erkannten Variante (Dossier-Cache greift genauso wie beim
    Modellberater) und gleicht Preis/Laufleistung/bekannte Probleme
    deterministisch dagegen ab. Läuft synchron im Request."""
    db = SessionLocal()
    try:
        policy = load_policy()
        injection_markers = detect_injection_markers(listing_text)
        if injection_markers:
            logger.warning("Möglicher Prompt-Injection-Versuch im Inseratstext: %s", injection_markers)
        numbers = extract_listing_numbers(listing_text)
        variant_id = identify_variant(listing_text)
        facts = ListingFacts(
            variant=variant_id.variant,
            price=numbers.price,
            mileage_km=numbers.mileage_km,
            first_registration_year=numbers.first_registration_year,
            seller_type=numbers.seller_type,
            extraction_notes=variant_id.extraction_notes + numbers.notes,
        )
        dossier = _get_or_research_dossier(db, facts.variant)

        today = date.today()
        evidence = compute_evidence(dossier, policy, today)
        year = facts.first_registration_year
        issues = relevant_claims(dossier.known_issues, year)
        recalls = relevant_claims(dossier.recalls, year)

        warnings: list[str] = []
        if injection_markers:
            warnings.append(
                "Der eingefügte Text enthält Formulierungen, die wie eine Anweisung an die "
                "KI aussehen (z. B. \"ignoriere alle Anweisungen\") — Ergebnisse mit besonderer "
                "Vorsicht lesen."
            )
        if facts.variant.identification_confidence < policy.hard_gates.min_identification_confidence:
            warnings.append(
                "Das Fahrzeug aus dem Inserat konnte nicht sicher identifiziert werden "
                f"(Konfidenz {facts.variant.identification_confidence}/100) — Ergebnisse mit Vorsicht lesen."
            )
        if policy.hard_gates.require_safety_evidence and not dossier.safety_evidence:
            warnings.append("Keine Sicherheitsbewertung für diese Variante gefunden.")

        seen_urls: set[str] = set()
        sources = []
        for c in dossier.all_claims():
            if c.source_url not in seen_urls:
                seen_urls.add(c.source_url)
                sources.append(SourceRef(name=c.source_name, url=c.source_url, tier=c.source_type.value))

        logger.info("Inserat geprüft: %s", facts.variant.variant_key)
        return ListingCheckResult(
            listing_facts=facts,
            mileage_assessment=mileage_assessment(facts.mileage_km, year, today.year, today.month),
            evidence=evidence,
            strengths=[s.claim for s in sorted(dossier.strengths, key=lambda s: -s.confidence)][:5],
            relevant_known_issues=[c.claim for c in issues],
            relevant_recalls=[c.claim for c in recalls],
            avoid=avoid_list(dossier),
            check_points=check_points(dossier),
            seller_questions=seller_questions(recalls, issues),
            missing_evidence=dossier.missing_evidence,
            contradictions=dossier.contradictions,
            sources=sources,
            warnings=warnings,
        )
    finally:
        db.close()
