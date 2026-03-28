import { QueryClient } from "@tanstack/react-query";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 15,      // 15 minutes
      gcTime: 1000 * 60 * 60,          // 1 hour
      retry: 2,
      refetchOnWindowFocus: false,
    },
  },
});

// With Vite proxy configured, use relative paths so requests go through Vite → backend
export const BASE = "";

export async function apiFetch<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`API error ${res.status}: ${path}`);
  return res.json() as Promise<T>;
}
