"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { motion } from "framer-motion";

const API_BASE = "http://localhost:8000";

interface Analytics {
    trust_score: number;
    trust_grade: string;
    knowledge_base: {
        total_chunks: number;
        unique_documents: number;
        superseded_chunks: number;
        active_chunks: number;
        document_types: Record<string, number>;
    };
    governance: {
        total_submissions: number;
        approved: number;
        rejected: number;
        pending: number;
        approval_rate: number;
    };
    department_stats: Array<{
        department: string;
        total_uploads: number;
        approved: number;
        rejected: number;
        pending: number;
    }>;
    top_contributors: Array<{
        uploaded_by: string;
        total_uploads: number;
        approved: number;
        rejected: number;
    }>;
    activity_timeline: Array<{
        timestamp: string;
        user_email: string;
        event_type: string;
        details: string;
    }>;
    upload_trend: Array<{
        day: string;
        uploads: number;
    }>;
    users: {
        total: number;
        admins: number;
        contributors: number;
    };
}

function TrustScoreGauge({ score, grade }: { score: number; grade: string }) {
    const circumference = 2 * Math.PI * 70;
    const offset = circumference - (score / 100) * circumference;

    const getColor = () => {
        if (score >= 90) return { stroke: "#10b981", bg: "from-emerald-500/10 to-emerald-500/5", text: "text-emerald-600" };
        if (score >= 75) return { stroke: "#3b82f6", bg: "from-blue-500/10 to-blue-500/5", text: "text-blue-600" };
        if (score >= 60) return { stroke: "#f59e0b", bg: "from-amber-500/10 to-amber-500/5", text: "text-amber-600" };
        return { stroke: "#ef4444", bg: "from-rose-500/10 to-rose-500/5", text: "text-rose-600" };
    };

    const colors = getColor();

    return (
        <div className={`relative flex flex-col items-center justify-center p-8 rounded-3xl bg-gradient-to-br ${colors.bg} border border-white/20`}>
            <svg viewBox="0 0 160 160" className="w-40 h-40 -rotate-90">
                <circle cx="80" cy="80" r="70" stroke="#e2e8f0" strokeWidth="8" fill="none" />
                <motion.circle
                    cx="80" cy="80" r="70"
                    stroke={colors.stroke}
                    strokeWidth="8"
                    fill="none"
                    strokeLinecap="round"
                    initial={{ strokeDashoffset: circumference }}
                    animate={{ strokeDashoffset: offset }}
                    transition={{ duration: 1.5, ease: "easeOut" }}
                    strokeDasharray={circumference}
                />
            </svg>
            <div className="absolute flex flex-col items-center">
                <motion.span
                    className={`text-4xl font-black ${colors.text}`}
                    initial={{ opacity: 0, scale: 0.5 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: 0.5, duration: 0.5 }}
                >
                    {score}
                </motion.span>
                <span className="text-[10px] font-bold uppercase tracking-[0.3em] text-slate-400">Trust Score</span>
            </div>
            <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 1 }}
                className="mt-4 flex items-center gap-2"
            >
                <span className={`text-2xl font-black ${colors.text}`}>{grade}</span>
                <span className="text-xs text-slate-400 font-medium">
                    {score >= 90 ? "Exceptional" : score >= 75 ? "Healthy" : score >= 60 ? "Needs Attention" : "Critical"}
                </span>
            </motion.div>
        </div>
    );
}

function StatCard({ label, value, icon, color, delay = 0 }: { label: string; value: string | number; icon: string; color: string; delay?: number }) {
    return (
        <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay }}
        >
            <Card className="p-5 rounded-2xl border-slate-100 hover:shadow-lg transition-shadow relative overflow-hidden group">
                <div className={`absolute top-0 right-0 w-20 h-20 rounded-bl-[60px] ${color} opacity-[0.07] group-hover:opacity-[0.12] transition-opacity`}></div>
                <div className="flex items-start justify-between">
                    <div>
                        <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400">{label}</p>
                        <p className="text-2xl font-black text-slate-900 mt-1">{value}</p>
                    </div>
                    <span className="text-2xl opacity-60">{icon}</span>
                </div>
            </Card>
        </motion.div>
    );
}

function MiniBar({ label, value, max, color }: { label: string; value: number; max: number; color: string }) {
    const pct = max > 0 ? (value / max) * 100 : 0;
    return (
        <div className="flex items-center gap-3 py-2">
            <span className="text-xs font-medium text-slate-600 w-24 truncate capitalize">{label}</span>
            <div className="flex-1 h-2.5 rounded-full bg-slate-100 overflow-hidden">
                <motion.div
                    className={`h-full rounded-full ${color}`}
                    initial={{ width: 0 }}
                    animate={{ width: `${pct}%` }}
                    transition={{ duration: 0.8, ease: "easeOut" }}
                />
            </div>
            <span className="text-xs font-bold text-slate-500 w-8 text-right">{value}</span>
        </div>
    );
}

function getEventIcon(type: string): string {
    if (type.includes("LOGIN")) return "🔑";
    if (type.includes("UPLOAD")) return "📤";
    if (type.includes("SEARCH")) return "🔍";
    if (type.includes("APPROVED") || type.includes("CONFLICT_APPROVED")) return "✅";
    if (type.includes("REJECTED") || type.includes("CONFLICT_REJECTED")) return "❌";
    if (type.includes("SIGNUP")) return "👤";
    return "📋";
}

export default function AnalyticsPage() {
    const [data, setData] = useState<Analytics | null>(null);
    const [loading, setLoading] = useState(true);
    const [user, setUser] = useState<any>(null);
    const router = useRouter();

    useEffect(() => {
        const token = localStorage.getItem("token");
        const userInfo = localStorage.getItem("user");
        if (!token || !userInfo) {
            router.push("/login");
            return;
        }
        setUser(JSON.parse(userInfo));

        const fetchAnalytics = async () => {
            try {
                const res = await fetch(`${API_BASE}/analytics`, {
                    headers: { Authorization: `Bearer ${token}` },
                });
                if (res.ok) {
                    setData(await res.json());
                }
            } catch (err) {
                console.error("Analytics fetch failed", err);
            } finally {
                setLoading(false);
            }
        };

        fetchAnalytics();
        const interval = setInterval(fetchAnalytics, 15000);
        return () => clearInterval(interval);
    }, [router]);

    if (!user) return null;

    if (loading) {
        return (
            <main className="flex min-h-screen items-center justify-center bg-slate-50">
                <div className="flex flex-col items-center gap-4">
                    <div className="h-12 w-12 relative">
                        <div className="absolute inset-0 rounded-full border-4 border-slate-100"></div>
                        <div className="absolute inset-0 rounded-full border-4 border-slate-900 border-t-transparent animate-spin"></div>
                    </div>
                    <p className="text-sm text-slate-500 font-medium">Computing Brain Health...</p>
                </div>
            </main>
        );
    }

    if (!data) {
        return (
            <main className="flex min-h-screen items-center justify-center bg-slate-50">
                <p className="text-slate-500">Failed to load analytics data.</p>
            </main>
        );
    }

    const maxDocType = Math.max(...Object.values(data.knowledge_base.document_types), 1);
    const maxUploads = Math.max(...data.upload_trend.map(t => t.uploads), 1);

    return (
        <main className="min-h-screen bg-slate-50 px-6 lg:px-12 py-10">
            <div className="max-w-7xl mx-auto">

                {/* Header */}
                <motion.header
                    initial={{ opacity: 0, y: -20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center justify-between mb-10"
                >
                    <div>
                        <h1 className="text-2xl font-black tracking-tight text-slate-900 flex items-center gap-3">
                            <span className="h-8 w-8 bg-slate-900 rounded-lg flex items-center justify-center text-white text-sm">📊</span>
                            Brain Health Monitor
                        </h1>
                        <p className="text-sm text-slate-500 mt-1">Real-time intelligence about your SynapseOS knowledge base</p>
                    </div>
                    <div className="flex items-center gap-3">
                        <div className="hidden md:flex flex-col text-right mr-4">
                            <div className="inline-flex items-center gap-2 px-2 py-1 rounded-md bg-emerald-50 border border-emerald-100 text-emerald-700 text-[10px] font-bold shadow-sm mb-1 ml-auto">
                                <span className="relative flex h-2 w-2">
                                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                                    <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                                </span>
                                LIVE SYNC
                            </div>
                            <span className="text-[10px] text-slate-400 font-bold tracking-widest uppercase">Last Sync: {new Date().toLocaleTimeString()}</span>
                        </div>
                        <Link href="/deep-learning">
                            <Button variant="ghost" className="rounded-xl text-slate-500 hover:text-slate-900">
                                🧠 Deep Learning
                            </Button>
                        </Link>
                        <Link href="/knowledge-graph">
                            <Button variant="ghost" className="rounded-xl text-slate-500 hover:text-slate-900">
                                Knowledge Graph
                            </Button>
                        </Link>
                        <Link href="/gap-analysis">
                            <Button variant="ghost" className="rounded-xl text-slate-500 hover:text-slate-900">
                                Gap Analysis
                            </Button>
                        </Link>
                        <Link href="/">
                            <Button variant="ghost" className="rounded-xl text-slate-500 hover:text-slate-900">
                                Dashboard
                            </Button>
                        </Link>
                        <div className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></div>
                        <span className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Live</span>
                    </div>
                </motion.header>

                {/* Row 1: Trust Score + Key Stats */}
                <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 mb-8">
                    <div className="lg:col-span-1">
                        <TrustScoreGauge score={data.trust_score} grade={data.trust_grade} />
                    </div>
                    <div className="lg:col-span-3 grid grid-cols-2 md:grid-cols-3 gap-4">
                        <StatCard label="Active Chunks" value={data.knowledge_base.active_chunks.toLocaleString()} icon="🧬" color="bg-emerald-500" delay={0.1} />
                        <StatCard label="Unique Documents" value={data.knowledge_base.unique_documents} icon="📄" color="bg-blue-500" delay={0.15} />
                        <StatCard label="Superseded" value={data.knowledge_base.superseded_chunks} icon="📌" color="bg-amber-500" delay={0.2} />
                        <StatCard label="Total Submissions" value={data.governance.total_submissions} icon="📤" color="bg-violet-500" delay={0.25} />
                        <StatCard label="Approval Rate" value={`${data.governance.approval_rate}%`} icon="✅" color="bg-emerald-500" delay={0.3} />
                        <StatCard label="Active Users" value={data.users.total} icon="👥" color="bg-slate-500" delay={0.35} />
                    </div>
                </div>

                {/* Row 2: Governance Breakdown + Document Types */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
                    {/* Governance Pipeline */}
                    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 }}>
                        <Card className="p-6 rounded-2xl border-slate-100">
                            <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400 mb-6">Governance Pipeline</h3>
                            <div className="flex justify-between items-end gap-3">
                                {[
                                    { label: "Approved", value: data.governance.approved, color: "bg-emerald-500", total: data.governance.total_submissions },
                                    { label: "Rejected", value: data.governance.rejected, color: "bg-rose-500", total: data.governance.total_submissions },
                                    { label: "Pending", value: data.governance.pending, color: "bg-amber-400", total: data.governance.total_submissions },
                                ].map((item, i) => {
                                    const height = item.total > 0 ? Math.max((item.value / item.total) * 120, 8) : 8;
                                    return (
                                        <div key={i} className="flex-1 flex flex-col items-center gap-2">
                                            <span className="text-lg font-black text-slate-900">{item.value}</span>
                                            <motion.div
                                                className={`w-full rounded-xl ${item.color}`}
                                                initial={{ height: 0 }}
                                                animate={{ height }}
                                                transition={{ duration: 0.8, delay: 0.4 + i * 0.1, ease: "easeOut" }}
                                            />
                                            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">{item.label}</span>
                                        </div>
                                    );
                                })}
                            </div>
                        </Card>
                    </motion.div>

                    {/* Document Types */}
                    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.4 }}>
                        <Card className="p-6 rounded-2xl border-slate-100">
                            <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400 mb-4">Knowledge Categories</h3>
                            <div className="space-y-1">
                                {Object.entries(data.knowledge_base.document_types).map(([type, count], i) => (
                                    <MiniBar
                                        key={type}
                                        label={type.replace(/_/g, " ")}
                                        value={count}
                                        max={maxDocType}
                                        color={["bg-blue-500", "bg-emerald-500", "bg-violet-500", "bg-amber-500", "bg-rose-500", "bg-cyan-500"][i % 6]}
                                    />
                                ))}
                                {Object.keys(data.knowledge_base.document_types).length === 0 && (
                                    <p className="text-sm text-slate-400 italic">No document types detected yet.</p>
                                )}
                            </div>
                        </Card>
                    </motion.div>
                </div>

                {/* Row 3: Upload Trend + Top Contributors */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
                    {/* Upload Trend (Mini Bar Chart) */}
                    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.5 }}>
                        <Card className="p-6 rounded-2xl border-slate-100">
                            <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400 mb-4">Upload Trend (Last 7 Days)</h3>
                            {data.upload_trend.length > 0 ? (
                                <div className="flex items-end gap-2 h-28">
                                    {data.upload_trend.map((t, i) => {
                                        const height = Math.max((t.uploads / maxUploads) * 100, 8);
                                        return (
                                            <div key={i} className="flex-1 flex flex-col items-center gap-1">
                                                <span className="text-[10px] font-bold text-slate-500">{t.uploads}</span>
                                                <motion.div
                                                    className="w-full bg-gradient-to-t from-slate-900 to-slate-600 rounded-t-lg"
                                                    initial={{ height: 0 }}
                                                    animate={{ height }}
                                                    transition={{ duration: 0.6, delay: 0.6 + i * 0.05 }}
                                                />
                                                <span className="text-[8px] text-slate-400 font-medium">
                                                    {new Date(t.day).toLocaleDateString("en-US", { weekday: "short" })}
                                                </span>
                                            </div>
                                        );
                                    })}
                                </div>
                            ) : (
                                <p className="text-sm text-slate-400 italic text-center py-8">No uploads in the last 7 days.</p>
                            )}
                        </Card>
                    </motion.div>

                    {/* Top Contributors */}
                    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.6 }}>
                        <Card className="p-6 rounded-2xl border-slate-100">
                            <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400 mb-4">Top Contributors</h3>
                            {data.top_contributors.length > 0 ? (
                                <div className="space-y-3">
                                    {data.top_contributors.map((c, i) => (
                                        <div key={i} className="flex items-center gap-3 py-2 border-b border-slate-50 last:border-0">
                                            <div className={`h-8 w-8 rounded-full flex items-center justify-center text-white text-xs font-bold ${["bg-slate-900", "bg-blue-600", "bg-violet-600", "bg-amber-600"][i % 4]}`}>
                                                {c.uploaded_by.charAt(0).toUpperCase()}
                                            </div>
                                            <div className="flex-1">
                                                <p className="text-sm font-bold text-slate-900">{c.uploaded_by}</p>
                                                <div className="flex items-center gap-2 text-[10px] text-slate-400">
                                                    <span>{c.total_uploads} uploads</span>
                                                    <span className="h-1 w-1 rounded-full bg-slate-200"></span>
                                                    <span className="text-emerald-600">{c.approved} ✓</span>
                                                    <span className="text-rose-500">{c.rejected} ✗</span>
                                                </div>
                                            </div>
                                            <div className="text-right">
                                                <span className="text-lg font-black text-slate-900">#{i + 1}</span>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <p className="text-sm text-slate-400 italic text-center py-8">No contributions yet.</p>
                            )}
                        </Card>
                    </motion.div>
                </div>

                {/* Row 4: Activity Timeline */}
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.7 }}>
                    <Card className="p-6 rounded-2xl border-slate-100 mb-8">
                        <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400 mb-6">Activity Timeline</h3>
                        {data.activity_timeline.length > 0 ? (
                            <div className="space-y-0">
                                {data.activity_timeline.slice(0, 12).map((event, i) => (
                                    <div key={i} className="flex gap-4 group">
                                        {/* Timeline line */}
                                        <div className="flex flex-col items-center">
                                            <div className="h-8 w-8 rounded-full bg-slate-100 flex items-center justify-center text-sm group-hover:bg-slate-900 group-hover:text-white transition-colors shrink-0">
                                                {getEventIcon(event.event_type)}
                                            </div>
                                            {i < data.activity_timeline.slice(0, 12).length - 1 && (
                                                <div className="w-px h-full bg-slate-100 min-h-[20px]"></div>
                                            )}
                                        </div>
                                        {/* Event details */}
                                        <div className="pb-5 flex-1">
                                            <div className="flex items-center gap-2 flex-wrap">
                                                <span className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                                                    {event.event_type.replace(/_/g, " ")}
                                                </span>
                                                <span className="text-[10px] text-slate-300">•</span>
                                                <span className="text-[10px] text-slate-400">
                                                    {event.timestamp ? new Date(event.timestamp + "Z").toLocaleString() : "—"}
                                                </span>
                                            </div>
                                            <p className="text-xs text-slate-500 mt-1">
                                                by <strong>{event.user_email}</strong>
                                            </p>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        ) : (
                            <p className="text-sm text-slate-400 italic text-center py-8">No activity recorded yet.</p>
                        )}
                    </Card>
                </motion.div>

                {/* Footer */}
                <footer className="pt-4 pb-8 text-center text-slate-400 text-xs tracking-tight">
                    &copy; 2026 SynapseOS Brain Health Monitor &bull; Powered by Multi-Agent Reasoning
                </footer>
            </div>
        </main>
    );
}
