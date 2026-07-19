"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { verifyEmail } from "@/lib/auth";

function VerifyEmailInner() {
  const token = useSearchParams().get("token");
  const [state, setState] = useState<"loading" | "ok" | "error">("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) {
      setState("error");
      setError("Kein Bestätigungs-Token in der URL gefunden.");
      return;
    }
    verifyEmail(token)
      .then(() => setState("ok"))
      .catch((err) => {
        setState("error");
        setError(err instanceof ApiError ? err.message : "Bestätigung fehlgeschlagen.");
      });
  }, [token]);

  return (
    <main>
      <div className="page-header">
        <h1>E-Mail-Bestätigung</h1>
      </div>
      <div className="card">
        {state === "loading" && (
          <p>
            <span className="spinner muted" /> Wird geprüft…
          </p>
        )}
        {state === "ok" && (
          <>
            <p>Deine E-Mail-Adresse ist bestätigt.</p>
            <p className="hint" style={{ marginTop: "0.6rem" }}>
              Falls dein Konto noch nicht vom Admin freigeschaltet ist, kannst du dich schon
              einloggen und siehst den Status dort. <Link href="/login">Zum Login</Link>
            </p>
          </>
        )}
        {state === "error" && (
          <>
            <p className="error">{error}</p>
            <p className="hint" style={{ marginTop: "0.6rem" }}>
              <Link href="/login">Zum Login</Link>
            </p>
          </>
        )}
      </div>
    </main>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={null}>
      <VerifyEmailInner />
    </Suspense>
  );
}
