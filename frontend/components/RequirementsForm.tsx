"use client";

import { useState } from "react";

const BODY_TYPES = [
  { key: "kleinwagen", label: "Kleinwagen" },
  { key: "kompakt", label: "Kompaktklasse" },
  { key: "kombi", label: "Kombi" },
  { key: "limousine", label: "Limousine" },
  { key: "suv", label: "SUV / Geländewagen" },
  { key: "van", label: "Van / Minivan" },
  { key: "cabrio", label: "Cabrio" },
  { key: "coupe", label: "Coupé" },
  { key: "sportwagen", label: "Sportwagen" },
  { key: "pickup", label: "Pick-up" },
];

// Gängige Marken am deutschen Gebrauchtwagenmarkt — kein fester Wertebereich
// wie bei Karosserie/Getriebe/Kraftstoff, deshalb zusätzlich ein Freitextfeld
// für Marken, die hier fehlen.
const BRANDS = [
  "Volkswagen",
  "Audi",
  "BMW",
  "Mercedes-Benz",
  "Opel",
  "Ford",
  "Škoda",
  "SEAT",
  "Renault",
  "Peugeot",
  "Citroën",
  "Fiat",
  "Toyota",
  "Hyundai",
  "Kia",
  "Mazda",
  "Nissan",
  "Honda",
  "Volvo",
  "MINI",
  "Suzuki",
  "Dacia",
  "smart",
  "Porsche",
  "Land Rover",
  "Jeep",
  "Alfa Romeo",
  "Jaguar",
  "Subaru",
  "Mitsubishi",
  "Lexus",
];

const GEARBOXES = [
  { key: "automatik", label: "Automatik" },
  { key: "halbautomatik", label: "Halbautomatik" },
  { key: "schaltung", label: "Schaltung" },
];

// Elektro, Plug-in-Hybrid und Wasserstoff sind laut Planung bewusst noch
// außen vor (brauchen eigene Scoring-Regeln für Batterie/Reichweite bzw.
// Tankstellennetz) — das Backend würde andere Werte ohnehin ablehnen.
const FUELS = [
  { key: "benzin", label: "Benzin" },
  { key: "diesel", label: "Diesel" },
  { key: "hybrid", label: "Hybrid" },
  { key: "autogas", label: "Autogas (LPG)" },
  { key: "erdgas", label: "Erdgas (CNG)" },
];

// priorities wird aktuell nur gespeichert und angezeigt, fließt aber noch
// nicht ins Scoring ein — deshalb nur die Dimensionen anbieten, die das
// Scoring-Schema kennt, statt falsche Erwartungen zu wecken.
const PRIORITIES = [
  { key: "zuverlaessigkeit", label: "Zuverlässigkeit" },
  { key: "sicherheit", label: "Sicherheit" },
  { key: "laufende_kosten", label: "Niedrige laufende Kosten" },
  { key: "fahrspass", label: "Fahrspaß / Leistung" },
];

const RISK_LEVELS = [
  { key: "niedrig", label: "niedrig" },
  { key: "mittel", label: "mittel" },
  { key: "hoch", label: "hoch" },
];

// Angelehnt an die üblichen Filterlisten von AutoScout24/Kleinanzeigen —
// dieselbe Sprache, die auch die "Passende Inserate suchen"-Links ansteuern.
const EQUIPMENT_CATEGORIES: { label: string; items: string[] }[] = [
  {
    label: "Komfort",
    items: [
      "Klimaanlage (manuell)",
      "Klimaautomatik",
      "Klimaautomatik (Mehrzonen)",
      "Sitzheizung vorne",
      "Sitzheizung hinten",
      "Lenkradheizung",
      "Sitzbelüftung",
      "Standheizung",
      "Elektrische Sitzverstellung",
      "Sitze mit Memory-Funktion",
      "Massagesitze",
      "Elektrische Heckklappe",
      "Elektrische Fensterheber",
      "Ambientebeleuchtung",
      "Regensensor",
      "Lichtsensor",
      "Isofix-Befestigung",
    ],
  },
  {
    label: "Assistenzsysteme & Sicherheit",
    items: [
      "Tempomat",
      "Adaptiver Tempomat",
      "Spurhalteassistent",
      "Spurwechselassistent",
      "Notbremsassistent",
      "Totwinkelassistent",
      "Verkehrszeichenerkennung",
      "Müdigkeitswarner",
      "Fernlichtassistent",
      "Nebelscheinwerfer",
      "Reifendruckkontrollsystem",
      "Notrufsystem (eCall)",
      "Einparkhilfe / Rückfahrkamera",
      "360°-Kamera",
      "Parklenkassistent",
      "Berganfahrhilfe",
    ],
  },
  {
    label: "Infotainment",
    items: [
      "Navigationssystem",
      "Apple CarPlay / Android Auto",
      "Bluetooth-Freisprecheinrichtung",
      "DAB+ Radio",
      "Head-up-Display",
      "Digitales Kombiinstrument",
      "Premium-Soundsystem",
      "WLAN-Hotspot",
      "USB-Anschluss",
      "Kabellose Smartphone-Ladeschale",
    ],
  },
  {
    label: "Exterieur",
    items: [
      "LED-Scheinwerfer",
      "Matrix-LED-Scheinwerfer",
      "Xenon-Scheinwerfer",
      "Schiebedach / Panoramadach",
      "Anhängerkupplung",
      "Leichtmetallfelgen",
      "Dachreling",
      "Getönte Scheiben",
      "Sportauspuff",
      "Metallic-Lackierung",
    ],
  },
  {
    label: "Innenausstattung",
    items: ["Ledersitze", "Sportsitze", "Keyless Go", "Lederlenkrad", "Multifunktionslenkrad"],
  },
  {
    label: "Antrieb & Fahrwerk",
    items: [
      "Allradantrieb",
      "Sportfahrwerk",
      "Luftfederung",
      "Differentialsperre",
      "Anhängelast erhöht",
      "Niveauregulierung",
    ],
  },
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

// Für "Anforderungen anpassen": vorbefüllt aus den Requirements des
// vorherigen Runs, statt eines leeren Formulars.
function numStr(v: unknown): string {
  return v === null || v === undefined ? "" : String(v);
}

function strArr(v: unknown): string[] {
  return Array.isArray(v) ? v.map(String) : [];
}

function EquipmentChecklist({
  selected,
  onChange,
}: {
  selected: string[];
  onChange: (next: string[]) => void;
}) {
  return (
    <div>
      {EQUIPMENT_CATEGORIES.map((cat) => (
        <div key={cat.label} style={{ marginBottom: "0.75rem" }}>
          <div className="section-label" style={{ marginBottom: "0.3rem" }}>
            {cat.label}
          </div>
          <div className="equipment-grid">
            {cat.items.map((item) => (
              <label key={item} className="equipment-item">
                <input
                  type="checkbox"
                  checked={selected.includes(item)}
                  onChange={() => onChange(toggle(selected, item))}
                />
                {item}
              </label>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function RequirementsForm({
  initial,
  onSubmit,
}: {
  initial?: Record<string, unknown>;
  onSubmit: (requirements: Record<string, unknown>) => void;
}) {
  const initialBrands = strArr(initial?.preferred_brands);
  const initialPriorities = (initial?.priorities as Record<string, number> | undefined) ?? {};

  const [budget, setBudget] = useState(numStr(initial?.budget_max));
  const [annualKm, setAnnualKm] = useState(numStr(initial?.annual_km));
  const [cityPercent, setCityPercent] = useState(numStr(initial?.usage_city_percent));
  const [passengersMin, setPassengersMin] = useState(numStr(initial?.passengers_min));
  const [passengersMax, setPassengersMax] = useState(numStr(initial?.passengers_max));
  const [bodyTypes, setBodyTypes] = useState<string[]>(strArr(initial?.body_types));
  const [brands, setBrands] = useState<string[]>(initialBrands.filter((b) => BRANDS.includes(b)));
  const [otherBrands, setOtherBrands] = useState(
    initialBrands.filter((b) => !BRANDS.includes(b)).join(", ")
  );
  const [gearboxes, setGearboxes] = useState<string[]>(strArr(initial?.gearbox_preferences));
  const [fuels, setFuels] = useState<string[]>(strArr(initial?.fuel_preferences));
  const [priorityOrder, setPriorityOrder] = useState<string[]>(
    Object.entries(initialPriorities)
      .sort((a, b) => a[1] - b[1])
      .map(([k]) => k)
  );
  const [riskTolerance, setRiskTolerance] = useState(numStr(initial?.risk_tolerance) || "mittel");
  const [holdingYears, setHoldingYears] = useState(numStr(initial?.planned_holding_years));
  const [minYear, setMinYear] = useState(numStr(initial?.minimum_year));
  const [maxMileage, setMaxMileage] = useState(numStr(initial?.maximum_mileage));
  const [mustHave, setMustHave] = useState<string[]>(strArr(initial?.must_have_features));
  const [otherExclusions, setOtherExclusions] = useState(strArr(initial?.excluded_features).join(", "));
  const [touched, setTouched] = useState(false);

  const budgetNum = Number(budget);
  const annualKmNum = Number(annualKm);
  const cityNum = Number(cityPercent);
  const passengersMinNum = Number(passengersMin);
  const passengersMaxNum = Number(passengersMax);
  const holdingYearsNum = Number(holdingYears) || 5;

  const errors: string[] = [];
  if (!budget || budgetNum <= 0) errors.push("Budget muss größer als 0 sein.");
  if (!annualKm || annualKmNum < 0) errors.push("Fahrleistung darf nicht negativ sein.");
  if (cityPercent === "" || cityNum < 0 || cityNum > 100)
    errors.push("Stadtanteil muss zwischen 0 und 100 % liegen.");
  if (!passengersMin || passengersMinNum < 1 || passengersMinNum > 9)
    errors.push("Personenanzahl (mindestens) muss zwischen 1 und 9 liegen.");
  if (passengersMax !== "" && (passengersMaxNum < 1 || passengersMaxNum > 9))
    errors.push("Personenanzahl (maximal) muss zwischen 1 und 9 liegen.");
  if (passengersMax !== "" && passengersMin !== "" && passengersMaxNum < passengersMinNum)
    errors.push("Personenanzahl (maximal) darf nicht kleiner als das Minimum sein.");

  const valid = errors.length === 0;

  function handleSubmit() {
    setTouched(true);
    if (!valid) return;
    onSubmit({
      budget_max: budgetNum,
      annual_km: annualKmNum,
      usage_city_percent: cityNum,
      usage_highway_percent: 100 - cityNum,
      passengers_min: passengersMinNum,
      passengers_max: passengersMax ? passengersMaxNum : null,
      body_types: bodyTypes,
      preferred_brands: [...brands, ...splitList(otherBrands)],
      fuel_preferences: fuels,
      gearbox_preferences: gearboxes,
      minimum_year: minYear ? Number(minYear) : null,
      maximum_mileage: maxMileage ? Number(maxMileage) : null,
      must_have_features: mustHave,
      excluded_features: splitList(otherExclusions),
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
            placeholder="z. B. 18000"
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
          />
        </label>

        <label className="form-field">
          <span>Fahrleistung (km/Jahr) *</span>
          <input
            type="number"
            min={0}
            placeholder="z. B. 15000"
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
            placeholder="z. B. 60"
            value={cityPercent}
            onChange={(e) => setCityPercent(e.target.value)}
          />
          <span className="hint">
            Autobahn/Landstraße: {cityPercent !== "" && Number.isFinite(cityNum) ? `${100 - cityNum}%` : "—"}
            {" "}(automatisch)
          </span>
        </label>

        <label className="form-field">
          <span>Personen (inkl. dir), mindestens *</span>
          <input
            type="number"
            min={1}
            max={9}
            placeholder="z. B. 4"
            value={passengersMin}
            onChange={(e) => setPassengersMin(e.target.value)}
          />
        </label>

        <label className="form-field">
          <span>Personen, maximal (optional)</span>
          <input
            type="number"
            min={1}
            max={9}
            placeholder="z. B. 5"
            value={passengersMax}
            onChange={(e) => setPassengersMax(e.target.value)}
          />
          <span className="hint">Leer lassen = auch mehr Sitzplätze sind in Ordnung.</span>
        </label>

        <label className="form-field">
          <span>Geplante Haltedauer (Jahre)</span>
          <input
            type="number"
            min={1}
            max={30}
            placeholder="z. B. 5"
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
        Fahrzeuggröße / Karosserieform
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
        Automarken (optional)
      </div>
      <div className="choice-row">
        {BRANDS.map((b) => (
          <button
            key={b}
            type="button"
            className={`choice-btn ${brands.includes(b) ? "selected" : ""}`}
            onClick={() => setBrands(toggle(brands, b))}
          >
            {brands.includes(b) ? "✓ " : ""}
            {b}
          </button>
        ))}
      </div>
      <label className="form-field" style={{ marginTop: "0.5rem" }}>
        <span>Weitere Marken (optional, mit Komma trennen)</span>
        <input
          placeholder="z. B. Alpina, Lancia"
          value={otherBrands}
          onChange={(e) => setOtherBrands(e.target.value)}
        />
      </label>
      <p className="hint">Nichts ausgewählt = keine Markenpräferenz, alle Marken kommen infrage.</p>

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
      <p className="hint">
        Elektro und Plug-in-Hybrid folgen in einem späteren Schritt (eigene
        Bewertungsregeln für Batterie und Reichweite nötig).
      </p>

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

      <div className="section-label" style={{ marginTop: "1rem" }}>
        Muss-Ausstattung
      </div>
      <EquipmentChecklist selected={mustHave} onChange={setMustHave} />

      <label className="form-field" style={{ marginTop: "1rem" }}>
        <span>Weitere Ausschlusskriterien (optional, mit Komma trennen)</span>
        <input
          placeholder="z. B. Unfallwagen, Re-Import"
          value={otherExclusions}
          onChange={(e) => setOtherExclusions(e.target.value)}
        />
      </label>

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
