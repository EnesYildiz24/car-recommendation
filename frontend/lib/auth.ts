const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

import { ApiError } from "./api";

export interface UserPublic {
  id: string;
  email: string;
  username: string;
  first_name: string;
  last_name: string;
  is_email_verified: boolean;
  is_approved: boolean;
  is_admin: boolean;
  created_at: string;
}

export interface AdminUserView extends UserPublic {
  approved_at: string | null;
}

async function authPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", "X-Imba-CSRF": "1" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    const detail = data?.detail;
    if (typeof detail === "string") throw new ApiError(res.status, detail);
    if (detail && typeof detail === "object") {
      throw new ApiError(res.status, detail.message ?? `API-Fehler ${res.status}`, detail.reason);
    }
    throw new ApiError(res.status, `API-Fehler ${res.status}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

async function authGet<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { credentials: "include", cache: "no-store" });
  if (!res.ok) throw new ApiError(res.status, `API-Fehler ${res.status}`);
  return res.json();
}

export function register(
  email: string,
  username: string,
  firstName: string,
  lastName: string,
  password: string
): Promise<{ message: string }> {
  return authPost("/api/auth/register", {
    email,
    username,
    first_name: firstName,
    last_name: lastName,
    password,
  });
}

export function login(email: string, password: string): Promise<UserPublic> {
  return authPost("/api/auth/login", { email, password });
}

export function logout(): Promise<void> {
  return authPost("/api/auth/logout", {});
}

export function getMe(): Promise<UserPublic> {
  return authGet("/api/auth/me");
}

export function verifyEmail(token: string): Promise<{ message: string }> {
  return authPost("/api/auth/verify-email", { token });
}

export function resendVerification(): Promise<{ message: string }> {
  return authPost("/api/auth/resend-verification", {});
}

export function listUsers(): Promise<AdminUserView[]> {
  return authGet("/api/admin/users");
}

export function approveUser(userId: string): Promise<AdminUserView> {
  return authPost(`/api/admin/users/${userId}/approve`, {});
}

export function revokeUser(userId: string): Promise<AdminUserView> {
  return authPost(`/api/admin/users/${userId}/revoke`, {});
}
