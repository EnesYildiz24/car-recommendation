from datetime import datetime

from pydantic import BaseModel


class SaveRunRequest(BaseModel):
    label: str | None = None


class SavedRunView(BaseModel):
    id: str
    run_id: str
    label: str | None
    saved_at: datetime
    run_status: str
    run_created_at: datetime
    # Deterministisch aus requirements/result zusammengesetzt (Budget,
    # Karosserie, Getriebe) — reine Python-Formatierung, keine KI nötig.
    requirements_summary: str
    recommendations_count: int
