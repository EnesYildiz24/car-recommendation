"use client";

import { useState } from "react";

const BODY_TYPES = [
  { key: "kleinwagen", label: "Kleinwagen" },
  { key: "kompakt", label: "Kompaktklasse" },
  { key: "kombi", label: "Kombi" },
  { key: "limousine", label: "Limousine" },
  { key: "suv", label: "SUV" },
  { key: "van", label: "Van" },
];

const GEARBOXES = [
  { key: "automatik", label: "Automatik" },
  { key: "schaltung", label: "Schaltung" },
];

const FUELS = [
  { key: "benzin", label: "Benzin" },
  { key: "diesel", label: "Diesel" },
  { key: "hybrid", label: "Hybrid" },
];

// priorities wird aktuell nur gespeichert und angezeigt, fließt aber noch
// nicht ins Scoring ein — deshalb nur die Dimensionen anbieten, die das
// Scoring-Schema kennt, statt falsche Erwartungen zu wecken.
const PRIORITIES = [
  { key: "zuverlaessigkeit", label: "Zuverlässigkeit" },
  { key: "sicherheit", label: "Sicherheit" },
  { key: "laufende_kosten", label: "Niedrige laufende Kosten" },
];

const RISK_LEVELS = [
  { key: "niedrig", label: "niedrig" },
  { key: "mittel", label: "mittel" },
  { key: "hoch", label: "hoch" },
];

function toggle(list: string[], key: string): string[] {
  return list.includes(key) ? list.filter((k) => k !== key) : [...list, key];
}

function splitList(text: string): string[] {
  return text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default function RequirementsForm({
  onSubmit,
}: {
  onSubmit: (requirements: Record<string, unknown>) => void;
}) {
  const [budget, setBudget] = useState("18000");
  const [annualKm, setAnnualKm] = useState("15000");
  const [cityPercent, setCityPercent] = useState("60");
  const [passengers, setPassengers] = useState("5");
  const [bodyTypes, setBodyTypes] = useState<string[]>([]);
  const [gearboxes, setGearboxes] = useState<string[]>([]);
  const [fuels, setFuels] = useState<string[]>([]);
  const [priorityOrder, setPriorityOrder] = useState<string[]>([]);
  const [riskTolerance, setRiskTolerance] = useState("mittel");
  const [holdingYears, setHoldingYears] = useState("5");
  const [minYear, setMinYear] = useState("");
  const [maxMileage, setMaxMileage] = useState("");
  const [mustHave, setMustHave] = useState("");
  const [excluded, setExcluded] = useState("");
  const [touched, setTouched] = useState(false);

  const budgetNum = Number(budget);
  const annualKmNum = Number(annualKm);
  const cityNum = Number(cityPercent);
  const passengersNum = Number(passengers);
  const holdingYearsNum = Number(holdingYears) || 5;

  const errors: string[] = [];
  if (!budget || budgetNum <= 0) errors.push("Budget muss größer als 0 sein.");
  if (!annualKm || annualKmNum < 0) errors.push("Fahrleistung darf nicht negativ sein.");
  if (cityPercent === "" || cityNum < 0 || cityNum > 100)
    errors.push("Stadtanteil muss zwischen 0 und 100 % liegen.");
  if (!passengers || passengersNum < 1 || passengersNum > 9)
    errors.push("Personenanzahl muss zwischen 1 und 9 liegen.");

  const valid = errors.length === 0;

  function handleSubmit() {
    setTouched(true);
    if (!valid) return;
    onSubmit({
      budget_max: budgetNum,
      annual_km: annualKmNum,
      usage_city_percent: cityNum,
      usage_highway_percent: 100 - cityNum,
      passengers: passengersNum,
      body_types: bodyTypes,
      fuel_preferences: fuels,
      gearbox_preferences: gearboxes,
      minimum_year: minYear ? Number(minYear) : null,
      maximum_mileage: maxMileage ? Number(maxMileage) : null,
      must_have_features: splitList(mustHave),
      excluded_features: splitList(excluded),
      hard_constraints: [],
      priorities: Object.fromEntries(priorityOrder.map((k, i) => [k, i + 1])),
      risk_tolerance: riskTolerance,
      planned_holding_years: holdingYearsNum,
    });
  }

  return (
    <div className="card">
      <h3>Dein Anforderungsprofil</h3>
      <p className="hint" style={{ marginBottom: "1rem" }}>
        Alles auf einmal ausfüllen — nicht angekreuzte Optionen bedeuten „keine
        Präferenz". Wir fragen nur nach, falls sich später bei der Recherche
        Widersprüche zeigen.
      </p>

      <div className="form-grid">
        <label className="form-field">
          <span>Maximales Budget (€) *</span>
          <input
            type="number"
            min={0}
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
          />
        </label>

        <label className="form-field">
          <span>Fahrleistung (km/Jahr) *</span>
          <input
            type="number"
            min={0}
            value={annualKm}
            onChange={(e) => setAnnualKm(e.target.value)}
          />
        </label>

        <label className="form-field">
          <span>Stadtanteil (%) *</span>
          <input
            type="number"
            min={0}
            max={100}
            value={cityPercent}
            onChange={(e) => setCityPercent(e.target.value)}
          />
          <span className="hint">
            Autobahn/Landstraße: {Number.isFinite(cityNum) ? 100 - cityNum : "—"}%
            (automatisch)
          </span>
        </label>

        <label className="form-field">
          <span>Personen (inkl. dir) *</span>
          <input
            type="number"
            min={1}
            max={9}
            value={passengers}
            onChange={(e) => setPassengers(e.target.value)}
          />
        </label>

        <label className="form-field">
          <span>Geplante Haltedauer (Jahre)</span>
          <input
            type="number"
            min={1}
            max={30}
            value={holdingYears}
            onChange={(e) => setHoldingYears(e.target.value)}
          />
        </label>

        <label className="form-field">
          <span>Mindestbaujahr (optional)</span>
          <input
            type="number"
            placeholder="z. B. 2015"
            value={minYear}
            onChange={(e) => setMinYear(e.target.value)}
          />
        </label>

        <label className="form-field">
          <span>Maximale Laufleistung km (optional)</span>
          <input
            type="number"
            placeholder="z. B. 100000"
            value={maxMileage}
            onChange={(e) => setMaxMileage(e.target.value)}
          />
        </label>
      </div>

      <div className="section-label" style={{ marginTop: "1rem" }}>
        Fahrzeuggröße
      </div>
      <div className="choice-row">
        {BODY_TYPES.map((o) => (
          <button
            key={o.key}
            type="button"
            className={`choice-btn ${bodyTypes.includes(o.key) ? "selected" : ""}`}
            onClick={() => setBodyTypes(toggle(bodyTypes, o.key))}
          >
            {bodyTypes.includes(o.key) ? "✓ " : ""}
            {o.label}
          </button>
        ))}
      </div>

      <div className="section-label" style={{ marginTop: "1rem" }}>
        Getriebe
      </div>
      <div className="choice-row">
        {GEARBOXES.map((o) => (
          <button
            key={o.key}
            type="button"
            className={`choice-btn ${gearboxes.includes(o.key) ? "selected" : ""}`}
            onClick={() => setGearboxes(toggle(gearboxes, o.key))}
          >
            {gearboxes.includes(o.key) ? "✓ " : ""}
            {o.label}
          </button>
        ))}
      </div>

      <div className="section-label" style={{ marginTop: "1rem" }}>
        Kraftstoff
      </div>
      <div className="choice-row">
        {FUELS.map((o) => (
          <button
            key={o.key}
            type="button"
            className={`choice-btn ${fuels.includes(o.key) ? "selected" : ""}`}
            onClick={() => setFuels(toggle(fuels, o.key))}
          >
            {fuels.includes(o.key) ? "✓ " : ""}
            {o.label}
          </button>
        ))}
      </div>

      <div className="section-label" style={{ marginTop: "1rem" }}>
        Prioritäten (anklicken in Reihenfolge der Wichtigkeit)
      </div>
      <div className="choice-row">
        {PRIORITIES.map((o) => {
          const rank = priorityOrder.indexOf(o.key);
          return (
            <button
              key={o.key}
              type="button"
              className={`choice-btn ${rank >= 0 ? "selected" : ""}`}
              onClick={() => setPriorityOrder(toggle(priorityOrder, o.key))}
            >
              {rank >= 0 ? `${rank + 1}. ` : ""}
              {o.label}
            </button>
          );
        })}
      </div>

      <div className="section-label" style={{ marginTop: "1rem" }}>
        Risikotoleranz bei bekannten Schwachstellen
      </div>
      <div className="choice-row">
        {RISK_LEVELS.map((o) => (
          <button
            key={o.key}
            type="button"
            className={`choice-btn ${riskTolerance === o.key ? "selected" : ""}`}
            onClick={() => setRiskTolerance(o.key)}
          >
            {o.label}
          </button>
        ))}
      </div>

      <div className="form-grid" style={{ marginTop: "1rem" }}>
        <label className="form-field">
          <span>Muss-Ausstattung (optional, mit Komma trennen)</span>
          <input
            placeholder="z. B. Sitzheizung, Tempomat"
            value={mustHave}
            onChange={(e) => setMustHave(e.target.value)}
          />
        </label>
        <label className="form-field">
          <span>Ausschlusskriterien (optional, mit Komma trennen)</span>
          <input
            placeholder="z. B. Cabrio"
            value={excluded}
            onChange={(e) => setExcluded(e.target.value)}
          />
        </label>
      </div>

      {touched && errors.length > 0 && (
        <ul className="plain neg" style={{ marginTop: "1rem" }}>
          {errors.map((e) => (
            <li key={e}>{e}</li>
          ))}
        </ul>
      )}

      <button style={{ marginTop: "1.25rem" }} onClick={handleSubmit}>
        Weiter zur Bestätigung
      </button>
    </div>
  );
}
