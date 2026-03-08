"use client";

import { motion, AnimatePresence } from "framer-motion";
import { Card } from "@/components/ui/card";

export type ReasoningAgent =
  | "System"
  | "Librarian"
  | "Auditor"
  | "Secretary"
  | "Partner"
  | string;

export interface ReasoningStep {
  agent: ReasoningAgent;
  text: string;
}

const AGENT_DISPLAY: Record<string, { icon: string; label: string }> = {
  System: { icon: "⚙", label: "System" },
  Librarian: { icon: "🔍", label: "Found relevant documents" },
  Auditor: { icon: "⚖️", label: "Checked for policy conflicts" },
  Secretary: { icon: "📝", label: "Generated explanation" },
  Partner: { icon: "🧠", label: "Verified accuracy" },
};

function getAgentDisplay(agent: string) {
  return (
    AGENT_DISPLAY[agent] ?? {
      icon: "⚙",
      label: agent,
    }
  );
}

interface ReasoningSidebarProps {
  steps: ReasoningStep[];
  isSearching?: boolean;
}

export function ReasoningSidebar({ steps, isSearching }: ReasoningSidebarProps) {
  return (
    <Card className="h-full rounded-xl border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Reasoning trace
        </p>
        <p className="mt-1 text-xs text-slate-500">
          How SynapseOS arrived at the answer.
        </p>
      </div>

      {isSearching && steps.length === 0 && (
        <div className="flex flex-col items-center justify-center gap-2 py-8 text-slate-500">
          <span
            className="h-8 w-8 animate-spin rounded-full border-2 border-slate-300 border-t-slate-600"
            aria-hidden
          />
          <p className="text-sm">Analyzing documents...</p>
        </div>
      )}

      <div className="space-y-2">
        <AnimatePresence initial={false}>
          {steps.map((s, idx) => {
            const { icon, label } = getAgentDisplay(s.agent);
            return (
              <motion.div
                key={`${idx}-${s.agent}-${(s.text || "").slice(0, 30)}`}
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -10 }}
                transition={{ duration: 0.16 }}
                className="rounded-xl border border-slate-200 bg-slate-50/80 px-3 py-2.5"
              >
                <div className="flex items-start gap-2">
                  <span className="mt-0.5 shrink-0 text-base" aria-hidden>
                    {icon}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-slate-800">
                      {label}
                    </p>
                    {s.text ? (
                      <p className="mt-0.5 text-xs leading-snug text-slate-600">
                        {s.text}
                      </p>
                    ) : null}
                  </div>
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>

        {!isSearching && !steps.length && (
          <p className="py-4 text-center text-sm text-slate-500">
            Run a search to see the reasoning trace.
          </p>
        )}
      </div>
    </Card>
  );
}
