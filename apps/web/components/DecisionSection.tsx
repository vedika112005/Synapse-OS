"use client";

import * as React from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { motion, AnimatePresence } from "framer-motion";

interface Decision {
    id: string;
    file_name: string;
    timestamp: string;
    decision: string;
    reason: string;
    report_url: string | null;
}

export function DecisionSection() {
    const [decisions, setDecisions] = React.useState<Decision[]>([]);
    const [loading, setLoading] = React.useState(true);

    const apiBase = "http://localhost:8000";

    const fetchDecisions = React.useCallback(async () => {
        try {
            const res = await fetch(`${apiBase}/governance-decisions`);
            if (res.ok) {
                const data = await res.json();
                setDecisions(data);
            }
        } catch (err) {
            console.error("Failed to fetch decisions", err);
        } finally {
            setLoading(false);
        }
    }, []);

    React.useEffect(() => {
        fetchDecisions();
    }, [fetchDecisions]);

    if (loading) {
        return (
            <div className="py-12 flex flex-col items-center justify-center space-y-4">
                <div className="h-10 w-10 border-4 border-slate-200 border-t-slate-900 rounded-full animate-spin"></div>
                <p className="text-sm text-slate-500 font-medium">Loading governance history...</p>
            </div>
        );
    }

    if (decisions.length === 0) {
        return (
            <div className="py-12 text-center bg-slate-50 rounded-2xl border-2 border-dashed border-slate-200">
                <div className="text-4xl mb-4">📜</div>
                <h3 className="text-lg font-bold text-slate-900">No decisions yet</h3>
                <p className="text-slate-500 text-sm mt-1 max-w-xs mx-auto">
                    Uploaded contracts and legal documents will appear here once processed by AI.
                </p>
                <Button
                    variant="ghost"
                    className="mt-6 rounded-xl border border-slate-200"
                    onClick={fetchDecisions}
                >
                    Refresh List
                </Button>
            </div>
        );
    }

    return (
        <div className="space-y-6">
            <div className="flex items-center justify-between mb-2">
                <h2 className="text-lg font-bold text-slate-900">Recent Governance Actions</h2>
                <Button variant="ghost" size="sm" className="text-slate-500 text-xs" onClick={fetchDecisions}>
                    🔄 Sync History
                </Button>
            </div>

            <div className="grid grid-cols-1 gap-4">
                {decisions.map((d) => (
                    <motion.div
                        key={d.id}
                        initial={{ opacity: 0, y: 5 }}
                        animate={{ opacity: 1, y: 0 }}
                    >
                        <Card className="p-6 border-slate-200 shadow-sm relative overflow-hidden group hover:border-slate-300 transition-all">
                            {/* Accent line based on decision */}
                            <div className={`absolute left-0 top-0 bottom-0 w-1 ${d.decision.toLowerCase() === "approved" ? "bg-emerald-500" : "bg-rose-500"
                                }`} />

                            <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
                                <div className="space-y-1 pl-4">
                                    <div className="flex items-center gap-3">
                                        <span className="text-lg">📄</span>
                                        <h3 className="font-bold text-slate-900 truncate max-w-[300px]">{d.file_name}</h3>
                                        <span className="text-[10px] text-slate-400 font-medium whitespace-nowrap">
                                            {new Date(d.timestamp).toLocaleString()}
                                        </span>
                                    </div>
                                    <div className="flex items-center gap-2 mt-1">
                                        <span className={`text-[10px] font-black uppercase tracking-widest px-2 py-0.5 rounded ${d.decision.toLowerCase() === "approved" ? "bg-emerald-100 text-emerald-700" : "bg-rose-100 text-rose-700"
                                            }`}>
                                            {d.decision}
                                        </span>
                                        <p className="text-xs text-slate-500 line-clamp-1 italic">
                                            "{d.reason}"
                                        </p>
                                    </div>
                                </div>

                                <div className="flex items-center gap-3">
                                    {d.report_url && (
                                        <a href={d.report_url} target="_blank" rel="noopener noreferrer">
                                            <Button variant="ghost" size="sm" className="rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-50 flex items-center gap-2">
                                                <span>📥</span> Download Report
                                            </Button>
                                        </a>
                                    )}
                                    <Button variant="ghost" size="sm" className="rounded-xl text-slate-400 opacity-0 group-hover:opacity-100 transition-opacity">
                                        Details
                                    </Button>
                                </div>
                            </div>
                        </Card>
                    </motion.div>
                ))}
            </div>
        </div>
    );
}
