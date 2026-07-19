"""Cache-Verhalten des Orchestrators: ein identisches Anforderungsprofil
darf keinen zweiten (kostenpflichtigen) Kandidatengenerierungs-Call
auslösen — z. B. nach Reload oder "Neu starten" mit denselben Angaben."""

from fastapi.testclient import TestClient

import app.orchestrator as orchestrator_module
from app.db import SessionLocal
from app.main import app
from app.orchestrator import _get_or_generate_candidates


def test_candidate_cache_hit_avoids_second_generation(requirements, monkeypatch):
    # Eindeutiger Wert, damit der Requirements-Hash nicht mit dem einer
    # anderen Testfunktion kollidiert — die Test-SQLite-DB wird über die
    # ganze Session hinweg geteilt (siehe conftest.py), ein Cache-Treffer
    # aus einem früheren Test würde diesen Test sonst falsch grün machen.
    requirements = requirements.model_copy(update={"budget_max": 21999})

    with TestClient(app):  # löst Base.metadata.create_all() über die Lifespan aus
        calls = []
        original = orchestrator_module.generate_candidates

        def counting_generate(req):
            calls.append(req)
            return original(req)

        monkeypatch.setattr(orchestrator_module, "generate_candidates", counting_generate)

        db = SessionLocal()
        try:
            first = _get_or_generate_candidates(db, requirements)
            second = _get_or_generate_candidates(db, requirements)
        finally:
            db.close()

        assert len(calls) == 1, "Zweiter Aufruf mit identischem Profil hätte den Cache treffen müssen"
        assert [c.variant.variant_key for c in first] == [c.variant.variant_key for c in second]
