"use client";

import { motion, AnimatePresence } from "framer-motion";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export interface SourceItem {
  file_name: string;
  timestamp_resolved: string;
  drive_link: string;
  pdf_url?: string;
  document_type?: string;
}

interface SourcesListProps {
  sources: SourceItem[];
}

export function SourcesList({ sources }: SourcesListProps) {
  function formatDocType(type?: string) {
    if (!type) return "";
    return type.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }

  return (
    <Card className="rounded-xl border-slate-200 bg-white p-6 shadow-sm">
      <div className="mb-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Sources
        </p>
      </div>

      <div className="space-y-3">
        <AnimatePresence initial={false}>
          {sources.map((s, idx) => (
            <motion.div
              key={`${s.file_name}-${idx}`}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.16, delay: Math.min(idx * 0.03, 0.12) }}
              className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm transition hover:border-slate-300"
            >
              <div className="flex items-center justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <p className="truncate text-sm font-medium text-slate-900">
                      <span className="mr-1" aria-hidden>
                        📄
                      </span>
                      {s.file_name}
                    </p>
                    {s.document_type && (
                      <span className="inline-flex items-center rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 ring-1 ring-inset ring-slate-200">
                        {formatDocType(s.document_type)}
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {s.timestamp_resolved ? `Updated: ${s.timestamp_resolved.slice(0, 10)}` : ""}
                  </p>
                </div>
                <div className="flex gap-2">
                  {s.pdf_url && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() =>
                        window.open(s.pdf_url, "_blank", "noopener,noreferrer")
                      }
                      className="bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border-emerald-100"
                    >
                      PDF
                    </Button>
                  )}
                  {s.drive_link && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() =>
                        window.open(s.drive_link, "_blank", "noopener,noreferrer")
                      }
                    >
                      Drive
                    </Button>
                  )}
                </div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>

        {!sources.length && (
          <p className="text-sm text-slate-500">No sources returned.</p>
        )}
      </div>
    </Card>
  );
}

