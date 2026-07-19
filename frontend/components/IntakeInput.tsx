"use client";

import { useEffect, useState } from "react";
import type { InputHint } from "@/lib/api";

export default function IntakeInput({
  hint,
  disabled,
  onSubmit,
}: {
  hint: InputHint;
  disabled: boolean;
  onSubmit: (text: string) => void;
}) {
  const [text, setText] = useState("");
  const [number, setNumber] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  // Welche Option zuletzt geklickt wurde — zeigt den Spinner gezielt an ihr,
  // statt nur alle Buttons stumpf auszugrauen ("hat mein Klick gewirkt?").
  const [pending, setPending] = useState<string | null>(null);

  // Bei jeder neuen Frage die lokale Auswahl zurücksetzen.
  useEffect(() => {
    setText("");
    setNumber("");
    setSelected([]);
    setPending(null);
  }, [hint]);

  function toggle(option: string) {
    if (hint.kind === "single_choice") {
      setPending(option);
      onSubmit(option);
      return;
    }
    setSelected((prev) =>
      prev.includes(option) ? prev.filter((o) => o !== option) : [...prev, option]
    );
  }

  function submitMultiChoice() {
    setPending("__multi__");
    onSubmit(selected.length ? selected.join(", ") : "keine Präferenz");
  }

  if (hint.kind === "number") {
    const submit = () => {
      if (!number.trim()) return;
      onSubmit(hint.unit ? `${number} ${hint.unit}` : number);
    };
    return (
      <div className="chat-input">
        <input
          type="number"
          inputMode="decimal"
          value={number}
          onChange={(e) => setNumber(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          min={hint.min_value ?? undefined}
          max={hint.max_value ?? undefined}
          placeholder={hint.unit ? `Zahl in ${hint.unit}…` : "Zahl…"}
          disabled={disabled}
          autoFocus
        />
        <button onClick={submit} disabled={disabled || !number.trim()}>
          {disabled ? <span className="spinner" /> : "Senden"}
        </button>
      </div>
    );
  }

  if (hint.kind === "single_choice") {
    return (
      <div className="choice-row">
        {hint.options.map((option) => (
          <button
            key={option}
            className={`choice-btn ${option === pending ? "pending" : ""}`}
            onClick={() => toggle(option)}
            disabled={disabled}
          >
            {option === pending && <span className="spinner" />}
            {option}
          </button>
        ))}
      </div>
    );
  }

  if (hint.kind === "multi_choice") {
    return (
      <div className="choice-row">
        {hint.options.map((option) => (
          <button
            key={option}
            className={`choice-btn ${selected.includes(option) ? "selected" : ""}`}
            onClick={() => toggle(option)}
            disabled={disabled}
          >
            {selected.includes(option) ? "✓ " : ""}
            {option}
          </button>
        ))}
        <button onClick={submitMultiChoice} disabled={disabled}>
          {disabled ? <span className="spinner" /> : "Weiter"}
        </button>
      </div>
    );
  }

  // Fallback: Freitext.
  const submit = () => {
    if (!text.trim()) return;
    onSubmit(text.trim());
  };
  return (
    <div className="chat-input">
      <input
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && submit()}
        placeholder="Deine Antwort…"
        disabled={disabled}
        autoFocus
      />
      <button onClick={submit} disabled={disabled || !text.trim()}>
        {disabled ? <span className="spinner" /> : "Senden"}
      </button>
    </div>
  );
}
