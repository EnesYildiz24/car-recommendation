import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.csrf import require_csrf_header
from app.auth.dependencies import require_approved_user
from app.db import get_db
from app.models_db import Run, SavedRun, User
from app.orchestrator import check_listing, execute_candidates_stage, research_and_rescore_variant
from app.schemas.listing import ListingCheckResult
from app.schemas.requirements import UserRequirements
from app.schemas.saved_runs import SaveRunRequest, SavedRunView

# /health bleibt bewusst öffentlich (reiner Liveness-Check, keine Daten) —
# eigener Router ohne Auth-Gate, damit es nicht versehentlich mitgesperrt wird.
public_router = APIRouter(prefix="/api")

# Login ist für die ganze restliche App Pflicht (nicht nur die
# kostenpflichtigen Endpunkte) — die Seite verursacht echte API-Kosten,
# jedes Konto muss vom Admin manuell freigeschaltet werden, siehe
# app.models_db.User.is_approved.
router = APIRouter(prefix="/api", dependencies=[Depends(require_approved_user)])


class RunCreateRequest(BaseModel):
    requirements: UserRequirements


class RunCreateResponse(BaseModel):
    run_id: str


class ListingCheckRequest(BaseModel):
    listing_text: str


_BARE_URL_RE = re.compile(r"^https?://\S+$")


def _is_bare_url(text: str) -> bool:
    """True, wenn der komplette Text nur ein einzelner Link ist. Wir rufen
    Links (noch) nicht ab — würde die KI hier trotzdem einen Preis/
    Kilometerstand/Baujahr "erkennen", hätte sie ihn aus der URL-Struktur
    oder allgemeinem Modellwissen erfunden, nicht aus echten Inseratdaten."""
    return bool(_BARE_URL_RE.fullmatch(text.strip()))


@public_router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.post("/runs", status_code=201, dependencies=[Depends(require_csrf_header)])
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
def get_run(
    run_id: str, user: User = Depends(require_approved_user), db: Session = Depends(get_db)
) -> dict:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run nicht gefunden")
    is_saved = db.query(SavedRun).filter_by(user_id=user.id, run_id=run_id).one_or_none() is not None
    return {
        "run_id": run.id,
        "status": run.status,
        "error": run.error,
        "policy_version": run.policy_version,
        "prefilter_log": run.prefilter_log,
        "result": run.result,
        "created_at": run.created_at.isoformat(),
        "is_saved": is_saved,
    }


@router.post("/runs/{run_id}/research/{variant_key}", dependencies=[Depends(require_csrf_header)])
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


@router.post("/listing-check", dependencies=[Depends(require_csrf_header)])
def listing_check_endpoint(payload: ListingCheckRequest) -> ListingCheckResult:
    """Inseratprüfer (Schritt 2): Fahrzeug + Eckdaten aus dem Inserat
    identifizieren und gegen das recherchierte Dossier abgleichen. Läuft
    synchron — Sekunden bis niedrige Zehnersekunden, wie die Recherche
    pro Kandidat."""
    text = payload.listing_text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Inseratstext ist leer")
    if _is_bare_url(text):
        raise HTTPException(
            status_code=400,
            detail=(
                "Nur ein Link erkannt, kein Inseratstext. Links können aktuell nicht "
                "automatisch abgerufen werden — bitte den Beschreibungstext des Inserats "
                "einfügen (Titel, Ausstattung, Preis, Laufleistung, Erstzulassung)."
            ),
        )
    return check_listing(text)


def _requirements_summary(requirements: dict) -> str:
    """Kurzbeschreibung für die Liste gespeicherter Sitzungen — rein
    deterministisch aus den gespeicherten Requirements, keine KI nötig."""
    parts = []
    budget = requirements.get("budget_max")
    if budget:
        parts.append(f"{budget:,} €".replace(",", "."))
    if requirements.get("body_types"):
        parts.append(", ".join(requirements["body_types"]))
    if requirements.get("gearbox_preferences"):
        parts.append(", ".join(requirements["gearbox_preferences"]))
    return " · ".join(parts) or "Anforderungsprofil"


def _saved_run_view(saved: SavedRun, run: Run) -> SavedRunView:
    result = run.result or {}
    return SavedRunView(
        id=saved.id,
        run_id=run.id,
        label=saved.label,
        saved_at=saved.created_at,
        run_status=run.status,
        run_created_at=run.created_at,
        requirements_summary=_requirements_summary(run.requirements or {}),
        recommendations_count=len(result.get("recommendations", [])),
    )


@router.post("/runs/{run_id}/save", dependencies=[Depends(require_csrf_header)])
def save_run(
    run_id: str,
    payload: SaveRunRequest,
    user: User = Depends(require_approved_user),
    db: Session = Depends(get_db),
) -> dict:
    """Stern-Button: merkt sich einen Run für den eingeloggten Nutzer.
    Erneutes Speichern desselben Runs ändert nur das Label, statt einen
    zweiten Eintrag anzulegen (UniqueConstraint auf user_id+run_id)."""
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run nicht gefunden")
    existing = db.query(SavedRun).filter_by(user_id=user.id, run_id=run_id).one_or_none()
    if existing is None:
        db.add(SavedRun(user_id=user.id, run_id=run_id, label=payload.label))
    elif payload.label is not None:
        existing.label = payload.label
    db.commit()
    return {"is_saved": True}


@router.delete("/runs/{run_id}/save", dependencies=[Depends(require_csrf_header)])
def unsave_run(
    run_id: str, user: User = Depends(require_approved_user), db: Session = Depends(get_db)
) -> dict:
    db.query(SavedRun).filter_by(user_id=user.id, run_id=run_id).delete()
    db.commit()
    return {"is_saved": False}


@router.get("/saved-runs")
def list_saved_runs(
    user: User = Depends(require_approved_user), db: Session = Depends(get_db)
) -> list[SavedRunView]:
    saved = db.query(SavedRun).filter_by(user_id=user.id).order_by(SavedRun.created_at.desc()).all()
    views = []
    for s in saved:
        run = db.get(Run, s.run_id)
        if run is None:
            continue  # verwaist — Run wurde anderweitig entfernt
        views.append(_saved_run_view(s, run))
    return views
