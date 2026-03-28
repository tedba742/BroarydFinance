import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./queryClient";
import type { ERPResponse } from "../types/erp";

export function useERP() {
  return useQuery<ERPResponse>({
    queryKey: ["erp"],
    queryFn: () => apiFetch<ERPResponse>("/api/erp"),
  });
}
