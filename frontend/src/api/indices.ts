import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "./queryClient";
import type { IndicesResponse } from "../types/index";

export function useIndices() {
  return useQuery<IndicesResponse>({
    queryKey: ["indices"],
    queryFn: () => apiFetch<IndicesResponse>("/api/indices"),
  });
}
