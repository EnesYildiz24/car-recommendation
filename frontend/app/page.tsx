"use client";

import { useEffect, useRef, useState } from "react";
import ResultCard from "@/components/ResultCard";
import {
  ChatMessage,
  RunResult,
  createRun,
  getRun,
  intake,
} from "@/lib/api";

type Phase = "chat" | "confirm" | "running" | "done" | "error";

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
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [requirements, setRequirements] = useState<Record<string, unknown> | null>(null);
  const [runStatus, setRunStatus] = useState<string>("");
  const [result, setResult] = useState<RunResult | null>(null);
  const [error, setError] = useState<string>("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    intake([])
      .then((r) => setMessages([{ role: "assistant", content: r.reply }]))
      .catch(() => setError("Backend nicht erreichbar. Läuft uvicorn auf Port 8000?"));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    if (!input.trim() || busy) return;
    const next: ChatMessage[] = [...messages, { role: "user", content: input.trim() }];
    setMessages(next);
    setInput("");
    setBusy(true);
    try {
      const r = await intake(next);
      setMessages([...next, { role: "assistant", content: r.reply }]);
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
      const poll = setInterval(async () => {
        const run = await getRun(run_id);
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
      }, 1500);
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
      <h1>Modellberater</h1>
      <p className="subtitle">
        Beschreibe dein Wunschauto — du bekommst 3–5 konkrete Modell-, Motor- und
        Baujahrempfehlungen mit Quellen, Risiken und Evidence Score.
      </p>

      {error && <p className="card error">{error}</p>}

      {(phase === "chat" || phase === "confirm") && (
        <div className="card">
          <div className="chat-log">
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>
                {m.content}
              </div>
            ))}
            <div ref={bottomRef} />
          </div>
          {phase === "chat" && (
            <div className="chat-input">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && send()}
                placeholder="Deine Antwort…"
                disabled={busy}
              />
              <button onClick={send} disabled={busy || !input.trim()}>
                Senden
              </button>
            </div>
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
          <h3>Recherche läuft…</h3>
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
