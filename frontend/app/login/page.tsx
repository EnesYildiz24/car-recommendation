"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";
import { login } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const user = await login(email, password);
      await refresh();
      if (user.is_email_verified && user.is_approved) {
        router.push("/");
      } else {
        router.push("/account-status");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Login fehlgeschlagen.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <div className="page-header">
        <div>
          <h1>Anmelden</h1>
          <p className="subtitle">Imba Recommender ist nur für freigeschaltete Konten nutzbar.</p>
        </div>
      </div>

      <form className="card" onSubmit={handleSubmit}>
        <label className="form-field">
          <span>E-Mail</span>
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="form-field" style={{ marginTop: "0.75rem" }}>
          <span>Passwort</span>
          <input
            type="password"
            required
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
          {loading ? "Wird geprüft…" : "Anmelden"}
        </button>
        <p className="hint" style={{ marginTop: "0.75rem" }}>
          Noch kein Konto? <Link href="/register">Registrieren</Link>
        </p>
      </form>
    </main>
  );
}
