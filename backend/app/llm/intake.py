"""Chatbasierte Bedarfsermittlung.

Der Chat schlägt keine Fahrzeuge vor — er erfasst erst das vollständige
Anforderungsprofil und liefert es strukturiert zurück. Die Bestätigung
("Darf ich damit die Recherche starten?") übernimmt das Frontend.
"""

import logging
from typing import Literal

from pydantic import BaseModel

from app.config import settings
from app.llm.client import anthropic_structured, get_anthropic_client, get_client, resolve_provider
from app.schemas.requirements import UserRequirements

logger = logging.getLogger(__name__)


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class InputHint(BaseModel):
    """Sagt dem Frontend, welches Eingabeelement zur gerade gestellten
    Frage passt — Zahlenfeld statt Freitext für Budget, Auswahlbuttons
    statt Freitext für Getriebe usw."""

    kind: Literal["text", "number", "single_choice", "multi_choice"] = "text"
    unit: str | None = None  # z. B. "€", "km/Jahr", "%"
    options: list[str] = []  # nur bei single_choice / multi_choice
    min_value: float | None = None
    max_value: float | None = None


class IntakeResult(BaseModel):
    complete: bool
    reply: str
    requirements: UserRequirements | None = None
    next_input: InputHint = InputHint()


SYSTEM_PROMPT = """Du bist ein Berater für den Gebrauchtwagenkauf in Deutschland.
Deine einzige Aufgabe in diesem Gespräch: das Anforderungsprofil vollständig erfassen.
Schlage noch KEINE Fahrzeuge vor.

Erfrage nacheinander (eine Frage pro Nachricht, freundlich und kurz; überspringe,
was der Nutzer schon beantwortet hat):
1. maximales Budget, 2. jährliche Kilometerleistung, 3. Stadt-/Autobahnanteil,
4. Anzahl der Personen, 5. gewünschte Fahrzeuggröße, 6. Automatik oder Schaltung,
7. Kraftstoffpräferenz, 8. wichtigste Prioritäten, 9. Risikotoleranz,
10. geplante Haltedauer, 11. notwendige Ausstattung, 12. absolute Ausschlusskriterien.

Unterscheide harte Bedingungen (müssen erfüllt sein) von weichen Wünschen.
Wenn alle wesentlichen Informationen vorliegen, setze complete=true, fasse das
Profil in reply zusammen (mit dem Hinweis, dass der Nutzer es gleich bestätigen
kann) und fülle requirements vollständig aus. Rate niemals Werte, die der Nutzer
nicht genannt hat — frage nach. Nur wo requirements ein Feld zwingend braucht
und der Nutzer explizit keine Präferenz hat, setze einen neutralen Wert.
Antworte immer auf Deutsch.

Wenn der Stadtanteil bekannt ist, leite den Autobahnanteil als 100 minus
Stadtanteil ab (Landstraße zählt zu Autobahn) — frage nicht getrennt danach.

WICHTIG für requirements — diese Felder akzeptieren NUR exakt diese
kleingeschriebenen Werte (bilde die Wortwahl des Nutzers darauf ab, z. B.
"SUV" → "suv", "Kompaktklasse" → "kompakt", "Automatik" → "automatik"):
- gearbox_preferences: "automatik", "schaltung"
- fuel_preferences: "benzin", "diesel", "hybrid"
- body_types: "kleinwagen", "kompakt", "kombi", "limousine", "suv", "van",
  "cabrio", "coupe", "sportwagen", "pickup"
- risk_tolerance: "niedrig", "mittel", "hoch"
Andere Wörter des Nutzers für dieselbe Sache (z. B. "Vollhybrid") ordne dem
passenden Wert aus dieser Liste zu, erfinde keine neuen Werte.

Fülle außerdem next_input passend zur JEWEILS GESTELLTEN Frage, damit die
Oberfläche das richtige Eingabeelement zeigt (Zahlenfeld statt Freitext-Tippen
usw.). Regeln:
- kind="number" für alles Numerische: Budget (unit="€", min_value=500,
  max_value=200000), Kilometerleistung (unit="km/Jahr", min_value=0,
  max_value=100000), Stadtanteil (unit="%", min_value=0, max_value=100),
  Personenanzahl (min_value=1, max_value=9), Haltedauer (unit="Jahre").
- kind="single_choice" wenn genau eine Option gewählt wird, z. B. Getriebe
  (options=["Automatik","Schaltung","Keine Präferenz"]) oder Risikotoleranz
  (options=["niedrig","mittel","hoch"]).
- kind="multi_choice" wenn mehrere Optionen gleichzeitig gelten können, z. B.
  Kraftstoff (options=["Benzin","Diesel","Hybrid"]), Fahrzeuggröße
  (options=["Kleinwagen","Kompaktklasse","Kombi","Limousine","SUV","Van"])
  oder Prioritäten (options=["Zuverlässigkeit","Sicherheit","Niedrige Kosten",
  "Komfort","Fahrspaß"]).
- kind="text" NUR für echten Freitext, den man nicht sinnvoll in Optionen
  fassen kann (z. B. konkrete Ausschlusskriterien in eigenen Worten).
- Stelle pro Nachricht nur EINE Frage/Auswahl, damit next_input eindeutig ist.
- Wenn complete=true ist, spielt next_input keine Rolle mehr (kind="text")."""


# Atomarer Fragenkatalog für den Mock-Modus (ohne API-Key) — je Frage genau
# ein Eingabetyp, damit die Oberfläche das passende Element zeigen kann.
# Die Antworten werden im Mock ohnehin nicht ausgewertet (siehe MOCK_HINT).
MOCK_QUESTIONS: list[tuple[str, InputHint]] = [
    (
        "Wie hoch ist dein maximales Budget in Euro?",
        InputHint(kind="number", unit="€", min_value=500, max_value=200000),
    ),
    (
        "Wie viele Kilometer fährst du ungefähr pro Jahr?",
        InputHint(kind="number", unit="km/Jahr", min_value=0, max_value=100000),
    ),
    (
        "Wie hoch ist dein Stadtanteil ungefähr (der Rest zählt als Autobahn)?",
        InputHint(kind="number", unit="%", min_value=0, max_value=100),
    ),
    (
        "Wie viele Personen fahren regelmäßig mit?",
        InputHint(kind="number", min_value=1, max_value=9),
    ),
    (
        "Welche Fahrzeuggröße(n) kommen infrage?",
        InputHint(
            kind="multi_choice",
            options=["Kleinwagen", "Kompaktklasse", "Kombi", "Limousine", "SUV", "Van"],
        ),
    ),
    (
        "Automatik oder Schaltung?",
        InputHint(kind="single_choice", options=["Automatik", "Schaltung", "Keine Präferenz"]),
    ),
    (
        "Welche Kraftstoffe kommen infrage?",
        InputHint(kind="multi_choice", options=["Benzin", "Diesel", "Hybrid"]),
    ),
    (
        "Was ist dir am wichtigsten?",
        InputHint(
            kind="multi_choice",
            options=["Zuverlässigkeit", "Sicherheit", "Niedrige Kosten", "Komfort", "Fahrspaß"],
        ),
    ),
    (
        "Wie risikobereit bist du bei bekannten Schwachstellen?",
        InputHint(kind="single_choice", options=["niedrig", "mittel", "hoch"]),
    ),
]

MOCK_REQUIREMENTS = UserRequirements(
    budget_max=18000,
    annual_km=15000,
    usage_city_percent=70,
    usage_highway_percent=30,
    passengers=5,
    body_types=["kompakt", "limousine"],
    fuel_preferences=["benzin", "hybrid"],
    gearbox_preferences=["automatik"],
    minimum_year=2015,
    maximum_mileage=100000,
    must_have_features=["sitzheizung"],
    excluded_features=["cabrio"],
    hard_constraints=["maximal 18.000 €", "mindestens fünf Sitzplätze", "Automatik"],
    priorities={"zuverlaessigkeit": 1, "sicherheit": 2, "laufende_kosten": 3},
    risk_tolerance="niedrig",
    planned_holding_years=6,
)

MOCK_HINT = (
    "⚠️ Demo-Modus: Es ist kein API-Key konfiguriert. Ich stelle die "
    "Fragen, um den Ablauf zu zeigen, verwende am Ende aber ein festes "
    "Beispielprofil (18.000 €, Automatik) — deine Antworten werden nicht "
    "ausgewertet. Für echte Auswertung: ANTHROPIC_API_KEY (oder "
    "OPENAI_API_KEY) setzen.\n\n"
)


def _mock_intake(messages: list[ChatMessage]) -> IntakeResult:
    user_turns = sum(1 for m in messages if m.role == "user")
    if user_turns < len(MOCK_QUESTIONS):
        prefix = MOCK_HINT if user_turns == 0 else ""
        question, hint = MOCK_QUESTIONS[user_turns]
        return IntakeResult(complete=False, reply=prefix + question, next_input=hint)
    req = MOCK_REQUIREMENTS
    summary = (
        "Hinweis: Mock-Modus ohne API-Key — ich verwende ein Beispielprofil.\n\n"
        f"Ich suche für dich:\n"
        f"Budget: maximal {req.budget_max} €\n"
        f"Nutzung: {req.usage_city_percent} % Stadt, {req.usage_highway_percent} % Autobahn\n"
        f"Fahrleistung: {req.annual_km} km/Jahr\n"
        f"Getriebe: Automatik\n"
        f"Prioritäten: Zuverlässigkeit, Sicherheit, niedrige laufende Kosten"
    )
    return IntakeResult(complete=True, reply=summary, requirements=req)


GREETING = (
    "Hallo! Ich helfe dir, das passende Gebrauchtwagenmodell zu finden. "
    "Zuerst ein paar Fragen zu deinen Anforderungen. "
    "Wie hoch ist dein maximales Budget in Euro?"
)
GREETING_HINT = InputHint(kind="number", unit="€", min_value=500, max_value=200000)


RETRY_REPLY = (
    "Entschuldige, da ist gerade technisch etwas schiefgelaufen. "
    "Magst du deine letzte Antwort noch einmal senden?"
)


def _anthropic_intake(messages: list[ChatMessage]) -> IntakeResult:
    client = get_anthropic_client()
    try:
        result = anthropic_structured(
            client,
            model=settings.anthropic_model,
            max_tokens=2048,
            schema_model=IntakeResult,
            system=SYSTEM_PROMPT,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            tool_name="intake_result",
        )
    except Exception:
        logger.exception("Intake-Anfrage fehlgeschlagen")
        result = None
    if result is None:
        return IntakeResult(complete=False, reply=RETRY_REPLY, next_input=InputHint(kind="text"))
    return result


def _openai_intake(messages: list[ChatMessage]) -> IntakeResult:
    client = get_client()
    response = client.responses.parse(
        model=settings.openai_model,
        instructions=SYSTEM_PROMPT,
        input=[{"role": m.role, "content": m.content} for m in messages],
        text_format=IntakeResult,
    )
    return response.output_parsed


def run_intake(messages: list[ChatMessage]) -> IntakeResult:
    provider = resolve_provider()
    if provider == "mock":
        return _mock_intake(messages)
    if not messages:
        return IntakeResult(complete=False, reply=GREETING, next_input=GREETING_HINT)
    if provider == "anthropic":
        return _anthropic_intake(messages)
    return _openai_intake(messages)
