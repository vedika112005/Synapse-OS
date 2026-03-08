"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { Card } from "@/components/ui/card";

interface AnswerCardProps {
  answer: string;
  status?: string | null;
  trace?: any[];
}

export function AnswerCard({ answer, status, trace }: AnswerCardProps) {
  const getAgentIcon = (agent: string) => {
    switch (agent.toLowerCase()) {
      case "librarian": return "🔍";
      case "auditor": return "🛡️";
      case "secretary": return "✍️";
      case "partner": return "💼";
      default: return "🤖";
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-6"
    >
      {/* The Answer */}
      <Card className="rounded-2xl border-slate-200 bg-white p-8 shadow-xl shadow-slate-200/40 relative overflow-hidden">
        <div className="absolute top-0 left-0 w-1 h-full bg-slate-900"></div>
        <div className="mb-4">
          <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400">
            Engineered Response
          </p>
        </div>
        <p className="whitespace-pre-wrap text-lg leading-relaxed text-slate-800 font-medium">
          {answer || "I'm processing the multi-source data..."}
        </p>
        {status && (
          <div className="mt-6 flex items-center gap-2">
            <span className={`h-2 w-2 rounded-full ${status === 'COMPLETED' ? 'bg-emerald-500' : 'bg-amber-500 animate-pulse'}`}></span>
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">{status}</p>
          </div>
        )}
      </Card>

      {/* Reasoning Trace (The Sidebar / Below) */}
      {trace && trace.length > 0 && (
        <Card className="rounded-2xl border-slate-200 bg-white/60 backdrop-blur-sm p-6 border-dashed">
          <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-4">Reasoning Trace</p>
          <div className="space-y-4">
            {trace.map((t, i) => (
              <div key={i} className="flex gap-3 text-xs">
                <span className="shrink-0">{getAgentIcon(t.agent)}</span>
                <div>
                  <span className="font-bold text-slate-700 capitalize mr-2">{t.agent}:</span>
                  <span className="text-slate-500 italic">[{t.event}]</span>
                  <p className="mt-1 text-slate-600 leading-tight">{t.message}</p>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </motion.div>
  );
}
