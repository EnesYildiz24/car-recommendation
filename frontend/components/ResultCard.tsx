import { useRef, useState } from "react";
import type { ScoredCandidate } from "@/lib/api";

function VehicleImageCarousel({ urls, alt }: { urls: string[]; alt: string }) {
  const [index, setIndex] = useState(0);
  const [broken, setBroken] = useState<Set<number>>(new Set());
  const touchStartX = useRef<number | null>(null);

  const visible = urls.map((url, i) => ({ url, i })).filter(({ i }) => !broken.has(i));
  if (visible.length === 0) return null;

  const pos = Math.min(index, visible.length - 1);
  const current = visible[pos];

  function go(delta: number) {
    setIndex((prev) => {
      const p = Math.min(prev, visible.length - 1);
      return (p + delta + visible.length) % visible.length;
    });
  }

  return (
    <div className="vehicle-carousel">
      <img
        src={current.url}
        alt={alt}
        className="vehicle-image"
        loading="lazy"
        onTouchStart={(e) => {
          touchStartX.current = e.touches[0].clientX;
        }}
        onTouchEnd={(e) => {
          if (touchStartX.current === null) return;
          const dx = e.changedTouches[0].clientX - touchStartX.current;
          if (Math.abs(dx) > 40) go(dx > 0 ? -1 : 1);
          touchStartX.current = null;
        }}
        onError={() => setBroken((prev) => new Set(prev).add(current.i))}
      />
      {visible.length > 1 && (
        <>
          <button
            type="button"
            className="carousel-btn prev"
            onClick={() => go(-1)}
            aria-label="Vorheriges Bild"
          >
            ‹
          </button>
          <button
            type="button"
            className="carousel-btn next"
            onClick={() => go(1)}
            aria-label="Nächstes Bild"
          >
            ›
          </button>
          <div className="carousel-dots">
            {visible.map((v) => (
              <span key={v.i} className={`carousel-dot ${v.i === current.i ? "active" : ""}`} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

const STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  evidenzgestuetzt: { label: "evidenzgestützt", cls: "green" },
  vorlaeufig: { label: "vorläufig", cls: "grey" },
  unzureichend: { label: "unzureichende Beweislage", cls: "red" },
};

const SUBSCORE_LABELS: Record<string, string> = {
  nutzerpassung: "Nutzerpassung",
  zuverlaessigkeit: "Zuverlässigkeit",
  sicherheit: "Sicherheit",
  laufende_kosten: "Laufende Kosten",
  alltagstauglichkeit: "Alltagstauglichkeit",
  preispassung: "Preispassung",
  fahrspass: "Fahrspaß",
};

const GEARBOX_LABELS: Record<string, string> = {
  automatik: "Automatik",
  halbautomatik: "Halbautomatik",
  schaltung: "Schaltung",
};

export function variantTitle(c: ScoredCandidate): string {
  const v = c.variant;
  const end = v.production_end ?? "heute";
  return `${v.make} ${v.model} ${v.generation} · ${v.engine_name} · ${
    GEARBOX_LABELS[v.gearbox] ?? v.gearbox
  } · ${v.production_start}–${end}`;
}

export default function ResultCard({
  rank,
  c,
  researching,
  onResearch,
}: {
  rank?: number;
  c: ScoredCandidate;
  researching?: boolean;
  onResearch?: () => void;
}) {
  if (!c.researched) {
    return (
      <div className="card">
        <div className="result-head">
          <div>
            <h3>{variantTitle(c)}</h3>
            <span className="hint">
              Noch nicht recherchiert — Nutzerpassung {c.subscores.nutzerpassung}/100, Preispassung{" "}
              {c.subscores.preispassung}/100
            </span>
          </div>
        </div>
        {c.fit_explanation && <p className="hint">{c.fit_explanation}</p>}
        <button
          className="ghost-btn"
          style={{ marginTop: "0.75rem" }}
          disabled={researching}
          onClick={onResearch}
        >
          {researching ? (
            <>
              <span className="spinner" /> Recherche läuft…
            </>
          ) : (
            "Details recherchieren"
          )}
        </button>
      </div>
    );
  }

  const status = STATUS_LABELS[c.evidence.status] ?? STATUS_LABELS.unzureichend;
  return (
    <div className="card">
      {(c.image_urls?.length ?? 0) > 0 && (
        // Bilder zur Baureihe, keine verifizierte Aufnahme der exakten
        // Variante (Farbe/Ausstattung/Baujahr aus Bildsuche nicht
        // eingrenzbar) — rein zur groben visuellen Orientierung. Optional
        // Chaining nötig: ältere im localStorage/DB gespeicherte Runs
        // (vor der Bilder-Umstellung) haben image_urls noch gar nicht.
        <VehicleImageCarousel urls={c.image_urls} alt={variantTitle(c)} />
      )}
      <div className="result-head">
        <div>
          <h3>
            {rank !== undefined ? `Empfehlung ${rank}: ` : ""}
            {variantTitle(c)}
          </h3>
          <span className={`badge ${status.cls}`}>{status.label}</span>{" "}
          <span className="hint">Evidence Score: {c.evidence.total}/100</span>
        </div>
        <div className="score-big">{c.total_score}/100</div>
      </div>

      {c.fit_explanation && <p className="hint">{c.fit_explanation}</p>}

      <div className="subscores">
        {Object.entries(c.subscores).map(([key, value]) => (
          <div className="subscore" key={key}>
            {SUBSCORE_LABELS[key] ?? key}
            <b>{value}</b>
          </div>
        ))}
      </div>
      {c.risk_penalty > 0 && (
        <p className="hint">
          Basisscore {c.base_score} − kritische Risikopunkte {c.risk_penalty}
        </p>
      )}

      <div className="cols">
        {c.strengths.length > 0 && (
          <div>
            <div className="section-label">Pluspunkte</div>
            <ul className="plain pos">
              {c.strengths.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </div>
        )}
        {c.risks.length > 0 && (
          <div>
            <div className="section-label">Risiken</div>
            <ul className="plain neg">
              {c.risks.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {c.avoid.length > 0 && (
        <>
          <div className="section-label">Ausschlüsse innerhalb der Baureihe</div>
          <ul className="plain neg">
            {c.avoid.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </>
      )}

      {c.exclusion_reasons.length > 0 && (
        <>
          <div className="section-label">Warum nicht empfohlen</div>
          <ul className="plain neg">
            {c.exclusion_reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </>
      )}

      {c.search_links.length > 0 && (
        <div className="links">
          <div className="section-label">Passende Inserate suchen</div>
          {c.search_links.map((url) => (
            <a key={url} href={url} target="_blank" rel="noopener noreferrer">
              {new URL(url).hostname.replace("www.", "")} ↗
            </a>
          ))}
        </div>
      )}

      <details>
        <summary>Prüfpunkte, fehlende Daten und Quellen</summary>
        {c.check_points.length > 0 && (
          <>
            <div className="section-label" style={{ marginTop: "0.6rem" }}>
              Prüfpunkte vor dem Kauf
            </div>
            <ul className="plain">
              {c.check_points.map((p) => (
                <li key={p}>• {p}</li>
              ))}
            </ul>
          </>
        )}
        {c.missing_evidence.length > 0 && (
          <>
            <div className="section-label" style={{ marginTop: "0.6rem" }}>
              Fehlende Evidence
            </div>
            <ul className="plain">
              {c.missing_evidence.map((m) => (
                <li key={m}>• {m}</li>
              ))}
            </ul>
          </>
        )}
        {c.contradictions.length > 0 && (
          <>
            <div className="section-label" style={{ marginTop: "0.6rem" }}>
              Widersprüchliche Quellen
            </div>
            <ul className="plain">
              {c.contradictions.map((x) => (
                <li key={x}>• {x}</li>
              ))}
            </ul>
          </>
        )}
        <div className="section-label" style={{ marginTop: "0.6rem" }}>
          Quellen
        </div>
        <div className="sources">
          {c.sources.map((s) => (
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
  );
}
