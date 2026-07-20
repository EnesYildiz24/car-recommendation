"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/AuthContext";
import { logout } from "@/lib/auth";

function AuthHeader() {
  const { user, refresh } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  async function handleLogout() {
    await logout();
    await refresh();
    router.push("/login");
  }

  const initial = user?.username?.[0]?.toUpperCase() ?? "?";

  return (
    <header className="topnav">
      <div className="topnav-inner">
        <Link href="/" className="topnav-brand">
          Imba Recommender
        </Link>
        <nav className="topnav-links">
          <Link href="/" className={pathname === "/" ? "active" : ""}>
            Modellberater
          </Link>
          <Link href="/inseratpruefer" className={pathname === "/inseratpruefer" ? "active" : ""}>
            Inseratprüfer
          </Link>
          {user?.is_admin && (
            <Link href="/admin/users" className={pathname === "/admin/users" ? "active" : ""}>
              Admin
            </Link>
          )}
        </nav>
        <div className="topnav-user">
          <Link
            href="/saved"
            className={`topnav-icon-link ${pathname === "/saved" ? "active" : ""}`}
            title="Gespeicherte Sitzungen"
            aria-label="Gespeicherte Sitzungen"
          >
            ⭐
          </Link>
          <span className="topnav-avatar">{initial}</span>
          <span className="topnav-username">@{user?.username}</span>
          <button className="ghost-btn" onClick={handleLogout}>
            Logout
          </button>
        </div>
      </div>
    </header>
  );
}

function RequireApproved({ children }: { children: React.ReactNode }) {
  const { status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
    else if (status === "unverified" || status === "pending") router.replace("/account-status");
  }, [status, router]);

  if (status !== "approved") return null;
  return <>{children}</>;
}

export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <AuthHeader />
      <RequireApproved>{children}</RequireApproved>
    </>
  );
}
