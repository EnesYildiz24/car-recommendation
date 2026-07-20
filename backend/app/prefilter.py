"""Grobe Vorfilterung vor der aufwendigen Recherche.

Entfernt Kandidaten, die offensichtlich nicht passen, damit nur noch
~6–10 Varianten gründlich recherchiert werden müssen.
"""

from app.schemas.requirements import UserRequirements
from app.schemas.vehicle import CandidateVariant
from app.scoring.policy import ScoringPolicy


def prefilter(
    req: UserRequirements, candidates: list[CandidateVariant], policy: ScoringPolicy
) -> tuple[list[CandidateVariant], list[str]]:
    kept: list[CandidateVariant] = []
    log: list[str] = []
    seen_keys: set[str] = set()
    preferred_brands_lower = {b.strip().lower() for b in req.preferred_brands if b.strip()}

    for cand in candidates:
        v = cand.variant
        reason = None
        if v.variant_key in seen_keys:
            reason = "Doppelte oder nahezu identische Variante"
        elif preferred_brands_lower and v.make.strip().lower() not in preferred_brands_lower:
            reason = f"Marke nicht in Auswahl ({v.make})"
        elif req.body_types and v.body_type not in req.body_types:
            reason = f"Fahrzeugklasse ungeeignet ({v.body_type})"
        elif req.gearbox_preferences and v.gearbox not in req.gearbox_preferences:
            reason = f"Falsches Getriebe ({v.gearbox_label})"
        elif cand.seats is not None and cand.seats < req.passengers_min:
            reason = f"Zu wenige Sitzplätze ({cand.seats})"
        elif req.passengers_max is not None and cand.seats is not None and cand.seats > req.passengers_max:
            reason = f"Mehr Sitzplätze als gewünscht ({cand.seats} statt max. {req.passengers_max})"
        elif req.minimum_year and v.production_end and v.production_end < req.minimum_year:
            reason = f"Baujahre außerhalb der Vorgabe (bis {v.production_end})"
        elif (
            cand.typical_price_min
            and cand.typical_price_min > req.budget_max * policy.hard_gates.budget_tolerance
        ):
            reason = f"Typischer Gebrauchtpreis deutlich über Budget (ab {cand.typical_price_min} €)"

        if reason:
            log.append(f"{v.display_name} — {reason}")
        else:
            kept.append(cand)
            seen_keys.add(v.variant_key)

    return kept, log
