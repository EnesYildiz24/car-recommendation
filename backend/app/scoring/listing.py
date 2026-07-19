"""Deterministischer Abgleich eines Inserats gegen ein recherchiertes
Dossier — kein KI-Scoring, nur Python-Regeln, wie beim Modellberater."""

import re

from app.schemas.evidence import EvidenceClaim


def parse_production_period(period: str) -> tuple[int, int] | None:
    """"2014–2016" -> (2014, 2016); "2015" -> (2015, 2015); nicht
    parsebar -> None (dann lieber anzeigen als fälschlich verstecken)."""
    years = re.findall(r"\d{4}", period)
    if not years:
        return None
    if len(years) == 1:
        return int(years[0]), int(years[0])
    return int(years[0]), int(years[1])


def relevant_claims(claims: list[EvidenceClaim], year: int | None) -> list[EvidenceClaim]:
    """Filtert Claims auf das gemeldete Erstzulassungsjahr des Inserats.
    Claims ohne production_period (gilt für die ganze Variante) oder mit
    nicht parsebarem Zeitraum bleiben sicherheitshalber drin."""
    if year is None:
        return claims
    relevant = []
    for c in claims:
        if not c.production_period:
            relevant.append(c)
            continue
        parsed = parse_production_period(c.production_period)
        if parsed is None or parsed[0] <= year <= parsed[1]:
            relevant.append(c)
    return relevant


def seller_questions(recalls: list[EvidenceClaim], issues: list[EvidenceClaim]) -> list[str]:
    """Kaufprüfungsmodus (Schritt 6): aus den baujahr-gefilterten Rückrufen
    und bekannten Problemen abgeleitete, konkrete Fragen an den Verkäufer —
    deterministisch aus den vorhandenen Claims, keine KI-Formulierung."""
    questions = []
    for r in sorted(recalls, key=lambda c: -c.severity):
        questions.append(f"Ist der Rückruf „{r.claim}“ behoben? Bitte Nachweis (Stempel/Rechnung) zeigen.")
    for i in sorted(issues, key=lambda c: -c.severity):
        if i.severity >= 3:
            questions.append(f"Gab es bei diesem Fahrzeug schon Probleme mit: „{i.claim}“? Werkstattrechnungen vorhanden?")
    questions.append("Liegt eine lückenlose Servicehistorie (Scheckheft/Rechnungen) vor?")
    questions.append("Gab es einen Unfallschaden? Falls ja: Gutachten oder Reparaturrechnungen vorhanden?")
    return questions[:8]


def mileage_assessment(
    mileage_km: int | None, first_registration_year: int | None, today_year: int, today_month: int
) -> str:
    """Grobe Einordnung anhand der Zahlen aus dem Inserat selbst (keine
    externen Schätzungen) gegen einen typischen deutschen Schnitt von
    15.000 km/Jahr — reine Orientierung, keine Bewertung des Fahrzeugs."""
    if mileage_km is None or first_registration_year is None:
        return "Laufleistung oder Erstzulassung nicht aus dem Inserat erkennbar."

    age_years = max(0.5, (today_year - first_registration_year) + (today_month - 6) / 12)
    expected = age_years * 15000
    ratio = mileage_km / expected if expected > 0 else 1.0

    typical = f"~{int(round(expected, -2)):,} km wären für {age_years:.0f} Jahre bei 15.000 km/Jahr üblich.".replace(",", ".")
    if ratio > 1.3:
        return f"Überdurchschnittliche Laufleistung für das Alter. {typical}"
    if ratio < 0.7:
        return f"Unterdurchschnittliche Laufleistung für das Alter — bei sehr niedrigen Werten Tachostand/Historie besonders prüfen. {typical}"
    return f"Laufleistung im üblichen Rahmen für das Alter. {typical}"
