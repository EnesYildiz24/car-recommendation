"use client";

import Link from "next/link";
import { useState } from "react";
import { ListingCheckResult, checkListing } from "@/lib/api";

const STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  evidenzgestuetzt: { label: "evidenzgestützt", cls: "green" },
  vorlaeufig: { label: "vorläufig", cls: "grey" },
  unzureichend: { label: "unzureichende Beweislage", cls: "red" },
};

function loadChecked(storageKey: string): Set<number> {
  if (typeof window === "undefined") return new Set();
  try {
    const raw = window.localStorage.getItem(storageKey);
    return raw ? new Set(JSON.parse(raw)) : new Set();
  } catch {
    return new Set();
  }
}

// Kaufprüfungsmodus: Prüfpunkte/Verkäuferfragen abhakbar, damit man sie live
// bei der Besichtigung durchgehen kann. Zustand pro Inserat in localStorage,
// damit ein versehentlicher Reload auf dem Handy nichts zurücksetzt.
function Checklist({ storageKey, items }: { storageKey: string; items: string[] }) {
  const [checked, setChecked] = useState<Set<number>>(() => loadChecked(storageKey));

  function toggle(i: number) {
    setChecked((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      window.localStorage.setItem(storageKey, JSON.stringify(Array.from(next)));
      return next;
    });
  }

  return (
    <ul className="checklist">
      {items.map((item, i) => (
        <li key={item}>
          <label>
            <input type="checkbox" checked={checked.has(i)} onChange={() => toggle(i)} />
            <span className={checked.has(i) ? "checked" : ""}>{item}</span>
          </label>
        </li>
      ))}
    </ul>
  );
}

export default function Inseratpruefer() {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ListingCheckResult | null>(null);

  async function handleCheck() {
    if (!text.trim()) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const r = await checkListing(text);
      setResult(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Prüfung fehlgeschlagen. Bitte erneut versuchen.");
    } finally {
      setLoading(false);
    }
  }

  const status = result ? STATUS_LABELS[result.evidence.status] ?? STATUS_LABELS.unzureichend : null;
  const f = result?.listing_facts;

  return (
    <main>
      <div className="page-header">
        <div>
          <h1>Inseratprüfer</h1>
          <p className="subtitle">
            Füge den Text eines konkreten Gebrauchtwagen-Inserats ein — wir gleichen es gegen
            recherchierte Zuverlässigkeits-, Sicherheits- und Kostendaten der erkannten
            Fahrzeugvariante ab.
          </p>
        </div>
        <Link href="/" className="ghost-btn">
          Zum Imba Recommender
        </Link>
      </div>

      <div className="card">
        <label className="form-field">
          <span>Inseratstext (Titel, Beschreibung, Preis, Laufleistung, Erstzulassung …)</span>
          <textarea
            rows={8}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="z. B. VW Golf 7 1.4 TSI DSG, EZ 03/2015, 71.500 km, 13.900 € VB, von privat …"
            style={{
              padding: "0.6rem 0.8rem",
              border: "1px solid var(--border)",
              borderRadius: "8px",
              background: "var(--surface)",
              color: "var(--text)",
              fontSize: "0.95rem",
              fontFamily: "inherit",
              resize: "vertical",
            }}
          />
        </label>
        <button style={{ marginTop: "0.9rem" }} disabled={loading || !text.trim()} onClick={handleCheck}>
          {loading ? (
            <>
              <span className="spinner" /> Wird geprüft…
            </>
          ) : (
            "Inserat prüfen"
          )}
        </button>
        <p className="hint" style={{ marginTop: "0.6rem" }}>
          Bitte den Beschreibungstext des Inserats einfügen, nicht nur den Link — Links können
          wir noch nicht automatisch abrufen. Kostet eine Websuche zur erkannten Variante
          (Sekunden bis niedrige Zehnersekunden) — bereits recherchierte Modelle kommen
          kostenlos aus dem Cache.
        </p>
      </div>

      {error && <p className="card error">{error}</p>}

      {result && f && (
        <>
          <div className="card">
            <div className="result-head">
              <div>
                <h3>
                  {f.variant.make} {f.variant.model} {f.variant.generation} · {f.variant.engine_name} ·{" "}
                  {f.variant.gearbox === "automatik" ? "Automatik" : "Schaltung"}
                </h3>
                {status && (
                  <>
                    <span className={`badge ${status.cls}`}>{status.label}</span>{" "}
                    <span className="hint">Evidence Score: {result.evidence.total}/100</span>
                  </>
                )}
              </div>
            </div>

            <table className="confirm-table">
              <tbody>
                <tr>
                  <td>Erkannt mit Konfidenz</td>
                  <td>{f.variant.identification_confidence}/100</td>
                </tr>
                <tr>
                  <td>Preis</td>
                  <td>{f.price !== null ? `${f.price.toLocaleString("de-DE")} €` : "—"}</td>
                </tr>
                <tr>
                  <td>Laufleistung</td>
                  <td>{f.mileage_km !== null ? `${f.mileage_km.toLocaleString("de-DE")} km` : "—"}</td>
                </tr>
                <tr>
                  <td>Erstzulassung</td>
                  <td>{f.first_registration_year ?? "—"}</td>
                </tr>
                <tr>
                  <td>Verkäufer</td>
                  <td>{f.seller_type === "unbekannt" ? "—" : f.seller_type}</td>
                </tr>
              </tbody>
            </table>

            {f.extraction_notes.length > 0 && (
              <p className="hint" style={{ marginTop: "0.6rem" }}>
                {f.extraction_notes.join(" · ")}
              </p>
            )}

            <p className="hint" style={{ marginTop: "0.6rem" }}>
              {result.mileage_assessment}
            </p>
          </div>

          {result.warnings.length > 0 && (
            <div className="card">
              <ul className="plain neg">
                {result.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="card">
            <div className="cols">
              {result.strengths.length > 0 && (
                <div>
                  <div className="section-label">Pluspunkte (Baureihe)</div>
                  <ul className="plain pos">
                    {result.strengths.map((s) => (
                      <li key={s}>{s}</li>
                    ))}
                  </ul>
                </div>
              )}
              {result.relevant_known_issues.length > 0 && (
                <div>
                  <div className="section-label">Relevant für Baujahr {f.first_registration_year ?? "?"}</div>
                  <ul className="plain neg">
                    {result.relevant_known_issues.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {result.relevant_recalls.length > 0 && (
              <>
                <div className="section-label" style={{ marginTop: "0.75rem" }}>
                  Rückrufe (relevant für dieses Baujahr)
                </div>
                <ul className="plain neg">
                  {result.relevant_recalls.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </>
            )}

            {result.avoid.length > 0 && (
              <>
                <div className="section-label" style={{ marginTop: "0.75rem" }}>
                  Ausschlüsse innerhalb der Baureihe
                </div>
                <ul className="plain neg">
                  {result.avoid.map((a) => (
                    <li key={a}>{a}</li>
                  ))}
                </ul>
              </>
            )}

            {result.check_points.length > 0 && (
              <>
                <div className="section-label" style={{ marginTop: "0.75rem" }}>
                  Prüfpunkte für die Besichtigung
                </div>
                <Checklist
                  storageKey={`inseratcheck-punkte-${f.variant.variant_key}-${f.price}-${f.mileage_km}`}
                  items={result.check_points}
                />
              </>
            )}

            {result.seller_questions.length > 0 && (
              <>
                <div className="section-label" style={{ marginTop: "0.75rem" }}>
                  Fragen an den Verkäufer
                </div>
                <Checklist
                  storageKey={`inseratcheck-fragen-${f.variant.variant_key}-${f.price}-${f.mileage_km}`}
                  items={result.seller_questions}
                />
              </>
            )}

            <details>
              <summary>Fehlende Daten, Widersprüche und Quellen</summary>
              {result.missing_evidence.length > 0 && (
                <>
                  <div className="section-label" style={{ marginTop: "0.6rem" }}>
                    Fehlende Evidence
                  </div>
                  <ul className="plain">
                    {result.missing_evidence.map((m) => (
                      <li key={m}>• {m}</li>
                    ))}
                  </ul>
                </>
              )}
              {result.contradictions.length > 0 && (
                <>
                  <div className="section-label" style={{ marginTop: "0.6rem" }}>
                    Widersprüchliche Quellen
                  </div>
                  <ul className="plain">
                    {result.contradictions.map((x) => (
                      <li key={x}>• {x}</li>
                    ))}
                  </ul>
                </>
              )}
              <div className="section-label" style={{ marginTop: "0.6rem" }}>
                Quellen
              </div>
              <div className="sources">
                {result.sources.map((s) => (
                  <div key={s.url}>
                    [{s.tier}]{" "}
                    <a href={s.url} target="_blank" rel="noopener noreferrer">
                      {s.name}
                    </a>
                  </div>
                ))}
              </div>
            </details>
          </div>
        </>
      )}
    </main>
  );
}
