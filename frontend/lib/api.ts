"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Envelope } from "./types";

/** All browser traffic goes through the Next.js proxy, which injects the API key server-side. */
export async function api<T>(path: string, init?: RequestInit): Promise<Envelope<T>> {
  const res = await fetch(`/api/backend${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", "X-Client": "dashboard", ...(init?.headers || {}) },
    cache: "no-store",
  });
  if (res.status === 401 && typeof window !== "undefined" && !path.startsWith("/health")) {
    window.location.href = "/login";
  }
  try {
    return (await res.json()) as Envelope<T>;
  } catch {
    return { data: null, error: { code: "NETWORK", message: `Request failed (${res.status})`, details: [] } };
  }
}

/** Tiny SWR-style hook: fetch, optional polling, manual refresh. */
export function useApi<T>(path: string | null, refreshMs?: number) {
  const [env, setEnv] = useState<Envelope<T> | null>(null);
  const [loading, setLoading] = useState(true);
  const alive = useRef(true);
  const load = useCallback(async () => {
    if (!path) return;
    const r = await api<T>(path).catch(() => ({ data: null, error: { code: "NETWORK", message: "Network error", details: [] } }) as Envelope<T>);
    if (alive.current) { setEnv(r); setLoading(false); }
  }, [path]);
  useEffect(() => {
    alive.current = true;
    setLoading(true);
    load();
    if (!refreshMs) return () => { alive.current = false; };
    const id = setInterval(() => { if (document.visibilityState === "visible") load(); }, refreshMs);
    return () => { alive.current = false; clearInterval(id); };
  }, [load, refreshMs]);
  return { data: env?.data ?? null, error: env?.error ?? null, meta: env?.meta, loading, reload: load };
}
