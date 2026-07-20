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
  is_saved: boolean;
}

export interface SavedRunView {
  id: string;
  run_id: string;
  label: string | null;
  saved_at: string;
  run_status: string;
  run_created_at: string;
  requirements_summary: string;
  recommendations_count: number;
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

// FastAPI liefert Fehler entweder als {"detail": "text"} (die meisten
// Endpunkte) oder als {"detail": {"reason": "...", "message"?: "..."}}
// (die drei Auth-Gate-Stufen, siehe app/auth/dependencies.py) — reason
// lässt den Aufrufer gezielt reagieren (z. B. auf /login umleiten), statt
// deutschen Text zu parsen.
export class ApiError extends Error {
  status: number;
  reason?: string;

  constructor(status: number, message: string, reason?: string) {
    super(message);
    this.status = status;
    this.reason = reason;
  }
}

async function toApiError(res: Response): Promise<ApiError> {
  const body = await res.json().catch(() => null);
  const detail = body?.detail;
  if (typeof detail === "string") return new ApiError(res.status, detail);
  if (detail && typeof detail === "object") {
    return new ApiError(res.status, detail.message ?? `API-Fehler ${res.status}`, detail.reason);
  }
  return new ApiError(res.status, `API-Fehler ${res.status}`);
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", "X-Imba-CSRF": "1" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  return res.json();
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { credentials: "include", cache: "no-store" });
  if (!res.ok) throw await toApiError(res);
  return res.json();
}

async function del<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "DELETE",
    credentials: "include",
    headers: { "X-Imba-CSRF": "1" },
  });
  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  return res.json();
}

export function createRun(requirements: Record<string, unknown>): Promise<{ run_id: string }> {
  return post("/api/runs", { requirements });
}

export function getRun(runId: string): Promise<RunStatus> {
  return get(`/api/runs/${runId}`);
}

export function researchVariant(runId: string, variantKey: string): Promise<RunResult> {
  return post(`/api/runs/${runId}/research/${encodeURIComponent(variantKey)}`, {});
}

export function checkListing(listingText: string): Promise<ListingCheckResult> {
  return post("/api/listing-check", { listing_text: listingText });
}

export function saveRun(runId: string, label?: string): Promise<{ is_saved: boolean }> {
  return post(`/api/runs/${runId}/save`, { label: label ?? null });
}

export function unsaveRun(runId: string): Promise<{ is_saved: boolean }> {
  return del(`/api/runs/${runId}/save`);
}

export function listSavedRuns(): Promise<SavedRunView[]> {
  return get("/api/saved-runs");
}
