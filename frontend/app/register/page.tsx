"use client";

import Link from "next/link";
import { useState } from "react";
import { ApiError } from "@/lib/api";
import { register } from "@/lib/auth";

export default function RegisterPage() {
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await register(email, username, firstName, lastName, password);
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registrierung fehlgeschlagen.");
    } finally {
      setLoading(false);
    }
  }

  if (done) {
    return (
      <main>
        <div className="page-header">
          <h1>Registrierung erfolgreich</h1>
        </div>
        <div className="card">
          <p>
            Wir haben dir eine Bestätigungs-E-Mail an <b>{email}</b> geschickt. Bitte klicke auf
            den Link darin, danach musst du noch vom Admin freigeschaltet werden, bevor du den
            Imba Recommender nutzen kannst.
          </p>
          <p className="hint" style={{ marginTop: "0.75rem" }}>
            <Link href="/login">Zum Login</Link>
          </p>
        </div>
      </main>
    );
  }

  return (
    <main>
      <div className="page-header">
        <div>
          <h1>Registrieren</h1>
          <p className="subtitle">
            Nach der Registrierung brauchst du eine bestätigte E-Mail-Adresse und eine
            Freischaltung durch den Admin, bevor du den Imba Recommender nutzen kannst.
          </p>
        </div>
      </div>

      <form className="card" onSubmit={handleSubmit}>
        <label className="form-field">
          <span>E-Mail</span>
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="form-field" style={{ marginTop: "0.75rem" }}>
          <span>Benutzername</span>
          <input
            type="text"
            required
            minLength={3}
            maxLength={30}
            pattern="[a-zA-Z0-9_.-]+"
            title="Nur Buchstaben, Zahlen, Punkt, Unterstrich und Bindestrich"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        </label>
        <div style={{ display: "flex", gap: "0.75rem", marginTop: "0.75rem" }}>
          <label className="form-field" style={{ flex: 1 }}>
            <span>Vorname</span>
            <input type="text" required value={firstName} onChange={(e) => setFirstName(e.target.value)} />
          </label>
          <label className="form-field" style={{ flex: 1 }}>
            <span>Nachname</span>
            <input type="text" required value={lastName} onChange={(e) => setLastName(e.target.value)} />
          </label>
        </div>
        <label className="form-field" style={{ marginTop: "0.75rem" }}>
          <span>Passwort (mindestens 10 Zeichen)</span>
          <input
            type="password"
            required
            minLength={10}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {error && (
          <p className="hint error" style={{ marginTop: "0.6rem" }}>
            {error}
          </p>
        )}
        <button type="submit" style={{ marginTop: "0.9rem" }} disabled={loading}>
          {loading ? "Wird registriert…" : "Registrieren"}
        </button>
        <p className="hint" style={{ marginTop: "0.75rem" }}>
          Schon ein Konto? <Link href="/login">Anmelden</Link>
        </p>
      </form>
    </main>
  );
}
