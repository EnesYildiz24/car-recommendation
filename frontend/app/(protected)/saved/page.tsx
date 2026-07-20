"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, SavedRunView, listSavedRuns, saveRun, unsaveRun } from "@/lib/api";

export default function SavedRunsPage() {
  const [runs, setRuns] = useState<SavedRunView[] | null>(null);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");

  async function load() {
    try {
      setRuns(await listSavedRuns());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Konnte gespeicherte Sitzungen nicht laden.");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleRemove(runId: string) {
    setBusyId(runId);
    try {
      await unsaveRun(runId);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Entfernen fehlgeschlagen.");
    } finally {
      setBusyId(null);
    }
  }

  function startEdit(r: SavedRunView) {
    setEditingId(r.id);
    setEditValue(r.label ?? "");
  }

  function cancelEdit() {
    setEditingId(null);
    setEditValue("");
  }

  async function handleRename(runId: string) {
    setBusyId(runId);
    try {
      await saveRun(runId, editValue.trim());
      setEditingId(null);
      setEditValue("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Titel ändern fehlgeschlagen.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <main>
      <div className="page-header">
        <div>
          <h1>Gespeicherte Sitzungen</h1>
          <p className="subtitle">Mit dem Stern-Button markierte Modellberater-Läufe.</p>
        </div>
      </div>

      {error && <p className="card error">{error}</p>}

      {runs?.length === 0 && (
        <div className="card">
          <p className="hint">
            Noch nichts gespeichert. Markiere eine Ergebnisliste im Modellberater mit dem
            Stern-Button, um sie hier wiederzufinden.
          </p>
        </div>
      )}

      {runs?.map((r) => (
        <div className="card" key={r.id}>
          <div className="result-head">
            <div style={{ flex: 1 }}>
              {editingId === r.id ? (
                <div className="form-field">
                  <input
                    autoFocus
                    placeholder="Titel (leer lassen für Standardtitel)"
                    value={editValue}
                    onChange={(e) => setEditValue(e.target.value)}
                  />
                </div>
              ) : (
                <>
                  <h3>{r.label || r.requirements_summary}</h3>
                  {r.label && <span className="hint">{r.requirements_summary}</span>}
                </>
              )}
            </div>
          </div>
          <p className="hint" style={{ marginTop: "0.5rem" }}>
            {r.recommendations_count > 0
              ? `${r.recommendations_count} Empfehlung${r.recommendations_count === 1 ? "" : "en"}`
              : r.run_status === "kandidaten_bereit"
                ? "Noch nichts recherchiert"
                : r.run_status}
            {" · gespeichert am "}
            {new Date(r.saved_at).toLocaleDateString("de-DE")}
          </p>
          <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.75rem" }}>
            {editingId === r.id ? (
              <>
                <button disabled={busyId === r.run_id} onClick={() => handleRename(r.run_id)}>
                  Speichern
                </button>
                <button className="ghost-btn" disabled={busyId === r.run_id} onClick={cancelEdit}>
                  Abbrechen
                </button>
              </>
            ) : (
              <>
                <Link href={`/?run=${r.run_id}`}>
                  <button>Öffnen</button>
                </Link>
                <button className="ghost-btn" disabled={busyId === r.run_id} onClick={() => startEdit(r)}>
                  Ändern
                </button>
                <button
                  className="ghost-btn"
                  disabled={busyId === r.run_id}
                  onClick={() => handleRemove(r.run_id)}
                >
                  Entfernen
                </button>
              </>
            )}
          </div>
        </div>
      ))}
    </main>
  );
}
