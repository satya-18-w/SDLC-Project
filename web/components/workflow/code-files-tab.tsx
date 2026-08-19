"use client";

import * as React from "react";
import { useCodeFiles } from "@/hooks/use-code-files";
import { FileTree } from "@/components/workflow/file-tree";
import { FileViewerDialog } from "@/components/workflow/file-viewer-dialog";

export function CodeFilesTab({ taskId }: { taskId: string }) {
  const { data: files = [], isLoading } = useCodeFiles(taskId);
  const [selectedName, setSelectedName] = React.useState<string | null>(null);

  // Derived fresh from the live query result every render (not a locally
  // frozen copy) - so after a save updates the query cache, the dialog
  // reflects the persisted content automatically.
  const selectedFile = files.find((f) => f.name === selectedName) ?? null;

  return (
    <div className="flex h-full flex-col">
      {isLoading ? (
        <div className="p-4 text-sm text-muted-foreground">Loading files…</div>
      ) : (
        <FileTree
          files={files}
          selectedName={selectedName}
          onSelectFile={(f) => setSelectedName(f.name)}
          className="flex-1 overflow-auto"
        />
      )}
      <FileViewerDialog
        file={selectedFile}
        onOpenChange={(open) => {
          if (!open) setSelectedName(null);
        }}
        taskId={taskId}
      />
    </div>
  );
}
