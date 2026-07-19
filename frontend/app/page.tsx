"use client";

import { useEffect, useRef, useState } from "react";
import IntakeInput from "@/components/IntakeInput";
import ResultCard from "@/components/ResultCard";
import {
  ChatMessage,
  InputHint,
  RunResult,
  createRun,
  getRun,
  intake,
} from "@/lib/api";

const DEFAULT_HINT: InputHint = { kind: "text", unit: null, options: [], min_value: null, max_value: null };
const STORAGE_KEY = "modellberater-state-v1";

type Phase = "chat" | "confirm" | "running" | "done" | "error";

interface PersistedState {
  phase: Phase;
  messages: ChatMessage[];
  nextInput: InputHint;
  requirements: Record<string, unknown> | null;
  runId: string | null;
  runStatus: string;
  result: RunResult | null;
  error: string;
}

function loadPersisted(): PersistedState | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as PersistedState;
  } catch {
    return null;
  }
}

function savePersisted(state: PersistedState) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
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

const RUN_STEPS: [string, string][] = [
  ["kandidaten", "Kandidaten erzeugen"],
  ["recherche", "Varianten recherchieren"],
  ["scoring", "Deterministisch bewerten"],
  ["ergebnis", "Ergebnis"],
];

const REQUIREMENT_LABELS: Record<string, string> = {
  budget_max: "Maximales Budget (€)",
  annual_km: "Fahrleistung (km/Jahr)",
  usage_city_percent: "Stadtanteil (%)",
  usage_highway_percent: "Autobahnanteil (%)",
  passengers: "Personen",
  body_types: "Karosserieformen",
  fuel_preferences: "Kraftstoff",
  gearbox_preferences: "Getriebe",
  minimum_year: "Mindestbaujahr",
  maximum_mileage: "Maximale Laufleistung (km)",
  must_have_features: "Muss-Ausstattung",
  excluded_features: "Ausgeschlossen",
  risk_tolerance: "Risikotoleranz",
  planned_holding_years: "Geplante Haltedauer (Jahre)",
};

export default function Home() {
  const [phase, setPhase] = useState<Phase>("chat");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [nextInput, setNextInput] = useState<InputHint>(DEFAULT_HINT);
  const [busy, setBusy] = useState(false);
  const [requirements, setRequirements] = useState<Record<string, unknown> | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [runStatus, setRunStatus] = useState<string>("");
  const [result, setResult] = useState<RunResult | null>(null);
  const [error, setError] = useState<string>("");
  const [loaded, setLoaded] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const started = useRef(false);
  const slowChat = useSlowHint(busy);
  const slowRun = useSlowHint(phase === "running", 20000);

  function pollRun(id: string) {
    const poll = setInterval(async () => {
      try {
        const run = await getRun(id);
        setRunStatus(run.status);
        if (run.status === "ergebnis" && run.result) {
          clearInterval(poll);
          setResult(run.result);
          setPhase("done");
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

  // Holt die Begrüßung vom Backend — beim ersten Laden UND bei "Neu starten"
  // (der Mount-Effekt unten feuert wegen des leeren Dependency-Arrays nur
  // einmal; ein zurückgesetztes started.current triggert ihn NICHT erneut).
  function fetchGreeting() {
    setBusy(true);
    intake([])
      .then((r) => {
        setMessages([{ role: "assistant", content: r.reply }]);
        setNextInput(r.next_input);
      })
      .catch(() => setError("Backend nicht erreichbar. Läuft uvicorn auf Port 8000?"))
      .finally(() => {
        setBusy(false);
        setLoaded(true);
      });
  }

  function resetAll() {
    clearPersisted();
    setPhase("chat");
    setMessages([]);
    setNextInput(DEFAULT_HINT);
    setRequirements(null);
    setRunId(null);
    setRunStatus("");
    setResult(null);
    setError("");
    setLoaded(false);
    fetchGreeting();
  }

  // Beim Laden: gespeicherten Fortschritt wiederherstellen (Reload darf den
  // Chat/Run nicht verwerfen), sonst wie gewohnt die Begrüßung abrufen.
  useEffect(() => {
    if (started.current) return;
    started.current = true;

    const saved = loadPersisted();
    if (saved && saved.messages.length > 0) {
      setPhase(saved.phase);
      setMessages(saved.messages);
      setNextInput(saved.nextInput);
      setRequirements(saved.requirements);
      setRunId(saved.runId);
      setRunStatus(saved.runStatus);
      setResult(saved.result);
      setError(saved.error);
      setLoaded(true);
      if (saved.phase === "running" && saved.runId) {
        pollRun(saved.runId);
      }
      return;
    }

    fetchGreeting();
  }, []);

  // Fortschritt nach jeder relevanten Änderung sichern — erst nach dem
  // initialen Laden, sonst würde der leere Startzustand alles überschreiben.
  useEffect(() => {
    if (!loaded) return;
    savePersisted({ phase, messages, nextInput, requirements, runId, runStatus, result, error });
  }, [loaded, phase, messages, nextInput, requirements, runId, runStatus, result, error]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function send(answer: string) {
    if (!answer.trim() || busy) return;
    const next: ChatMessage[] = [...messages, { role: "user", content: answer.trim() }];
    setMessages(next);
    setBusy(true);
    try {
      const r = await intake(next);
      setMessages([...next, { role: "assistant", content: r.reply }]);
      setNextInput(r.next_input);
      if (r.complete && r.requirements) {
        setRequirements(r.requirements);
        setPhase("confirm");
      }
    } catch {
      setError("Anfrage fehlgeschlagen.");
    } finally {
      setBusy(false);
    }
  }

  async function startRun() {
    if (!requirements) return;
    setPhase("running");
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

  const stepIndex = RUN_STEPS.findIndex(([key]) => key === runStatus);

  return (
    <main>
      <div className="page-header">
        <div>
          <h1>Modellberater</h1>
          <p className="subtitle">
            Beschreibe dein Wunschauto — du bekommst 3–5 konkrete Modell-, Motor- und
            Baujahrempfehlungen mit Quellen, Risiken und Evidence Score.
          </p>
        </div>
        {messages.length > 0 && (
          <button className="ghost-btn" onClick={resetAll}>
            Neu starten
          </button>
        )}
      </div>

      {error && <p className="card error">{error}</p>}

      {(phase === "chat" || phase === "confirm") && (
        <div className="card">
          <div className="chat-log">
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>
                {m.content}
              </div>
            ))}
            {busy && phase === "chat" && (
              <div className="msg assistant typing">
                <span className="typing-dots">
                  <span></span>
                  <span></span>
                  <span></span>
                </span>
                {slowChat && (
                  <span className="hint">Das dauert gerade etwas länger als gewohnt…</span>
                )}
              </div>
            )}
            <div ref={bottomRef} />
          </div>
          {phase === "chat" && (
            <IntakeInput hint={nextInput} disabled={busy} onSubmit={send} />
          )}
        </div>
      )}

      {phase === "confirm" && requirements && (
        <div className="card">
          <h3>Anforderungsprofil bestätigen</h3>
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
          <button onClick={startRun}>Recherche starten</button>
        </div>
      )}

      {phase === "running" && (
        <div className="card">
          <h3 style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <span className="spinner muted" />
            Recherche läuft…
          </h3>
          <div className="steps">
            {RUN_STEPS.map(([key, label], i) => (
              <span
                key={key}
                className={`step ${i === stepIndex ? "active" : ""} ${
                  i < stepIndex ? "done" : ""
                }`}
              >
                {i < stepIndex ? "✓ " : ""}
                {label}
              </span>
            ))}
          </div>
          <p className="hint">
            Für jede Variante werden bekannte Probleme, Rückrufe, Sicherheits- und
            Kostendaten recherchiert und mit Quellen gespeichert.
            {slowRun &&
              " Bei mehreren Fahrzeugvarianten mit echter Websuche kann das einige Minuten dauern — die Seite hängt nicht, du kannst sie auch neu laden und später zurückkommen."}
          </p>
        </div>
      )}

      {phase === "done" && result && (
        <>
          <h2 style={{ margin: "1rem 0 0.75rem" }}>Empfehlungen</h2>
          {result.recommendations.map((c, i) => (
            <ResultCard key={c.variant.make + c.variant.model + i} rank={i + 1} c={c} />
          ))}

          {result.rejected.length > 0 && (
            <>
              <h2 style={{ margin: "1.5rem 0 0.75rem" }}>Nicht empfohlen</h2>
              {result.rejected.map((c, i) => (
                <ResultCard key={c.variant.make + c.variant.model + i} c={c} />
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
