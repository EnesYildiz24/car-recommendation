"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";
import { resendVerification } from "@/lib/auth";

export default function AccountStatusPage() {
  const router = useRouter();
  const { status, user } = useAuth();
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState("");

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
    if (status === "approved") router.replace("/");
  }, [status, router]);

  async function handleResend() {
    setResendState("sending");
    setError("");
    try {
      await resendVerification();
      setResendState("sent");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Konnte nicht erneut senden.");
      setResendState("idle");
    }
  }

  if (status === "loading" || status === "anonymous" || status === "approved") {
    return null;
  }

  return (
    <main>
      <div className="page-header">
        <h1>Konto-Status</h1>
      </div>
      <div className="card">
        <p className="hint" style={{ marginBottom: "0.75rem" }}>
          Angemeldet als {user?.email}
        </p>

        {status === "unverified" && (
          <>
            <p>Bitte bestätige deine E-Mail-Adresse über den Link, den wir dir geschickt haben.</p>
            <button
              className="ghost-btn"
              style={{ marginTop: "0.75rem" }}
              disabled={resendState === "sending"}
              onClick={handleResend}
            >
              {resendState === "sending" ? "Wird gesendet…" : "Bestätigungs-E-Mail erneut senden"}
            </button>
            {resendState === "sent" && (
              <p className="hint" style={{ marginTop: "0.5rem" }}>
                E-Mail wurde erneut versendet.
              </p>
            )}
            {error && (
              <p className="hint error" style={{ marginTop: "0.5rem" }}>
                {error}
              </p>
            )}
          </>
        )}

        {status === "pending" && (
          <p>
            Deine E-Mail-Adresse ist bestätigt. Dein Konto muss jetzt noch vom Admin freigeschaltet
            werden — das kann etwas dauern. Du bekommst hier automatisch Zugriff, sobald das
            passiert ist (einfach die Seite neu laden).
          </p>
        )}
      </div>
    </main>
  );
}
