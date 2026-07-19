const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface VehicleVariant {
  make: string;
  model: string;
  generation: string;
  body_type: string;
  engine_name: string;
  gearbox: string;
  fuel_type: string;
  power_kw: number | null;
  production_start: number;
  production_end: number | null;
  variant_key: string;
  identification_confidence: number;
}

export interface SubScores {
  nutzerpassung: number;
  zuverlaessigkeit: number;
  sicherheit: number;
  laufende_kosten: number;
  alltagstauglichkeit: number;
  preispassung: number;
  fahrspass: number;
}

export interface EvidenceBreakdown {
  quellenqualitaet: number;
  variantenuebereinstimmung: number;
  unabhaengige_bestaetigung: number;
  abdeckung: number;
  aktualitaet: number;
  total: number;
  status: string;
}

export interface SourceRef {
  name: string;
  url: string;
  tier: string;
}

export interface ScoredCandidate {
  variant: VehicleVariant;
  image_urls: string[];
  total_score: number;
  base_score: number;
  risk_penalty: number;
  subscores: SubScores;
  evidence: EvidenceBreakdown;
  strengths: string[];
  risks: string[];
  avoid: string[];
  fit_explanation: string;
  missing_evidence: string[];
  contradictions: string[];
  sources: SourceRef[];
  search_links: string[];
  check_points: string[];
  excluded: boolean;
  exclusion_reasons: string[];
  researched: boolean;
}

export interface RunResult {
  recommendations: ScoredCandidate[];
  rejected: ScoredCandidate[];
  unresearched: ScoredCandidate[];
  prefilter_log: string[];
  policy_version: string;
}

export interface RunStatus {
  run_id: string;
  status: string;
  error: string | null;
  result: RunResult | null;
}

export interface ListingFacts {
  variant: VehicleVariant;
  price: number | null;
  mileage_km: number | null;
  first_registration_year: number | null;
  seller_type: string;
  extraction_notes: string[];
}

export interface ListingCheckResult {
  listing_facts: ListingFacts;
  mileage_assessment: string;
  evidence: EvidenceBreakdown;
  strengths: string[];
  relevant_known_issues: string[];
  relevant_recalls: string[];
  avoid: string[];
  check_points: string[];
  seller_questions: string[];
  missing_evidence: string[];
  contradictions: string[];
  sources: SourceRef[];
  warnings: string[];
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    // FastAPI liefert Fehlertexte als {"detail": "..."} — die sind für den
    // Nutzer oft handlungsrelevant (z. B. "nur ein Link erkannt"), nicht
    // nur ein Statuscode.
    const detail = await res
      .json()
      .then((d) => (typeof d?.detail === "string" ? d.detail : null))
      .catch(() => null);
    throw new Error(detail ?? `API-Fehler ${res.status}`);
  }
  return res.json();
}

export function createRun(requirements: Record<string, unknown>): Promise<{ run_id: string }> {
  return post("/api/runs", { requirements });
}

export async function getRun(runId: string): Promise<RunStatus> {
  const res = await fetch(`${API_BASE}/api/runs/${runId}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API-Fehler ${res.status}`);
  return res.json();
}

export function researchVariant(runId: string, variantKey: string): Promise<RunResult> {
  return post(`/api/runs/${runId}/research/${encodeURIComponent(variantKey)}`, {});
}

export function checkListing(listingText: string): Promise<ListingCheckResult> {
  return post("/api/listing-check", { listing_text: listingText });
}
