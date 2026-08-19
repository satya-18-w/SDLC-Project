"use client";

import * as React from "react";
import { ChevronRight, FileCode2, Folder, FolderOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import type { GeneratedFile } from "@/types/workflow";

interface TreeFolder {
  type: "folder";
  name: string;
  path: string;
  children: TreeNode[];
}

interface TreeFile {
  type: "file";
  name: string;
  path: string;
  file: GeneratedFile;
}

type TreeNode = TreeFolder | TreeFile;

/** Groups a flat `{name}` list (names may contain "/") into a nested
 * folder/file tree - folders first, alphabetical within each level. */
function buildTree(files: GeneratedFile[]): TreeNode[] {
  const root: TreeFolder = { type: "folder", name: "", path: "", children: [] };

  for (const file of files) {
    const parts = file.name.split("/").filter(Boolean);
    let cursor = root;
    for (let i = 0; i < parts.length - 1; i++) {
      const segment = parts[i];
      const path = cursor.path ? `${cursor.path}/${segment}` : segment;
      let next = cursor.children.find(
        (n): n is TreeFolder => n.type === "folder" && n.name === segment,
      );
      if (!next) {
        next = { type: "folder", name: segment, path, children: [] };
        cursor.children.push(next);
      }
      cursor = next;
    }
    const leafName = parts[parts.length - 1] ?? file.name;
    cursor.children.push({ type: "file", name: leafName, path: file.name, file });
  }

  const sortChildren = (node: TreeFolder) => {
    node.children.sort((a, b) => {
      if (a.type !== b.type) return a.type === "folder" ? -1 : 1;
      return a.name.localeCompare(b.name);
    });
    node.children.forEach((child) => child.type === "folder" && sortChildren(child));
  };
  sortChildren(root);
  return root.children;
}

interface FileTreeProps {
  files: GeneratedFile[];
  selectedName?: string | null;
  onSelectFile: (file: GeneratedFile) => void;
  className?: string;
}

export function FileTree({ files, selectedName, onSelectFile, className }: FileTreeProps) {
  const tree = React.useMemo(() => buildTree(files), [files]);

  if (files.length === 0) {
    return (
      <div className={cn("p-4 text-center text-xs text-muted-foreground", className)}>
        No generated files yet.
      </div>
    );
  }

  return (
    <div className={cn("py-1.5", className)}>
      {tree.map((node) => (
        <TreeRow key={node.path} node={node} depth={0} selectedName={selectedName} onSelectFile={onSelectFile} />
      ))}
    </div>
  );
}

function TreeRow({
  node,
  depth,
  selectedName,
  onSelectFile,
}: {
  node: TreeNode;
  depth: number;
  selectedName?: string | null;
  onSelectFile: (file: GeneratedFile) => void;
}) {
  const indent = { paddingLeft: `${10 + depth * 14}px` };

  if (node.type === "file") {
    const active = node.path === selectedName;
    return (
      <button
        onClick={() => onSelectFile(node.file)}
        style={indent}
        className={cn(
          "flex w-full items-center gap-1.5 py-1 pr-2 text-left text-[13px] transition-colors hover:bg-accent",
          active ? "bg-accent font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
        )}
      >
        <FileCode2 className="size-3.5 shrink-0 opacity-70" />
        <span className="truncate">{node.name}</span>
      </button>
    );
  }

  return (
    <Collapsible defaultOpen>
      <CollapsibleTrigger asChild>
        <button
          style={indent}
          className="group flex w-full items-center gap-1.5 py-1 pr-2 text-left text-[13px] font-medium text-foreground transition-colors hover:bg-accent"
        >
          <ChevronRight className="size-3.5 shrink-0 transition-transform group-data-[state=open]:rotate-90" />
          <Folder className="size-3.5 shrink-0 text-muted-foreground group-data-[state=open]:hidden" />
          <FolderOpen className="hidden size-3.5 shrink-0 text-muted-foreground group-data-[state=open]:block" />
          <span className="truncate">{node.name}</span>
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent>
        {node.children.map((child) => (
          <TreeRow
            key={child.path}
            node={child}
            depth={depth + 1}
            selectedName={selectedName}
            onSelectFile={onSelectFile}
          />
        ))}
      </CollapsibleContent>
    </Collapsible>
  );
}

