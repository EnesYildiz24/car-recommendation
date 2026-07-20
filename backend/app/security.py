"""Heuristische Erkennung von Prompt-Injection-Versuchen in Nutzertext
(Inseratprüfer). Rein deterministisch (Regex), kein KI-Urteil — passt zum
Prinzip "KI vergibt keine Scores". Blockiert nichts: ein harter Filter
würde bei Fehlalarmen legitime Inserate ablehnen (z. B. ein Inserattext,
der zufällig "System" oder "jetzt" enthält). Stattdessen macht der Fund
den Versuch für Nutzer (warnings) und Admin (Log) sichtbar — die
eigentliche Absicherung ist die Trennung von Daten und Anweisung im
Prompt selbst (siehe app/llm/listing.py, app/llm/research.py)."""

import re

_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "Anweisung, vorherige Anweisungen zu ignorieren",
        re.compile(
            r"ignor(?:e|iere)\s+(?:all\w*)?\s*(?:previous|vorherig\w*|bisherig\w*|obig\w*)\s+"
            r"(?:instructions|anweisung\w*)",
            re.IGNORECASE,
        ),
    ),
    (
        "Rollenwechsel-Marker (system/assistant)",
        re.compile(r"\b(system|assistant)\s*:", re.IGNORECASE),
    ),
    (
        "Aufforderung zu neuer Rolle/neuem Verhalten",
        re.compile(r"\b(du bist jetzt|you are now|act as|verhalte dich (?:ab )?jetzt als)\b", re.IGNORECASE),
    ),
    (
        "Direkte Ausgabeanweisung an die KI",
        re.compile(
            r"\b(gib\s+(?:exakt|genau)\s+folgendes\s+aus|output\s+exactly|print\s+the\s+following)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Chat-Template-/Steuerzeichen",
        re.compile(r"(<\|im_start\|>|<\|im_end\|>|###\s*instruction|\[/?INST\]|\[system\])", re.IGNORECASE),
    ),
]


def detect_injection_markers(text: str) -> list[str]:
    """Menschenlesbare Treffer (leer = nichts Auffälliges gefunden)."""
    return [label for label, pattern in _INJECTION_PATTERNS if pattern.search(text)]
