from pydantic import BaseModel

from app.schemas.vehicle import VehicleVariant


class SubScores(BaseModel):
    nutzerpassung: float
    zuverlaessigkeit: float
    sicherheit: float
    laufende_kosten: float
    alltagstauglichkeit: float
    preispassung: float
    # Nur relevant, wenn der Nutzer diese Priorität explizit setzt (Basis-
    # gewicht 0) — reine Leistung (power_kw), kein Auspuffklang o. Ä.,
    # dafür gibt es keine Datenquelle.
    fahrspass: float


class EvidenceBreakdown(BaseModel):
    quellenqualitaet: float
    variantenuebereinstimmung: float
    unabhaengige_bestaetigung: float
    abdeckung: float
    aktualitaet: float
    total: float
    # evidenzgestuetzt | vorlaeufig | unzureichend
    status: str


class SourceRef(BaseModel):
    name: str
    url: str
    tier: str


class ScoredCandidate(BaseModel):
    variant: VehicleVariant
    image_urls: list[str] = []
    total_score: float
    base_score: float
    risk_penalty: float
    subscores: SubScores
    evidence: EvidenceBreakdown
    strengths: list[str] = []
    risks: list[str] = []
    avoid: list[str] = []  # zu vermeidende Motor-/Baujahrkombinationen
    fit_explanation: str = ""
    missing_evidence: list[str] = []
    contradictions: list[str] = []
    sources: list[SourceRef] = []
    search_links: list[str] = []
    check_points: list[str] = []  # Prüfpunkte für die Besichtigung
    excluded: bool = False
    exclusion_reasons: list[str] = []
    # False = nur Nutzerpassung/Preis bekannt, Recherche steht noch aus
    # (kostet erst beim Klick auf "Details recherchieren").
    researched: bool = False


class RunResult(BaseModel):
    recommendations: list[ScoredCandidate]
    rejected: list[ScoredCandidate]
    # Vorgefilterte Kandidaten, für die noch keine Recherche angestoßen wurde.
    unresearched: list[ScoredCandidate] = []
    prefilter_log: list[str] = []
    policy_version: str
