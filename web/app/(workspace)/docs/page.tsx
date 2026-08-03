"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { BookOpen } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Markdown } from "@/components/markdown/markdown";

const DOCS = `# VelaFlow Platform

VelaFlow is an **AI-native SDLC automation platform**. You describe a software
project and a team of autonomous agents plans, designs, builds, reviews,
secures, tests and deploys it — with a **human-in-the-loop approval** at every
meaningful decision gate.

## How it works

1. **Describe** your project in natural language.
2. **Plan** — the Planner agent distills requirements for your approval.
3. **Design** — requirements become user stories and architecture documents.
4. **Build** — the Code agent writes production-ready source code.
5. **Verify** — code, security and test-case reviews run sequentially.
6. **Deliver** — the pipeline ships and generates downloadable artifacts.

## The pipeline

| Stage | What happens | Human gate |
| --- | --- | --- |
| Requirements | Brief distilled into a requirements list | Approve / edit |
| User Stories | Requirements broken into testable stories | Approve / iterate |
| Design | Functional + technical design documents | Approve / iterate |
| Code Generation | Application source code written | — |
| Code Review | Automated quality review of the code | Approve / fix |
| Security Review | Dependency and vulnerability scanning | Approve / patch |
| QA & Testing | Test cases written and executed | Approve / retest |
| Deployment | Environment provisioning + release | — |

## Agents

- **Planner** — orchestrates the end-to-end pipeline.
- **Story** — turns requirements into user stories.
- **Design** — produces functional and technical design.
- **Code** — implements the application.
- **Review** — your approval touchpoint in the loop.
- **Security** — scans dependencies and threats.
- **QA** — writes and runs the test suite.
- **Deploy** — ships and reports on the release.

## Feedback loops

At any review gate you can **approve**, **request changes** or **edit** the
artifact directly. The workflow resumes automatically — no dialog boxes, no
interruptions, just a natural conversational review flow.

## Extensibility (roadmap)

The UI is designed to grow into deep agents, MCP servers, GitHub sync,
Docker execution, Kubernetes orchestration and observability without a
redesign. These capabilities are on the roadmap and are **not** live yet.
`;

export default function DocsPage() {
  return (
    <AppShell>
      <div className="h-full overflow-y-auto">
        <div className="mx-auto max-w-3xl px-5 py-8 lg:px-8">
          <div className="flex items-center gap-2">
            <BookOpen className="size-5 text-primary" />
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">Documentation</h1>
          </div>
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-6 rounded-2xl border bg-card p-6 sm:p-8"
          >
            <Markdown content={DOCS} />
          </motion.div>
        </div>
      </div>
    </AppShell>
  );
}
