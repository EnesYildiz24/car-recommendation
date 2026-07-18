const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface InputHint {
  kind: "text" | "number" | "single_choice" | "multi_choice";
  unit: string | null;
  options: string[];
  min_value: number | null;
  max_value: number | null;
}

export interface IntakeResult {
  complete: boolean;
  reply: string;
  requirements: Record<string, unknown> | null;
  next_input: InputHint;
}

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
}

export interface SubScores {
  nutzerpassung: number;
  zuverlaessigkeit: number;
  sicherheit: number;
  laufende_kosten: number;
  alltagstauglichkeit: number;
  preispassung: number;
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
}

export interface RunResult {
  recommendations: ScoredCandidate[];
  rejected: ScoredCandidate[];
  prefilter_log: string[];
  policy_version: string;
}

export interface RunStatus {
  run_id: string;
  status: string;
  error: string | null;
  result: RunResult | null;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`API-Fehler ${res.status}`);
  return res.json();
}

export function intake(messages: ChatMessage[]): Promise<IntakeResult> {
  return post("/api/intake", { messages });
}

export function createRun(requirements: Record<string, unknown>): Promise<{ run_id: string }> {
  return post("/api/runs", { requirements });
}

export async function getRun(runId: string): Promise<RunStatus> {
  const res = await fetch(`${API_BASE}/api/runs/${runId}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API-Fehler ${res.status}`);
  return res.json();
}
