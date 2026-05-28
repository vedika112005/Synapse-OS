"use client";

import { motion, AnimatePresence } from "framer-motion";
import { AgentAvatar } from "@/components/AgentAvatar";

type AgentRole = "Librarian" | "Auditor" | "Secretary" | "Partner";

interface TraceStep {
  id: string;
  agent: AgentRole;
  text: string;
  ts: string;
}

interface ReasoningTracePanelProps {
  steps: TraceStep[];
}

export function ReasoningTracePanel({ steps }: ReasoningTracePanelProps) {
  return (
    <aside className="flex h-full w-full flex-col rounded-2xl border border-slate-200 bg-slate-50/80 p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Reasoning trace
          </p>
          <p className="text-xs text-slate-500">
            Live multi-agent thoughts as SynapseOS works.
          </p>
        </div>
      </div>
      <div className="mb-3 flex flex-wrap gap-2">
        <AgentAvatar role="Librarian" />
        <AgentAvatar role="Auditor" />
        <AgentAvatar role="Secretary" />
        <AgentAvatar role="Partner" />
      </div>
      <div className="relative mt-1 flex-1 space-y-2 overflow-y-auto pr-1 text-xs">
        <AnimatePresence initial={false}>
          {steps.map((step) => (
            <motion.div
              key={step.id}
              initial={{ opacity: 0, x: 12 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -12 }}
              transition={{ duration: 0.18 }}
              className="rounded-xl bg-white/80 p-2.5 text-slate-700 shadow-sm ring-1 ring-slate-200/70"
            >
              <div className="mb-1 flex items-center justify-between text-[11px] text-slate-500">
                <span>{step.agent}</span>
                <span>{step.ts}</span>
              </div>
              <p className="text-[12px] leading-relaxed">{step.text}</p>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </aside>
  );
}

