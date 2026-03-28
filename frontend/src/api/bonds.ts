import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./queryClient";
import type { BondsResponse, YieldCurveResponse } from "../types/bond";

export function useBonds() {
  return useQuery<BondsResponse>({
    queryKey: ["bonds"],
    queryFn: () => apiFetch<BondsResponse>("/api/bonds"),
  });
}

export function useYieldCurve(country: "US" | "EU" | "SE") {
  return useQuery<YieldCurveResponse>({
    queryKey: ["yield-curve", country],
    queryFn: () => apiFetch<YieldCurveResponse>(`/api/yield-curve/${country}`),
  });
}
