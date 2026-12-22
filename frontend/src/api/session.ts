/**
 * Who is signed in. The access token stays in memory only; the refresh token is an HttpOnly
 * cookie that scripts cannot read. A flag remembers that there may be a session to restore.
 */
import { useSyncExternalStore } from "react";
import { ApiError } from "./client";
import type { components } from "./schema";

type Session = components["schemas"]["Session"];
const FLAG = "parakh-signed-in";
// Access tokens last 15 minutes; ask for a new one a little before that.
const FRESH_MS = 14 * 60 * 1000;

let current: Session | null = null;
let issued = 0;
let refreshing: Promise<void> | null = null;
const listeners = new Set<() => void>();

function set(next: Session | null) {
  current = next;
  issued = next ? Date.now() : 0;
  try {
    if (next) localStorage.setItem(FLAG, "1");
    else localStorage.removeItem(FLAG);
  } catch {
    /* private mode: the session lasts until the page closes */
  }
  listeners.forEach((listener) => listener());
}

async function post(path: string, body?: object): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api/v1/auth/${path}`, {
      method: "POST",
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Could not reach Parakh AI. Check your connection.", "NETWORK", 0);
  }
  if (!response.ok) {
    const reply = await response.json().catch(() => null);
    throw new ApiError(
      reply?.error?.message ?? "Something went wrong.",
      reply?.error?.code ?? "UNKNOWN",
      response.status,
    );
  }
  return response;
}

export async function signIn(mode: "login" | "register", email: string, password: string) {
  set(await (await post(mode, { email, password })).json());
}

export async function signOut() {
  await post("logout");
  set(null);
}

/** Erase the account and everything saved in it. The password is asked for again. */
export async function deleteAccount(password: string) {
  const token = await accessToken();
  let response: Response;
  try {
    response = await fetch("/api/v1/auth/account", {
      method: "DELETE",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ password }),
    });
  } catch {
    throw new ApiError("Could not reach Parakh AI. Check your connection.", "NETWORK", 0);
  }
  if (!response.ok) {
    const reply = await response.json().catch(() => null);
    throw new ApiError(
      reply?.error?.message ?? "Something went wrong.",
      reply?.error?.code ?? "UNKNOWN",
      response.status,
    );
  }
  set(null);
}

/** Whether someone signed in here before, so there may be a session to restore. */
export function maySignIn(): boolean {
  try {
    return current !== null || localStorage.getItem(FLAG) === "1";
  } catch {
    return current !== null;
  }
}

/** Get a new access token from the refresh cookie. Concurrent callers share one request. */
function refresh(): Promise<void> {
  refreshing ??= post("refresh")
    .then(async (response) => set(await response.json()))
    .catch((error: ApiError) => {
      if (error.status === 401) set(null);
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

/** The token to send with a request, or null when nobody is signed in. */
export async function accessToken(): Promise<string | null> {
  if (maySignIn() && Date.now() - issued > FRESH_MS) await refresh();
  return current?.access_token ?? null;
}

export function useSession(): Session | null {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      if (!current && maySignIn()) void refresh();
      return () => listeners.delete(listener);
    },
    () => current,
  );
}
