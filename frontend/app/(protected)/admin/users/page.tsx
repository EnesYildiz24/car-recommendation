"use client";

import { useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/AuthContext";
import { AdminUserView, approveUser, listUsers, revokeUser } from "@/lib/auth";

export default function AdminUsersPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState<AdminUserView[] | null>(null);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  async function load() {
    try {
      setUsers(await listUsers());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Konnte Nutzerliste nicht laden.");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleApprove(id: string) {
    setBusyId(id);
    try {
      await approveUser(id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Freischalten fehlgeschlagen.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleRevoke(id: string) {
    setBusyId(id);
    try {
      await revokeUser(id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sperren fehlgeschlagen.");
    } finally {
      setBusyId(null);
    }
  }

  if (user && !user.is_admin) {
    return (
      <main>
        <p className="card error">Nur für Admins.</p>
      </main>
    );
  }

  return (
    <main>
      <div className="page-header">
        <h1>Nutzerverwaltung</h1>
      </div>

      {error && <p className="card error">{error}</p>}

      <div className="card" style={{ overflowX: "auto" }}>
        <table className="confirm-table">
          <thead>
            <tr>
              <td>Name</td>
              <td>E-Mail</td>
              <td>Verifiziert</td>
              <td>Freigeschaltet</td>
              <td>Admin</td>
              <td>Registriert</td>
              <td></td>
            </tr>
          </thead>
          <tbody>
            {users?.map((u) => (
              <tr key={u.id}>
                <td>
                  {u.first_name} {u.last_name}
                  <br />
                  <span className="hint">@{u.username}</span>
                </td>
                <td>{u.email}</td>
                <td>{u.is_email_verified ? "✓" : "—"}</td>
                <td>{u.is_approved ? "✓" : "—"}</td>
                <td>{u.is_admin ? "✓" : "—"}</td>
                <td>{new Date(u.created_at).toLocaleDateString("de-DE")}</td>
                <td>
                  {!u.is_approved ? (
                    <button
                      className="ghost-btn"
                      disabled={busyId === u.id || !u.is_email_verified}
                      onClick={() => handleApprove(u.id)}
                    >
                      Freischalten
                    </button>
                  ) : (
                    !u.is_admin && (
                      <button className="ghost-btn" disabled={busyId === u.id} onClick={() => handleRevoke(u.id)}>
                        Sperren
                      </button>
                    )
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {users?.length === 0 && <p className="hint">Noch keine Registrierungen.</p>}
      </div>
    </main>
  );
}
