"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import RequirementsForm from "@/components/RequirementsForm";
import ResultCard from "@/components/ResultCard";
import { RunResult, createRun, getRun, researchVariant, saveRun, unsaveRun } from "@/lib/api";

const STORAGE_KEY = "modellberater-state-v3";
// Nach 7 Tagen ohne Aktivität gilt eine gespeicherte Sitzung als veraltet
// und wird beim nächsten Laden verworfen statt wiederhergestellt.
const SESSION_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;

type Phase = "form" | "confirm" | "loading" | "browse" | "error";

interface PersistedState {
  phase: Phase;
  requirements: Record<string, unknown> | null;
  baselineRequirements: Record<string, unknown> | null;
  runId: string | null;
  runStatus: string;
  result: RunResult | null;
  error: string;
  isSaved: boolean;
  lastActivity: number;
}

function loadPersisted(): PersistedState | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const saved = JSON.parse(raw) as PersistedState;
    if (!saved.lastActivity || Date.now() - saved.lastActivity > SESSION_MAX_AGE_MS) {
      window.localStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return saved;
  } catch {
    return null;
  }
}

function savePersisted(state: Omit<PersistedState, "lastActivity">) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...state, lastActivity: Date.now() }));
}

function clearPersisted() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(STORAGE_KEY);
}

// Zeigt einen Hinweis, wenn eine Anfrage ungewöhnlich lange braucht — sonst
// wirkt eine Anfrage, die 8+ Sekunden dauert, wie ein eingefrorenes UI.
function useSlowHint(active: boolean, delayMs = 6000): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!active) {
      setSlow(false);
      return;
    }
    const t = setTimeout(() => setSlow(true), delayMs);
    return () => clearTimeout(t);
  }, [active, delayMs]);
  return slow;
}

// Deckt sich mit den harten Ausschlusskriterien in Backend (prefilter.py +
// scoring/engine.py apply_hard_gates) — alles andere (Kraftstoff, Muss-
// Ausstattung, Prioritäten, Risikotoleranz ...) ist weich und läuft bei
// "Anforderungen anpassen" ohne Extra-Bestätigung durch.
const HARD_CONSTRAINT_KEYS = [
  "budget_max",
  "passengers_min",
  "passengers_max",
  "gearbox_preferences",
  "minimum_year",
  "body_types",
  "preferred_brands",
] as const;

function valuesEqual(a: unknown, b: unknown): boolean {
  if (Array.isArray(a) || Array.isArray(b)) {
    const as = (Array.isArray(a) ? a : []).map(String).sort();
    const bs = (Array.isArray(b) ? b : []).map(String).sort();
    return as.length === bs.length && as.every((v, i) => v === bs[i]);
  }
  return (a ?? null) === (b ?? null);
}

function hardConstraintChanges(
  baseline: Record<string, unknown> | null,
  next: Record<string, unknown>
): { key: string; from: unknown; to: unknown }[] {
  if (!baseline) return [];
  return HARD_CONSTRAINT_KEYS.filter((key) => !valuesEqual(baseline[key], next[key])).map((key) => ({
    key,
    from: baseline[key],
    to: next[key],
  }));
}

const REQUIREMENT_LABELS: Record<string, string> = {
  budget_max: "Maximales Budget (€)",
  annual_km: "Fahrleistung (km/Jahr)",
  usage_city_percent: "Stadtanteil (%)",
  usage_highway_percent: "Autobahnanteil (%)",
  passengers_min: "Personen (mindestens)",
  passengers_max: "Personen (maximal)",
  body_types: "Karosserieformen",
  preferred_brands: "Automarken",
  fuel_preferences: "Kraftstoff",
  gearbox_preferences: "Getriebe",
  minimum_year: "Mindestbaujahr",
  maximum_mileage: "Maximale Laufleistung (km)",
  must_have_features: "Muss-Ausstattung",
  excluded_features: "Ausgeschlossen",
  risk_tolerance: "Risikotoleranz",
  planned_holding_years: "Geplante Haltedauer (Jahre)",
};

function HomeInner() {
  const searchParams = useSearchParams();
  const [phase, setPhase] = useState<Phase>("form");
  const [requirements, setRequirements] = useState<Record<string, unknown> | null>(null);
  const [baselineRequirements, setBaselineRequirements] = useState<Record<string, unknown> | null>(null);
  const [hardChangeConfirmed, setHardChangeConfirmed] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const [runStatus, setRunStatus] = useState<string>("");
  const [result, setResult] = useState<RunResult | null>(null);
  const [error, setError] = useState<string>("");
  const [isSaved, setIsSaved] = useState(false);
  const [savingToggle, setSavingToggle] = useState(false);
  const [researchingKey, setResearchingKey] = useState<string | null>(null);
  const [researchError, setResearchError] = useState<string>("");
  const [loaded, setLoaded] = useState(false);
  const started = useRef(false);
  const slowLoading = useSlowHint(phase === "loading", 20000);

  function pollRun(id: string) {
    const poll = setInterval(async () => {
      try {
        const run = await getRun(id);
        setRunStatus(run.status);
        if (run.status === "kandidaten_bereit" && run.result) {
          clearInterval(poll);
          setResult(run.result);
          setIsSaved(run.is_saved);
          setPhase("browse");
        } else if (run.status === "fehler") {
          clearInterval(poll);
          setError(run.error ?? "Unbekannter Fehler");
          setPhase("error");
        }
      } catch {
        clearInterval(poll);
        setError("Verbindung zum Run verloren.");
        setPhase("error");
      }
    }, 1500);
  }

  async function handleToggleSave() {
    if (!runId) return;
    setSavingToggle(true);
    try {
      if (isSaved) {
        await unsaveRun(runId);
        setIsSaved(false);
      } else {
        await saveRun(runId);
        setIsSaved(true);
      }
    } catch {
      setError("Speichern fehlgeschlagen.");
    } finally {
      setSavingToggle(false);
    }
  }

  async function handleResearch(variantKey: string) {
    if (!runId) return;
    setResearchingKey(variantKey);
    setResearchError("");
    try {
      const updated = await researchVariant(runId, variantKey);
      setResult(updated);
    } catch {
      setResearchError("Recherche für dieses Fahrzeug ist fehlgeschlagen. Bitte erneut versuchen.");
    } finally {
      setResearchingKey(null);
    }
  }

  function resetAll() {
    clearPersisted();
    setPhase("form");
    setRequirements(null);
    setBaselineRequirements(null);
    setHardChangeConfirmed(false);
    setRunId(null);
    setRunStatus("");
    setResult(null);
    setError("");
    setIsSaved(false);
    setResearchingKey(null);
    setResearchError("");
    setLoaded(true);
  }

  // Anders als "Neu starten": das Formular wird mit den bisherigen Angaben
  // vorbefüllt statt geleert. baselineRequirements merkt sich den Stand vor
  // der Anpassung, damit die Bestätigungsseite harte Kriterienänderungen
  // erkennen und extra bestätigen lassen kann (weiche Änderungen laufen
  // ohne Extra-Schritt durch).
  function adjustRequirements() {
    setBaselineRequirements(requirements);
    setHardChangeConfirmed(false);
    setPhase("form");
  }

  // Beim Laden: entweder eine über ?run= verlinkte gespeicherte Sitzung
  // direkt laden (Klick auf "Öffnen" in /saved), oder sonst den zuletzt
  // lokal gespeicherten Fortschritt wiederherstellen (Reload darf einen
  // laufenden/fertigen Run nicht verwerfen). Das Formular selbst wird nicht
  // persistiert — es ist in Sekunden neu ausgefüllt, anders als der frühere
  // mehrstufige Chat.
  useEffect(() => {
    if (started.current) return;
    started.current = true;

    const runParam = searchParams.get("run");
    if (runParam) {
      setPhase("loading");
      setRunId(runParam);
      setRunStatus("kandidaten");
      getRun(runParam)
        .then((run) => {
          setIsSaved(run.is_saved);
          if (run.status === "kandidaten_bereit" && run.result) {
            setResult(run.result);
            setPhase("browse");
          } else if (run.status === "fehler") {
            setError(run.error ?? "Unbekannter Fehler");
            setPhase("error");
          } else {
            setRunStatus(run.status);
            pollRun(runParam);
          }
        })
        .catch(() => {
          setError("Gespeicherte Sitzung konnte nicht geladen werden.");
          setPhase("error");
        })
        .finally(() => setLoaded(true));
      return;
    }

    const saved = loadPersisted();
    if (saved && saved.phase !== "form") {
      setPhase(saved.phase);
      setRequirements(saved.requirements);
      setBaselineRequirements(saved.baselineRequirements ?? null);
      setRunId(saved.runId);
      setRunStatus(saved.runStatus);
      setResult(saved.result);
      setError(saved.error);
      setIsSaved(saved.isSaved ?? false);
      // Bewusst nicht wiederhergestellt: eine bereits angehakte Bestätigung
      // für harte Kriterienänderungen. Nach einem Reload muss die Warnung
      // erneut bestätigt werden, sonst ließe sich das Gate per Reload umgehen.
      if (saved.phase === "loading" && saved.runId) {
        pollRun(saved.runId);
      }
    }
    setLoaded(true);
  }, []);

  // Fortschritt nach jeder relevanten Änderung sichern — erst nach dem
  // initialen Laden, sonst würde der leere Startzustand alles überschreiben.
  useEffect(() => {
    if (!loaded) return;
    savePersisted({ phase, requirements, baselineRequirements, runId, runStatus, result, error, isSaved });
  }, [loaded, phase, requirements, baselineRequirements, runId, runStatus, result, error, isSaved]);

  function handleFormSubmit(req: Record<string, unknown>) {
    setRequirements(req);
    setHardChangeConfirmed(false);
    setPhase("confirm");
  }

  async function startRun() {
    if (!requirements) return;
    setPhase("loading");
    setRunStatus("kandidaten");
    try {
      const { run_id } = await createRun(requirements);
      setRunId(run_id);
      pollRun(run_id);
    } catch {
      setError("Run konnte nicht gestartet werden.");
      setPhase("error");
    }
  }

  function renderRequirementValue(value: unknown): string {
    if (Array.isArray(value)) return value.length ? value.join(", ") : "—";
    if (value === null || value === undefined || value === "") return "—";
    return String(value);
  }

  const hardChanges =
    phase === "confirm" && requirements ? hardConstraintChanges(baselineRequirements, requirements) : [];

  return (
    <main>
      <div className="page-header">
        <div>
          <h1>Imba Recommender</h1>
          <p className="subtitle">
            Fülle dein Anforderungsprofil aus — du bekommst 3–5 konkrete Modell-,
            Motor- und Baujahrempfehlungen mit Quellen, Risiken und Evidence Score.
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          {(phase === "browse" || phase === "error") && requirements && (
            <button className="ghost-btn" onClick={adjustRequirements}>
              Anforderungen anpassen
            </button>
          )}
          {phase !== "form" && (
            <button className="ghost-btn" onClick={resetAll}>
              Neu starten
            </button>
          )}
        </div>
      </div>

      {error && <p className="card error">{error}</p>}

      {phase === "form" && <RequirementsForm initial={requirements ?? undefined} onSubmit={handleFormSubmit} />}

      {phase === "confirm" && requirements && (
        <div className="card">
          <h3>Anforderungsprofil bestätigen</h3>

          {hardChanges.length > 0 && (
            <div className="hard-change-warning">
              <strong>⚠️ Harte Kriterien geändert</strong>
              <p className="hint" style={{ marginTop: "0.3rem" }}>
                Diese Kriterien führen zum Ausschluss von Kandidaten, keine bloße Präferenz.
              </p>
              <ul className="plain" style={{ marginTop: "0.5rem" }}>
                {hardChanges.map((c) => (
                  <li key={c.key}>
                    {REQUIREMENT_LABELS[c.key] ?? c.key}: {renderRequirementValue(c.from)} →{" "}
                    {renderRequirementValue(c.to)}
                  </li>
                ))}
              </ul>
              <label style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginTop: "0.75rem" }}>
                <input
                  type="checkbox"
                  checked={hardChangeConfirmed}
                  onChange={(e) => setHardChangeConfirmed(e.target.checked)}
                />
                Ich möchte diese harten Kriterien wirklich ändern
              </label>
            </div>
          )}

          <table className="confirm-table">
            <tbody>
              {Object.entries(REQUIREMENT_LABELS).map(([key, label]) => (
                <tr key={key}>
                  <td>{label}</td>
                  <td>{renderRequirementValue(requirements[key])}</td>
                </tr>
              ))}
              <tr>
                <td>Prioritäten</td>
                <td>
                  {Object.entries(
                    (requirements.priorities as Record<string, number>) ?? {}
                  )
                    .sort((a, b) => a[1] - b[1])
                    .map(([k]) => k)
                    .join(" → ") || "—"}
                </td>
              </tr>
            </tbody>
          </table>
          <button onClick={startRun} disabled={hardChanges.length > 0 && !hardChangeConfirmed}>
            Recherche starten
          </button>
        </div>
      )}

      {phase === "loading" && (
        <div className="card">
          <h3 style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <span className="spinner muted" />
            Kandidaten werden erzeugt…
          </h3>
          <p className="hint">
            Passende Modelle, Motoren und Baujahre werden ermittelt und nach Nutzerpassung
            und Preis vorsortiert — das dauert nur Sekunden, es wird noch nichts im Web
            recherchiert.
            {slowLoading &&
              " Das dauert gerade ungewöhnlich lange — die Seite hängt nicht, du kannst sie auch neu laden und später zurückkommen."}
          </p>
        </div>
      )}

      {phase === "browse" && result && (
        <>
          <div style={{ display: "flex", justifyContent: "flex-end", margin: "0 0 0.75rem" }}>
            <button className="ghost-btn" onClick={handleToggleSave} disabled={savingToggle}>
              {isSaved ? "★ Gespeichert" : "☆ Sitzung speichern"}
            </button>
          </div>

          {researchError && <p className="card error">{researchError}</p>}

          {result.recommendations.length > 0 && (
            <>
              <h2 style={{ margin: "1rem 0 0.75rem" }}>Empfehlungen</h2>
              {result.recommendations.map((c, i) => (
                <ResultCard key={c.variant.variant_key} rank={i + 1} c={c} />
              ))}
            </>
          )}

          {result.unresearched.length > 0 && (
            <>
              <h2 style={{ margin: "1.5rem 0 0.75rem" }}>
                Weitere Kandidaten ({result.unresearched.length})
              </h2>
              <p className="hint" style={{ marginBottom: "0.75rem" }}>
                Nach Nutzerpassung und Preis vorsortiert. Klicke auf ein Fahrzeug, um bekannte
                Probleme, Rückrufe, Sicherheits- und Kostendaten mit Quellen zu recherchieren
                — das kostet erst hier eine Websuche.
              </p>
              {result.unresearched.map((c) => (
                <ResultCard
                  key={c.variant.variant_key}
                  c={c}
                  researching={researchingKey === c.variant.variant_key}
                  onResearch={() => handleResearch(c.variant.variant_key)}
                />
              ))}
            </>
          )}

          {result.rejected.length > 0 && (
            <>
              <h2 style={{ margin: "1.5rem 0 0.75rem" }}>Nicht empfohlen</h2>
              {result.rejected.map((c) => (
                <ResultCard key={c.variant.variant_key} c={c} />
              ))}
            </>
          )}

          {result.prefilter_log.length > 0 && (
            <div className="card">
              <details>
                <summary>Bereits in der Vorfilterung aussortiert ({result.prefilter_log.length})</summary>
                <ul className="plain">
                  {result.prefilter_log.map((entry) => (
                    <li key={entry}>• {entry}</li>
                  ))}
                </ul>
              </details>
              <p className="hint" style={{ marginTop: "0.5rem" }}>
                Scoring-Policy {result.policy_version}. Empfehlungen ersetzen keine
                Fahrzeugprüfung vor dem Kauf.
              </p>
            </div>
          )}
        </>
      )}
    </main>
  );
}

export default function Home() {
  return (
    <Suspense fallback={null}>
      <HomeInner />
    </Suspense>
  );
}
