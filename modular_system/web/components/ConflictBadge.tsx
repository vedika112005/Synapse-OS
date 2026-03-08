\"use client\";

import { motion, AnimatePresence } from \"framer-motion\";
import { cn } from \"@/lib/utils\";

export type TemporalStatus = \"NONE\" | \"TEMPORAL_OVERRIDE\";

interface ConflictBadgeProps {
  status: TemporalStatus;
  fromLabel?: string; // e.g. \"2024 policy\"
  toLabel?: string; // e.g. \"2026 meeting\"
}

export function ConflictBadge({
  status,
  fromLabel = \"2024 policy\",
  toLabel = \"2026 transcript\"
}: ConflictBadgeProps) {
  return (
    <AnimatePresence>
      {status === \"TEMPORAL_OVERRIDE\" && (
        <motion.div
          initial={{ opacity: 0, y: -4 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.18 }}
          className=\"inline-flex items-center gap-2 rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-medium text-red-700\"
        >
          <span className=\"text-[11px] uppercase tracking-wide text-red-500\">
            Temporal override
          </span>
          <span
            className={cn(
              \"rounded px-1.5 py-0.5 text-[11px] font-semibold text-red-600\",
              \"line-through decoration-red-500\"
            )}
          >
            {fromLabel}
          </span>
          <span className=\"rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-600\">
            {toLabel}
          </span>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

