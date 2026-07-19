"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { UserPublic, getMe } from "./auth";

export type AuthStatus = "loading" | "anonymous" | "unverified" | "pending" | "approved";

interface AuthContextValue {
  status: AuthStatus;
  user: UserPublic | null;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  status: "loading",
  user: null,
  refresh: async () => {},
});

function statusFor(user: UserPublic): AuthStatus {
  if (!user.is_email_verified) return "unverified";
  if (!user.is_approved) return "pending";
  return "approved";
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<UserPublic | null>(null);

  const refresh = useCallback(async () => {
    try {
      const me = await getMe();
      setUser(me);
      setStatus(statusFor(me));
    } catch {
      setUser(null);
      setStatus("anonymous");
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return <AuthContext.Provider value={{ status, user, refresh }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  return useContext(AuthContext);
}
