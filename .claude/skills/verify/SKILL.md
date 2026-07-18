---
name: verify
description: End-to-End-Verifikation des Modellberaters (FastAPI-Backend + Next.js-Frontend) im Mock-Modus ohne API-Key.
---

# Modellberater verifizieren

## Backend starten (Mock-Modus, SQLite)

```bash
cd backend
rm -f dev.db                                  # frischer Zustand
.venv/bin/uvicorn app.main:app --port 8000    # ohne .venv: python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
curl -s http://localhost:8000/api/health      # {"status":"ok"}
```

Ohne API-Key läuft automatisch der Mock-Modus (Fixture-Kandidaten
und -Dossiers aus `backend/app/llm/fixtures/`), deterministisch und offline.
Achtung: `backend/.env` enthält ggf. einen echten `ANTHROPIC_API_KEY` —
dann läuft der Real-Modus (kostet Geld, Recherche dauert Minuten pro
Variante). Für Mock-Verifikation `MOCK_LLM=true` setzen.

## Kernablauf über die API treiben

1. `POST /api/intake` mit `{"messages": []}` → erste Frage.
2. Wiederholt Nutzerantworten anhängen und posten, bis `complete: true`
   (Mock: 6 Nutzernachrichten) → `requirements` im Response.
3. `POST /api/runs` mit `{"requirements": …}` → `run_id` (Status 201).
4. `GET /api/runs/{run_id}` pollen bis `status == "ergebnis"` (<1 s im Mock).

Erwartung im Mock-Modus (Beispielprofil 18.000 €, Automatik):
Top-Empfehlung Toyota Corolla E210 (evidenzgestützt); VW Golf VII in
`rejected` mit „Kritisches bekanntes Problem: DSG DQ200…“; BMW 320i und
Mazda 3 Schaltung im `prefilter_log`. Zwei identische Runs liefern
identische Ergebnisse (Determinismus).

## Frontend

```bash
cd frontend && npm run build && npm run start   # Port 3000, erwartet Backend auf 8000
```

Flow im Browser: Chat (5 Fragen) → Profilbestätigung → „Recherche starten“
→ Fortschrittsschritte → Ergebniskarten. Headless-Klicktest ist nicht
eingerichtet; per curl mindestens Titel „Modellberater“ und App-Shell prüfen.

## Gotchas

- Server lädt Code nicht neu: nach Engine-Änderungen uvicorn neu starten.
- `dev.db` cacht Dossiers 90 Tage — für frische Recherche-Läufe löschen.
- Tests: `cd backend && .venv/bin/python -m pytest` (nutzen eigenes Temp-SQLite).
