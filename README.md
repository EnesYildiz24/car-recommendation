# Modellberater — Gebrauchtwagen-Empfehlung (Schritt 1: MVP)

Chatbasierter Modellberater für den deutschen Gebrauchtwagenmarkt. Der Nutzer
beschreibt sein Wunschauto und erhält 3–5 konkrete Modell-, Motor- und
Baujahrvarianten — mit Quellen, Risiken, deterministischem Score und
separatem Evidence Score.

Noch **nicht** enthalten (spätere Schritte): mobile.de-Anbindung, Bewertung
konkreter Inserate, VIN-Abfrage, Marktpreisbewertung.

## Architektur

```text
Chat (Bedarfsermittlung)
  → strukturiertes Anforderungsprofil (Pydantic)
  → Kandidaten erzeugen (LLM, ~15 Varianten, ohne Scores)
  → deterministische Vorfilterung (Budget, Getriebe, Sitze, Baujahre, Duplikate)
  → Research-Pipeline pro Variante (OpenAI Responses API + Web Search)
  → Fahrzeugdossiers mit EvidenceClaims (gecacht, 90 Tage)
  → deterministische Scoring-Engine (Python + YAML-Policy)
  → Top 3–5 Empfehlungen + abgelehnte Kandidaten mit Begründung
```

Kernprinzipien:

- **Die KI vergibt keine Scores.** Sie liefert strukturierte Fakten
  (`EvidenceClaim` mit Quelle, Quellenstufe A–D, Varianten-Übereinstimmung,
  Häufigkeit). Jeder Score wird deterministisch in Python berechnet
  ([backend/app/scoring/engine.py](backend/app/scoring/engine.py)), Gewichte in
  [backend/app/policies/scoring_v1.yaml](backend/app/policies/scoring_v1.yaml).
- **Evidence Score getrennt vom Fahrzeugscore.** Er steuert nur den Status
  (≥75 evidenzgestützt, 50–74 vorläufig, <50 unzureichend — dann keine
  Top-Empfehlung).
- **Hard Gates:** verletzte Nutzeranforderungen, unsichere Variantenidentifikation,
  kritische Probleme mit exakter Variantenübereinstimmung (nur Quellenstufe A–C —
  Foren allein schließen nie aus), fehlende Sicherheitsdaten, Budget.
- **Nachvollziehbarkeit:** Jeder Run speichert Anforderungen, Kandidaten,
  Vorfilter-Log, Dossier-Referenzen, Policy-Version und Ergebnis in der DB.

## Entwicklung starten

Backend (Python ≥3.12):

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn app.main:app --reload          # http://localhost:8000
```

Frontend (Node ≥20):

```bash
cd frontend
npm install
npm run dev                                       # http://localhost:3000
```

## LLM-Provider

Der Provider wird automatisch gewählt (`LLM_PROVIDER=auto`):

| Konfiguration | Verhalten |
| --- | --- |
| `ANTHROPIC_API_KEY` gesetzt | **Claude** (`claude-opus-4-8`): Intake und Kandidaten über Structured Outputs, Recherche zweistufig — Websuche (`web_search`-Tool), dann strukturierte Claim-Extraktion |
| `OPENAI_API_KEY` gesetzt | OpenAI Responses API mit Web Search |
| kein Key (oder `MOCK_LLM=true`) | **Mock-Modus** mit Fixture-Daten (Beispielprofil 18.000 €, Automatik) — kompletter Ablauf offline ausprobierbar |

Konfiguration in `backend/.env` (Vorlage: [backend/.env.example](backend/.env.example)).
Hinweis: Ein echter Recherche-Lauf dauert pro Variante mehrere Minuten und
kostet Websuchen + Tokens; Dossiers werden deshalb 90 Tage gecacht.

## Docker (kompletter Stack inkl. Monitoring)

```bash
docker compose up -d --build
```

| Dienst | URL | Zweck |
| --- | --- | --- |
| Frontend | http://localhost:3000 | App |
| Backend | http://localhost:8000 | API (`/api/health`, `/docs`) |
| Grafana | http://localhost:3001 | Log-Monitoring (ohne Login, nur Dev) |
| Loki | http://localhost:3100 | Log-Speicher (API) |

Grafana Alloy sammelt die stdout-Logs aller Container über den Docker-Socket
und schreibt sie nach Loki. In Grafana ist die Loki-Datenquelle vorkonfiguriert
und das Dashboard **„Modellberater — Container-Logs“** provisioniert
(Logvolumen pro Service, Backend-Logs, Fehler/Warnungen). Ad-hoc-Abfragen:
Grafana → Explore, z. B. `{service="backend"}`.

Konfiguration liegt unter [monitoring/](monitoring/): Alloy-Pipeline,
Grafana-Provisioning (Datenquelle + Dashboard). Achtung: Der Grafana-Zugang
ist anonym mit Admin-Rolle — nur für lokale Entwicklung gedacht.

## Tests

```bash
cd backend && .venv/bin/python -m pytest
```

Abgedeckt: Determinismus (gleiche Eingaben ⇒ gleicher Score), alle Hard Gates,
die Foren-Regel (Stufe-D-Quellen allein schließen nie aus, bleiben aber als
Risiko sichtbar), Evidence-Statusgrenzen, Sperre schwacher Evidence für
Top-Empfehlungen, Vorfilterung und der komplette API-Durchlauf im Mock-Modus
(erkennt u. a. die kritische Problemvariante VW Golf VII 1.4 TSI DSG DQ200).

## Wichtige Verzeichnisse

| Pfad | Inhalt |
| --- | --- |
| `backend/app/schemas/` | UserRequirements, VehicleVariant, EvidenceClaim, VehicleDossier |
| `backend/app/scoring/` | deterministische Engine + Evidence Score |
| `backend/app/policies/` | Scoring-Regeln als versioniertes YAML |
| `backend/app/llm/` | Intake-Chat, Kandidatengenerierung, Research-Pipeline, Mock-Fixtures |
| `backend/app/orchestrator.py` | Run-Statusmodell: profil → kandidaten → recherche → scoring → ergebnis |
| `frontend/app/` | Chat, Profilbestätigung, Fortschritt, Ergebniskarten |

## Roadmap

1. **Modellberater-MVP** (dieser Stand)
2. Inseratprüfer (Listing Score für konkrete Angebote)
3. VIN/HSN/TSN-Verifikation
4. Automatische Marktsuche (mobile.de u. a.)
5. Kontrollierte Optimierungsrunde bei zu wenigen Treffern
6. Kaufprüfungsmodus (Checklisten, Verkäuferfragen)
7. Produktionsreife (Konten, Monitoring, Evals, Prompt-Injection-Schutz)
