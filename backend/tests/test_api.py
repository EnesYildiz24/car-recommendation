"""End-to-End im Mock-Modus: Intake → Run → Ergebnis mit allen Abnahmeregeln."""

from fastapi.testclient import TestClient

from app.llm.intake import MOCK_QUESTIONS
from app.main import app


def _complete_intake(client: TestClient) -> dict:
    messages = []
    reply = None
    for _ in range(len(MOCK_QUESTIONS) + 1):
        messages.append({"role": "user", "content": "ok"})
        response = client.post("/api/intake", json={"messages": messages})
        assert response.status_code == 200
        data = response.json()
        if data["complete"]:
            return data
        messages.append({"role": "assistant", "content": data["reply"]})
        reply = data["reply"]
    raise AssertionError(f"Intake wurde nie complete, letzte Frage: {reply}")


def test_full_run_mock_mode():
    with TestClient(app) as client:
        intake = _complete_intake(client)
        assert intake["requirements"] is not None

        created = client.post("/api/runs", json={"requirements": intake["requirements"]})
        assert created.status_code == 201
        run_id = created.json()["run_id"]

        run = client.get(f"/api/runs/{run_id}").json()
        assert run["status"] == "ergebnis", run.get("error")
        result = run["result"]

        # 3–5 Empfehlungen, deterministisch sortiert
        recs = result["recommendations"]
        assert 3 <= len(recs) <= 5
        scores = [r["total_score"] for r in recs]
        assert scores == sorted(scores, reverse=True)

        # Toyota Corolla Hybrid ist die Top-Empfehlung des Beispielprofils
        top = recs[0]
        assert top["variant"]["make"] == "Toyota"
        assert top["evidence"]["status"] == "evidenzgestuetzt"

        # Kritische bekannte Problemvariante (Golf VII DSG) wird erkannt
        rejected = result["rejected"]
        golf = next(r for r in rejected if r["variant"]["make"] == "VW")
        assert any("Kritisches bekanntes Problem" in x for x in golf["exclusion_reasons"])
        assert golf["evidence"]["total"] >= 50, "Ablehnung ist selbst evidenzgestützt"

        # Mindestens zwei abgelehnte Kandidaten werden gezeigt
        assert len(rejected) >= 2

        # Jede Empfehlung: Quellen vorhanden, keine Empfehlung mit Evidence < 50
        for rec in recs:
            assert rec["sources"], "Jede Empfehlung braucht Quellen"
            assert rec["evidence"]["total"] >= 50
            assert not rec["excluded"]
            assert rec["search_links"]

        # Harte Nutzeranforderungen werden nie verletzt
        for rec in recs:
            assert rec["variant"]["gearbox"] == "automatik"

        # Vorfilterung ist nachvollziehbar protokolliert
        assert any("BMW" in entry for entry in result["prefilter_log"])


def test_run_not_found():
    with TestClient(app) as client:
        assert client.get("/api/runs/gibtsnicht").status_code == 404
