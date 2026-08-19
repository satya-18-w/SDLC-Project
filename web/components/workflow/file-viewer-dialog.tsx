"use client";

import * as React from "react";
import { toast } from "sonner";
import { PencilLine } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { CodeBlock } from "@/components/markdown/code-block";
import { languageFromFilename } from "@/lib/highlight";
import { useSaveCodeFile } from "@/hooks/use-code-files";
import type { GeneratedFile } from "@/types/workflow";

interface FileViewerDialogProps {
  /** The file to show; `null` keeps the dialog closed. */
  file: GeneratedFile | null;
  onOpenChange: (open: boolean) => void;
  taskId: string;
}

export function FileViewerDialog({ file, onOpenChange, taskId }: FileViewerDialogProps) {
  // Radix fully unmounts DialogContent on close, so this local state
  // naturally resets per file with no useEffect sync needed.
  const [mode, setMode] = React.useState<"view" | "edit">("view");
  const [draft, setDraft] = React.useState(file?.content ?? "");
  const save = useSaveCodeFile(taskId);

  const handleEdit = () => {
    setDraft(file?.content ?? "");
    setMode("edit");
  };

  const handleCancel = () => {
    setDraft(file?.content ?? "");
    setMode("view");
  };

  const handleSave = () => {
    if (!file) return;
    save.mutate(
      { filename: file.name, content: draft },
      {
        onSuccess: () => {
          toast.success(`${file.name} saved`);
          setMode("view");
        },
        onError: () => toast.error(`Failed to save ${file.name}`),
      },
    );
  };

  return (
    <Dialog open={Boolean(file)} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[85vh] w-full max-w-3xl flex-col gap-0 p-0">
        <DialogHeader className="border-b px-5 py-4">
          <DialogTitle className="font-mono text-sm font-medium">{file?.name}</DialogTitle>
        </DialogHeader>

        <div className="min-h-0 flex-1 overflow-hidden">
          {mode === "edit" ? (
            <Textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              className="h-full min-h-[400px] max-h-[60vh] resize-none rounded-none border-0 font-mono text-xs leading-relaxed shadow-none focus-visible:ring-0"
              aria-label={`Edit ${file?.name ?? "file"}`}
            />
          ) : (
            // CodeBlock's own scroll region isn't height-bounded by itself -
            // this wrapper is what actually scrolls, not CodeBlock's internals.
            <div className="max-h-[60vh] overflow-y-auto p-4">
              <CodeBlock
                code={file?.content ?? ""}
                language={file ? languageFromFilename(file.name) : undefined}
                filename={file?.name}
              />
            </div>
          )}
        </div>

        <DialogFooter className="border-t px-5 py-4">
          {mode === "view" ? (
            <Button variant="outline" size="sm" onClick={handleEdit}>
              <PencilLine className="size-3.5" /> Edit
            </Button>
          ) : (
            <>
              <Button variant="ghost" size="sm" onClick={handleCancel} disabled={save.isPending}>
                Cancel
              </Button>
              <Button size="sm" onClick={handleSave} disabled={save.isPending}>
                {save.isPending ? "Saving…" : "Save"}
              </Button>
            </>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
