"""Zentraler Orchestrator: führt einen Recommendation Run durch.

Statusmodell: profil → kandidaten → recherche → scoring → ergebnis
(bei Fehlern: fehler). Jeder Zwischenschritt wird persistiert.
"""

import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.llm.candidates import generate_candidates
from app.llm.research import research_variant
from app.models_db import DossierCache, Run
from app.prefilter import prefilter
from app.schemas.requirements import UserRequirements
from app.schemas.vehicle import CandidateVariant, VehicleDossier
from app.scoring.engine import rank_candidates, score_candidate
from app.scoring.policy import load_policy

logger = logging.getLogger(__name__)


def _get_or_research_dossier(db: Session, cand: CandidateVariant) -> VehicleDossier:
    key = cand.variant.variant_key
    cached = db.get(DossierCache, key)
    if cached is not None:
        last = cached.last_updated
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - last
        if age < timedelta(days=settings.dossier_max_age_days):
            logger.info("Dossier-Cache-Treffer: %s", key)
            return VehicleDossier.model_validate(cached.dossier)

    logger.info("Recherchiere Variante: %s", key)
    try:
        dossier = research_variant(cand.variant)
    except Exception:
        # Eine fehlgeschlagene Recherche darf den Run nicht kippen — die
        # Variante läuft mit leerem Dossier weiter und fällt über die
        # Evidence-/Safety-Regeln sichtbar aus der Empfehlung.
        logger.exception("Recherche fehlgeschlagen: %s", key)
        return VehicleDossier(
            variant=cand.variant,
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


def execute_run(run_id: str) -> None:
    db = SessionLocal()
    try:
        run = db.get(Run, run_id)
        if run is None:
            return
        req = UserRequirements.model_validate(run.requirements)
        policy = load_policy()
        run.policy_version = policy.version

        _set_status(db, run, "kandidaten")
        candidates = generate_candidates(req)
        kept, prefilter_log = prefilter(req, candidates, policy)
        run.candidates = [c.model_dump(mode="json") for c in candidates]
        run.prefilter_log = prefilter_log
        db.commit()

        _set_status(db, run, "recherche")
        # Kostenkontrolle: Websuche pro Variante ist der teuerste Schritt im
        # ganzen Run (siehe research_max_candidates-Kommentar in config.py).
        # Ergebnis bleibt trotzdem 3–5 Empfehlungen, also reicht eine
        # begrenzte, aber großzügige Forschungs-Batch.
        to_research = kept[: settings.research_max_candidates]
        skipped = kept[settings.research_max_candidates :]
        if skipped:
            prefilter_log.extend(
                f"{c.variant.display_name} — Recherche-Kontingent erschöpft "
                f"(nur die ersten {settings.research_max_candidates} Kandidaten recherchiert)"
                for c in skipped
            )
            run.prefilter_log = prefilter_log
            db.commit()
        dossiers = [(cand, _get_or_research_dossier(db, cand)) for cand in to_research]
        run.dossier_keys = [cand.variant.variant_key for cand, _ in dossiers]
        db.commit()

        _set_status(db, run, "scoring")
        today = date.today()
        scored = [
            score_candidate(req, cand, dossier, policy, reference_date=today)
            for cand, dossier in dossiers
        ]
        result = rank_candidates(scored, policy, prefilter_log)
        run.result = result.model_dump(mode="json")
        _set_status(db, run, "ergebnis")
    except Exception:
        logger.exception("Run %s fehlgeschlagen", run_id)
        db.rollback()
        run = db.get(Run, run_id)
        if run is not None:
            run.status = "fehler"
            run.error = "Interner Fehler bei der Recherche oder Bewertung"
            db.commit()
    finally:
        db.close()
