from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel

POLICY_DIR = Path(__file__).parent.parent / "policies"


class ReliabilityRules(BaseModel):
    baseline: float
    strength_bonus: float
    strength_bonus_cap: float


class AlltagRules(BaseModel):
    baseline: float
    strength_bonus: float
    strength_bonus_cap: float
    issue_penalty_per_severity: float


class KostenRules(BaseModel):
    baseline: float
    strength_bonus: float
    verbrauch_ideal: float
    verbrauch_penalty_per_liter: float
    verbrauch_weight: float
    repair_cost_penalty_divisor: float
    repair_cost_penalty_cap: float


class RiskPenaltyRules(BaseModel):
    min_severity: int
    min_variant_match: int
    factor: float


class HardGateRules(BaseModel):
    min_identification_confidence: int
    critical_issue_severity: int
    critical_issue_min_variant_match: int
    critical_issue_max_tier: str
    budget_tolerance: float
    require_safety_evidence: bool


class RecencyRules(BaseModel):
    full_score_months: int
    zero_score_months: int


class ResultRules(BaseModel):
    max_recommendations: int
    min_rejected_shown: int


class ScoringPolicy(BaseModel):
    version: str
    weights: dict[str, float]
    priority_boost: dict[str, float] = {}
    frequency_factors: dict[str, float]
    source_tier_factors: dict[str, float]
    source_tier_quality: dict[str, float]
    reliability: ReliabilityRules
    alltag: AlltagRules
    kosten: KostenRules
    risk_penalty: RiskPenaltyRules
    hard_gates: HardGateRules
    evidence_weights: dict[str, float]
    evidence_status: dict[str, float]
    recency: RecencyRules
    results: ResultRules


@lru_cache
def load_policy(name: str = "scoring_v1") -> ScoringPolicy:
    with open(POLICY_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return ScoringPolicy.model_validate(yaml.safe_load(f))
