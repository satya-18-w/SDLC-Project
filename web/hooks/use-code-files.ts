"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api";
import type { GeneratedFile } from "@/types/workflow";

/** Generated files parsed from `state.code_generated` (docs/API.md's
 * `GET /workflow/{id}/files`). Radix `TabsContent` unmounts inactive panels,
 * so this only fires once the "Files" tab is actually opened. */
export function useCodeFiles(taskId: string | null) {
  return useQuery<GeneratedFile[]>({
    queryKey: ["code-files", taskId],
    queryFn: () => api.listCodeFiles(taskId!),
    enabled: Boolean(taskId),
  });
}

export function useSaveCodeFile(taskId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ filename, content }: { filename: string; content: string }) =>
      api.saveCodeFile(taskId!, filename, content),
    onSuccess: (files) => {
      queryClient.setQueryData(["code-files", taskId], files);
    },
  });
}
