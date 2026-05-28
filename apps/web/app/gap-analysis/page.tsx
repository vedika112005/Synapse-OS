"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { motion } from "framer-motion";

const API_BASE = "http://localhost:8000";

interface GapItem {
    name: string;
    status: "covered" | "missing";
    matchedFile: string | null;
}

interface CategoryData {
    category: string;
    icon: string;
    priority: string;
    expected: GapItem[];
    covered: number;
    total: number;
}

interface GapAnalysis {
    coverage_score: number;
    total_expected: number;
    total_covered: number;
    total_gaps: number;
    categories: Record<string, CategoryData>;
    recommendations: Array<{
        document: string;
        category: string;
        priority: string;
    }>;
}

const CATEGORY_ICONS: Record<string, string> = {
    people: "👥",
    legal: "⚖️",
    finance: "💰",
    security: "🔒",
    engineering: "⚙️",
    marketing: "📢",
};

const PRIORITY_STYLES: Record<string, { bg: string; text: string; border: string; badge: string }> = {
    critical: { bg: "bg-rose-50", text: "text-rose-700", border: "border-rose-200", badge: "bg-rose-100 text-rose-700" },
    high: { bg: "bg-amber-50", text: "text-amber-700", border: "border-amber-200", badge: "bg-amber-100 text-amber-700" },
    medium: { bg: "bg-blue-50", text: "text-blue-700", border: "border-blue-200", badge: "bg-blue-100 text-blue-700" },
};

function CoverageGauge({ score }: { score: number }) {
    const width = 280;
    const height = 160;
    const innerRadius = 80;
    const outerRadius = 100;
    const cx = width / 2;
    const cy = height - 10;

    // Arc from 180 deg to 0 deg (bottom half)
    const startAngle = Math.PI; // 180 degrees
    const endAngle = 0;
    const scoreAngle = startAngle - (score / 100) * Math.PI;

    const arcPath = (radius: number, start: number, end: number) => {
        const x1 = cx + radius * Math.cos(start);
        const y1 = cy + radius * Math.sin(start);
        const x2 = cx + radius * Math.cos(end);
        const y2 = cy + radius * Math.sin(end);
        const largeArc = Math.abs(end - start) > Math.PI ? 1 : 0;
        return `M ${x1} ${y1} A ${radius} ${radius} 0 ${largeArc} 0 ${x2} ${y2}`;
    };

    const getColor = () => {
        if (score >= 80) return "#10b981";
        if (score >= 60) return "#3b82f6";
        if (score >= 40) return "#f59e0b";
        return "#ef4444";
    };

    return (
        <svg viewBox={`0 0 ${width} ${height}`} className="w-72 mx-auto">
            {/* Background arc */}
            <path d={arcPath(outerRadius, startAngle, endAngle)} fill="none" stroke="#e2e8f0" strokeWidth="20" strokeLinecap="round" />
            {/* Score arc */}
            <motion.path
                d={arcPath(outerRadius, startAngle, scoreAngle)}
                fill="none"
                stroke={getColor()}
                strokeWidth="20"
                strokeLinecap="round"
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 1.5, ease: "easeOut" }}
            />
            {/* Score text */}
            <text x={cx} y={cy - 30} textAnchor="middle" fontSize="36" fontWeight="900" fill={getColor()}>
                {score}%
            </text>
            <text x={cx} y={cy - 8} textAnchor="middle" fontSize="10" fontWeight="700" fill="#94a3b8" letterSpacing="3">
                COVERAGE
            </text>
        </svg>
    );
}

export default function GapAnalysisPage() {
    const [data, setData] = useState<GapAnalysis | null>(null);
    const [loading, setLoading] = useState(true);
    const [expandedCategory, setExpandedCategory] = useState<string | null>(null);
    const router = useRouter();

    useEffect(() => {
        const token = localStorage.getItem("token");
        if (!token) { router.push("/login"); return; }

        fetch(`${API_BASE}/gap-analysis`, {
            headers: { Authorization: `Bearer ${token}` },
        })
            .then(res => res.json())
            .then(d => { setData(d); setLoading(false); })
            .catch(() => setLoading(false));
    }, [router]);

    if (loading) {
        return (
            <main className="flex min-h-screen items-center justify-center bg-slate-50">
                <div className="flex flex-col items-center gap-4">
                    <div className="h-12 w-12 relative">
                        <div className="absolute inset-0 rounded-full border-4 border-slate-100"></div>
                        <div className="absolute inset-0 rounded-full border-4 border-slate-900 border-t-transparent animate-spin"></div>
                    </div>
                    <p className="text-sm text-slate-500 font-medium">Scanning knowledge gaps...</p>
                </div>
            </main>
        );
    }

    if (!data) {
        return (
            <main className="flex min-h-screen items-center justify-center bg-slate-50">
                <p className="text-slate-500">Failed to load gap analysis.</p>
            </main>
        );
    }

    const sortedCategories = Object.values(data.categories).sort((a, b) => {
        const priority = { critical: 0, high: 1, medium: 2 };
        return (priority[a.priority as keyof typeof priority] || 3) - (priority[b.priority as keyof typeof priority] || 3);
    });

    return (
        <main className="min-h-screen bg-slate-50 px-6 lg:px-12 py-10">
            <div className="max-w-6xl mx-auto">
                {/* Header */}
                <motion.header
                    initial={{ opacity: 0, y: -20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center justify-between mb-10"
                >
                    <div>
                        <h1 className="text-2xl font-black tracking-tight text-slate-900 flex items-center gap-3">
                            <span className="h-8 w-8 bg-gradient-to-br from-amber-500 to-rose-500 rounded-lg flex items-center justify-center text-white text-sm">
                                GA
                            </span>
                            Smart Gap Analysis
                        </h1>
                        <p className="text-sm text-slate-500 mt-1">
                            AI-powered identification of missing knowledge areas in your organization
                        </p>
                    </div>
                    <div className="flex items-center gap-3">
                        <Link href="/knowledge-graph"><Button variant="ghost" className="rounded-xl text-slate-500">Knowledge Graph</Button></Link>
                        <Link href="/analytics"><Button variant="ghost" className="rounded-xl text-slate-500">Analytics</Button></Link>
                        <Link href="/"><Button variant="ghost" className="rounded-xl text-slate-500">Dashboard</Button></Link>
                    </div>
                </motion.header>

                {/* Coverage Score + Summary */}
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-10">
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.1 }}
                    >
                        <Card className="p-6 rounded-2xl border-slate-100 flex flex-col items-center">
                            <CoverageGauge score={data.coverage_score} />
                            <p className="text-xs text-slate-400 font-medium mt-2">
                                {data.coverage_score >= 80 ? "Your knowledge base is well-covered" :
                                    data.coverage_score >= 50 ? "Several areas need attention" :
                                        "Significant gaps detected"}
                            </p>
                        </Card>
                    </motion.div>

                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.2 }}
                        className="lg:col-span-2 grid grid-cols-3 gap-4"
                    >
                        <Card className="p-5 rounded-2xl border-slate-100 flex flex-col justify-center">
                            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400">Expected</p>
                            <p className="text-3xl font-black text-slate-900 mt-1">{data.total_expected}</p>
                            <p className="text-[10px] text-slate-400 mt-1">Enterprise standard docs</p>
                        </Card>
                        <Card className="p-5 rounded-2xl border-emerald-100 bg-emerald-50/30 flex flex-col justify-center">
                            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-emerald-500">Covered</p>
                            <p className="text-3xl font-black text-emerald-700 mt-1">{data.total_covered}</p>
                            <p className="text-[10px] text-emerald-500 mt-1">Documents found</p>
                        </Card>
                        <Card className="p-5 rounded-2xl border-rose-100 bg-rose-50/30 flex flex-col justify-center">
                            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-rose-500">Gaps</p>
                            <p className="text-3xl font-black text-rose-700 mt-1">{data.total_gaps}</p>
                            <p className="text-[10px] text-rose-500 mt-1">Missing documents</p>
                        </Card>
                    </motion.div>
                </div>

                {/* Category Breakdown */}
                <div className="space-y-4 mb-10">
                    <h2 className="text-[10px] font-bold uppercase tracking-[0.3em] text-slate-400 mb-4">Knowledge Categories</h2>
                    {sortedCategories.map((cat, catIdx) => {
                        const styles = PRIORITY_STYLES[cat.priority] || PRIORITY_STYLES.medium;
                        const isExpanded = expandedCategory === cat.category;
                        const pct = cat.total > 0 ? Math.round((cat.covered / cat.total) * 100) : 0;

                        return (
                            <motion.div
                                key={cat.category}
                                initial={{ opacity: 0, y: 20 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: 0.3 + catIdx * 0.05 }}
                            >
                                <Card
                                    className={`rounded-2xl border overflow-hidden transition-all cursor-pointer hover:shadow-md ${isExpanded ? "shadow-lg" : ""}`}
                                    onClick={() => setExpandedCategory(isExpanded ? null : cat.category)}
                                >
                                    {/* Category Header */}
                                    <div className="p-5 flex items-center justify-between">
                                        <div className="flex items-center gap-4">
                                            <span className="text-2xl">{CATEGORY_ICONS[cat.icon] || "📋"}</span>
                                            <div>
                                                <div className="flex items-center gap-2">
                                                    <h3 className="font-bold text-slate-900">{cat.category}</h3>
                                                    <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider ${styles.badge}`}>
                                                        {cat.priority}
                                                    </span>
                                                </div>
                                                <p className="text-xs text-slate-400 mt-0.5">
                                                    {cat.covered} of {cat.total} documents covered
                                                </p>
                                            </div>
                                        </div>
                                        <div className="flex items-center gap-4">
                                            {/* Mini progress bar */}
                                            <div className="hidden md:flex items-center gap-3 w-48">
                                                <div className="flex-1 h-2 rounded-full bg-slate-100 overflow-hidden">
                                                    <motion.div
                                                        className={`h-full rounded-full ${pct >= 80 ? "bg-emerald-500" : pct >= 50 ? "bg-blue-500" : pct > 0 ? "bg-amber-500" : "bg-rose-400"}`}
                                                        initial={{ width: 0 }}
                                                        animate={{ width: `${pct}%` }}
                                                        transition={{ duration: 0.8, delay: 0.4 + catIdx * 0.05 }}
                                                    />
                                                </div>
                                                <span className="text-sm font-bold text-slate-700 w-10 text-right">{pct}%</span>
                                            </div>
                                            <span className={`text-sm transition-transform ${isExpanded ? "rotate-180" : ""}`}>▼</span>
                                        </div>
                                    </div>

                                    {/* Expanded Details */}
                                    {isExpanded && (
                                        <motion.div
                                            initial={{ height: 0, opacity: 0 }}
                                            animate={{ height: "auto", opacity: 1 }}
                                            className="px-5 pb-5 border-t border-slate-100"
                                        >
                                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-4">
                                                {cat.expected.map((item, i) => (
                                                    <div
                                                        key={i}
                                                        className={`flex items-center gap-3 p-3 rounded-xl border ${item.status === "covered"
                                                                ? "bg-emerald-50/50 border-emerald-100"
                                                                : "bg-rose-50/50 border-rose-100"
                                                            }`}
                                                    >
                                                        <span className={`h-6 w-6 rounded-full flex items-center justify-center text-xs font-bold ${item.status === "covered"
                                                                ? "bg-emerald-500 text-white"
                                                                : "bg-rose-200 text-rose-600"
                                                            }`}>
                                                            {item.status === "covered" ? "✓" : "!"}
                                                        </span>
                                                        <div className="flex-1">
                                                            <p className={`text-sm font-medium ${item.status === "covered" ? "text-emerald-800" : "text-rose-800"
                                                                }`}>
                                                                {item.name}
                                                            </p>
                                                            {item.matchedFile && (
                                                                <p className="text-[10px] text-emerald-500 mt-0.5 truncate">
                                                                    Matched: {item.matchedFile}
                                                                </p>
                                                            )}
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        </motion.div>
                                    )}
                                </Card>
                            </motion.div>
                        );
                    })}
                </div>

                {/* Priority Recommendations */}
                {data.recommendations.length > 0 && (
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.8 }}
                    >
                        <Card className="rounded-2xl border-slate-200 p-6 mb-8">
                            <div className="flex items-center gap-3 mb-6">
                                <span className="h-8 w-8 bg-rose-100 rounded-lg flex items-center justify-center text-rose-600 text-sm font-bold">!</span>
                                <div>
                                    <h3 className="font-bold text-slate-900">Priority Recommendations</h3>
                                    <p className="text-xs text-slate-400">Documents you should create or upload first</p>
                                </div>
                            </div>
                            <div className="space-y-2">
                                {data.recommendations.map((rec, i) => {
                                    const styles = PRIORITY_STYLES[rec.priority] || PRIORITY_STYLES.medium;
                                    return (
                                        <div key={i} className="flex items-center gap-3 p-3 rounded-xl bg-slate-50 border border-slate-100">
                                            <span className="text-sm font-black text-slate-300 w-6">#{i + 1}</span>
                                            <div className="flex-1">
                                                <p className="text-sm font-semibold text-slate-900">{rec.document}</p>
                                                <p className="text-[10px] text-slate-400">{rec.category}</p>
                                            </div>
                                            <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider ${styles.badge}`}>
                                                {rec.priority}
                                            </span>
                                        </div>
                                    );
                                })}
                            </div>
                        </Card>
                    </motion.div>
                )}

                <footer className="pt-4 pb-8 text-center text-slate-400 text-xs">
                    &copy; 2026 SynapseOS Gap Analysis &bull; Powered by Multi-Agent Reasoning
                </footer>
            </div>
        </main>
    );
}
