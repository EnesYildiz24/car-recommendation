from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.llm.intake import ChatMessage, IntakeResult, run_intake
from app.models_db import Run
from app.orchestrator import check_listing, execute_candidates_stage, research_and_rescore_variant
from app.schemas.listing import ListingCheckResult
from app.schemas.requirements import UserRequirements

router = APIRouter(prefix="/api")


class IntakeRequest(BaseModel):
    messages: list[ChatMessage]


class RunCreateRequest(BaseModel):
    requirements: UserRequirements


class RunCreateResponse(BaseModel):
    run_id: str


class ListingCheckRequest(BaseModel):
    listing_text: str


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.post("/intake")
def intake(payload: IntakeRequest) -> IntakeResult:
    return run_intake(payload.messages)


@router.post("/runs", status_code=201)
def create_run(
    payload: RunCreateRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RunCreateResponse:
    run = Run(requirements=payload.requirements.model_dump(mode="json"))
    db.add(run)
    db.commit()
    background.add_task(execute_candidates_stage, run.id)
    return RunCreateResponse(run_id=run.id)


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db)) -> dict:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run nicht gefunden")
    return {
        "run_id": run.id,
        "status": run.status,
        "error": run.error,
        "policy_version": run.policy_version,
        "prefilter_log": run.prefilter_log,
        "result": run.result,
        "created_at": run.created_at.isoformat(),
    }


@router.post("/runs/{run_id}/research/{variant_key}")
def research_variant_endpoint(
    run_id: str, variant_key: str, db: Session = Depends(get_db)
) -> dict:
    """Recherchiert EIN Fahrzeug auf Anfrage (kostet erst hier eine
    Websuche) und gibt das aktualisierte Gesamtergebnis zurück. Läuft
    synchron — dauert typischerweise Sekunden bis niedrige Zehnersekunden."""
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run nicht gefunden")
    result = research_and_rescore_variant(run_id, variant_key)
    if result is None:
        raise HTTPException(status_code=404, detail="Fahrzeug nicht gefunden")
    return result.model_dump(mode="json")


@router.post("/listing-check")
def listing_check_endpoint(payload: ListingCheckRequest) -> ListingCheckResult:
    """Inseratprüfer (Schritt 2): Fahrzeug + Eckdaten aus dem Inserat
    identifizieren und gegen das recherchierte Dossier abgleichen. Läuft
    synchron — Sekunden bis niedrige Zehnersekunden, wie die Recherche
    pro Kandidat."""
    if not payload.listing_text.strip():
        raise HTTPException(status_code=400, detail="Inseratstext ist leer")
    return check_listing(payload.listing_text)
