"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Input } from "@/components/ui/input";

interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  isSearching: boolean;
}

export function SearchBar({
  value,
  onChange,
  onSubmit,
  isSearching
}: SearchBarProps) {
  return (
    <div className="relative">
      <div className="pointer-events-none absolute inset-y-0 left-4 flex items-center text-slate-400">
        <span className="text-sm">⌘K</span>
      </div>
      <Input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") onSubmit();
        }}
        placeholder="Search company knowledge..."
        className="pl-12 pr-44 text-[15px] shadow-lg shadow-slate-900/5"
      />
      <div className="pointer-events-none absolute inset-y-0 right-4 flex items-center text-xs text-slate-400">
        <AnimatePresence mode="wait" initial={false}>
          {isSearching ? (
            <motion.span
              key="searching"
              initial={{ opacity: 0, y: -2 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 2 }}
              transition={{ duration: 0.15 }}
              className="flex items-center gap-2"
            >
              <span
                className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-slate-600"
                aria-hidden
              />
              Searching company knowledge...
            </motion.span>
          ) : (
            <motion.span
              key="hint"
              initial={{ opacity: 0, y: 2 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -2 }}
              transition={{ duration: 0.15 }}
            >
              Press Enter
            </motion.span>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

