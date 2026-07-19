"""End-to-End im Mock-Modus: Intake → Kandidatenliste → Recherche pro
Fahrzeug (auf Anfrage) → Ergebnis, mit allen Abnahmeregeln."""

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


def _research_all(client: TestClient, run_id: str, candidates: list[dict]) -> dict:
    """Stößt die Recherche für jeden übergebenen Kandidaten nacheinander an
    und gibt das zuletzt zurückgegebene Gesamtergebnis zurück."""
    result = None
    for cand in candidates:
        response = client.post(f"/api/runs/{run_id}/research/{cand['variant']['variant_key']}")
        assert response.status_code == 200, response.text
        result = response.json()
    return result


def test_full_run_mock_mode():
    with TestClient(app) as client:
        intake = _complete_intake(client)
        assert intake["requirements"] is not None

        created = client.post("/api/runs", json={"requirements": intake["requirements"]})
        assert created.status_code == 201
        run_id = created.json()["run_id"]

        run = client.get(f"/api/runs/{run_id}").json()
        assert run["status"] == "kandidaten_bereit", run.get("error")
        candidates_result = run["result"]

        # Vor jeder Recherche: alle vorgefilterten Kandidaten im Browsing-Topf,
        # keine Empfehlungen/Ablehnungen — es wurde ja noch nichts recherchiert.
        assert candidates_result["recommendations"] == []
        assert candidates_result["rejected"] == []
        assert len(candidates_result["unresearched"]) >= 3
        assert all(not c["researched"] for c in candidates_result["unresearched"])
        # Provisorischer Score existiert trotzdem (Nutzerpassung/Preis).
        assert all(c["total_score"] > 0 for c in candidates_result["unresearched"])

        # Alle Kandidaten recherchieren (Mock-Modus, kostenlos/deterministisch).
        result = _research_all(client, run_id, candidates_result["unresearched"])

        # 3–5 Empfehlungen, deterministisch sortiert
        recs = result["recommendations"]
        assert 3 <= len(recs) <= 5
        scores = [r["total_score"] for r in recs]
        assert scores == sorted(scores, reverse=True)
        assert all(r["researched"] for r in recs)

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

        # Nach vollständiger Recherche aller Kandidaten bleibt nichts mehr offen
        assert result["unresearched"] == []

        # Vorfilterung ist nachvollziehbar protokolliert
        assert any("BMW" in entry for entry in result["prefilter_log"])


def test_research_unknown_variant_returns_404():
    with TestClient(app) as client:
        intake = _complete_intake(client)
        created = client.post("/api/runs", json={"requirements": intake["requirements"]})
        run_id = created.json()["run_id"]
        client.get(f"/api/runs/{run_id}")  # Kandidatenstufe abwarten (synchron im Mock)
        response = client.post(f"/api/runs/{run_id}/research/gibtsnicht")
        assert response.status_code == 404


def test_run_not_found():
    with TestClient(app) as client:
        assert client.get("/api/runs/gibtsnicht").status_code == 404


def test_listing_check_mock_mode():
    with TestClient(app) as client:
        response = client.post(
            "/api/listing-check",
            json={
                "listing_text": (
                    "VW Golf VII 1.4 TSI DSG, EZ 2015, 68.000 km, Händlerfahrzeug, "
                    "12.500 €, scheckheftgepflegt."
                )
            },
        )
        assert response.status_code == 200, response.text
        result = response.json()

        assert result["listing_facts"]["variant"]["make"] == "VW"
        assert result["listing_facts"]["price"] == 12500
        assert result["listing_facts"]["mileage_km"] == 68000
        assert result["listing_facts"]["first_registration_year"] == 2015
        assert result["listing_facts"]["seller_type"] == "haendler"

        # Das DSG-Problem (production_period 2014–2016, severity 5) betrifft
        # exakt den gemeldeten Erstzulassungsjahrgang 2015.
        assert any("DSG" in issue for issue in result["relevant_known_issues"])

        # Laufleistung/Alter kommen aus den Inseratzahlen selbst, kein Rätselraten.
        assert "Laufleistung" in result["mileage_assessment"]
        assert result["sources"], "Quellen aus dem Dossier müssen durchgereicht werden"

        # Kaufprüfungsmodus: deterministisch aus den Claims abgeleitete
        # Verkäuferfragen, keine KI-Formulierung nötig.
        assert result["seller_questions"], "Verkäuferfragen müssen generiert werden"
        assert any("DSG" in q for q in result["seller_questions"])


def test_listing_check_empty_text_rejected():
    with TestClient(app) as client:
        response = client.post("/api/listing-check", json={"listing_text": "   "})
        assert response.status_code == 400


def test_listing_check_bare_url_rejected():
    """Ein reiner Link darf nie an die Extraktion gehen — sonst erfindet
    die KI Preis/Laufleistung/Baujahr aus der URL-Struktur statt null zu
    melden (live reproduziert: mobile.de-Link -> erfundener Neuwagenpreis)."""
    with TestClient(app) as client:
        response = client.post(
            "/api/listing-check",
            json={
                "listing_text": (
                    "https://suchen.mobile.de/auto-inserat/volkswagen-golf-viii-"
                    "1-5-tsi-ehybrid-style-pano-matrix-led-potsdam/443501826.html"
                )
            },
        )
        assert response.status_code == 400
        assert "Link" in response.json()["detail"]
