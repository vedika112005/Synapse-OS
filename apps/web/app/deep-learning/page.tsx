"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { motion, AnimatePresence } from "framer-motion";

const API_BASE = "/api";

interface ClassificationResult {
    predicted_category: string;
    confidence: number;
    all_probabilities: Record<string, number>;
}

interface AnomalyResult {
    reconstruction_error: number;
    status: string;
    reason?: string;
}

interface RiskResult {
    score: number;
    level: string;
    reason?: string;
}

interface DocumentAnalysis {
    file_name: string;
    document_type: string;
    ingestion_timestamp?: string;
    chunks_count: number;
    classification: ClassificationResult;
    anomaly_detection: AnomalyResult;
    risk_analysis: RiskResult;
}

interface ModelInfo {
    name: string;
    type: string;
    concept: string;
    input_dim: number;
    total_parameters: number;
    activation: string;
    hidden_layers?: number;
    output_classes?: number;
    bottleneck_dim?: number;
}

interface DLAnalysis {
    status: string;
    message?: string;
    inference_time_seconds: number;
    documents_analyzed: number;
    total_chunks_processed: number;
    summary: {
        category_distribution: Record<string, number>;
        anomalies_detected: number;
        anomaly_threshold: number;
        mean_reconstruction_error: number;
    };
    documents: DocumentAnalysis[];
    summary_risk_score: number;
    model_architecture: {
        classifier: ModelInfo;
        autoencoder: ModelInfo;
        risk_scorer: ModelInfo;
        embedding_model: string;
        framework: string;
    };
}

/* ── Reusable Mini Components ── */

function NeuralNetworkViz() {
    const layers = [
        { nodes: 6, label: "Input (384d)" },
        { nodes: 5, label: "Hidden 1 (256)" },
        { nodes: 4, label: "Hidden 2 (128)" },
        { nodes: 3, label: "Output (5)" },
    ];

    return (
        <div className="flex items-center justify-center gap-6 py-6">
            {layers.map((layer, li) => (
                <div key={li} className="flex flex-col items-center gap-1.5">
                    {Array.from({ length: layer.nodes }).map((_, ni) => (
                        <motion.div
                            key={ni}
                            className="w-3.5 h-3.5 rounded-full bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-500/30"
                            initial={{ scale: 0, opacity: 0 }}
                            animate={{ scale: 1, opacity: 1 }}
                            transition={{ delay: li * 0.15 + ni * 0.05, duration: 0.3 }}
                        />
                    ))}
                    <span className="text-[8px] font-bold uppercase tracking-widest text-slate-400 mt-1">
                        {layer.label}
                    </span>
                </div>
            ))}
        </div>
    );
}

function ProbabilityBar({ label, value, color, delay = 0 }: { label: string; value: number; color: string; delay?: number }) {
    return (
        <div className="flex items-center gap-2">
            <span className="text-[10px] font-medium text-slate-500 w-20 truncate">{label}</span>
            <div className="flex-1 h-2 rounded-full bg-slate-100 overflow-hidden">
                <motion.div
                    className={`h-full rounded-full ${color}`}
                    initial={{ width: 0 }}
                    animate={{ width: `${value}%` }}
                    transition={{ duration: 0.8, delay, ease: "easeOut" }}
                />
            </div>
            <span className="text-[10px] font-bold text-slate-600 w-12 text-right">{value}%</span>
        </div>
    );
}

function StatusBadge({ status }: { status: string }) {
    const styles: Record<string, string> = {
        NORMAL: "bg-emerald-50 text-emerald-700 border-emerald-200",
        WARNING: "bg-amber-50 text-amber-700 border-amber-200",
        ANOMALY: "bg-rose-50 text-rose-700 border-rose-200",
    };
    const icons: Record<string, string> = {
        NORMAL: "✅",
        WARNING: "⚠️",
        ANOMALY: "🚨",
    };
    return (
        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold border ${styles[status] || "bg-slate-50 text-slate-600 border-slate-200"}`}>
            {icons[status] || "❓"} {status}
        </span>
    );
}

function RiskBadge({ level }: { level: string }) {
    const styles: Record<string, string> = {
        Low: "bg-emerald-50 text-emerald-700 border-emerald-200",
        Medium: "bg-amber-50 text-amber-700 border-amber-200",
        High: "bg-rose-50 text-rose-700 border-rose-200",
    };
    return (
        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[8px] font-black uppercase tracking-tighter border ${styles[level] || "bg-slate-50 text-slate-600 border-slate-200"}`}>
            {level} Risk
        </span>
    );
}

function ModelArchCard({ model, icon }: { model: ModelInfo; icon: string }) {
    return (
        <Card className="p-5 rounded-2xl border-slate-100 hover:shadow-lg transition-shadow group relative overflow-hidden">
            <div className="absolute -top-4 -right-4 w-16 h-16 rounded-full bg-gradient-to-br from-violet-500/10 to-indigo-500/10 group-hover:scale-150 transition-transform duration-500" />
            <div className="flex items-start gap-3 mb-3">
                <span className="text-2xl">{icon}</span>
                <div>
                    <p className="text-sm font-bold text-slate-900">{model.name}</p>
                    <p className="text-[10px] font-semibold text-violet-600 uppercase tracking-wider">{model.concept}</p>
                </div>
            </div>
            <div className="space-y-1.5 text-[11px] text-slate-500">
                <div className="flex justify-between">
                    <span>Type</span>
                    <span className="font-semibold text-slate-700">{model.type}</span>
                </div>
                <div className="flex justify-between">
                    <span>Input Dimension</span>
                    <span className="font-semibold text-slate-700">{model.input_dim}</span>
                </div>
                {model.hidden_layers !== undefined && (
                    <div className="flex justify-between">
                        <span>Hidden Layers</span>
                        <span className="font-semibold text-slate-700">{model.hidden_layers}</span>
                    </div>
                )}
                {model.bottleneck_dim !== undefined && (
                    <div className="flex justify-between">
                        <span>Bottleneck Dim</span>
                        <span className="font-semibold text-slate-700">{model.bottleneck_dim}</span>
                    </div>
                )}
                <div className="flex justify-between">
                    <span>Parameters</span>
                    <span className="font-bold text-violet-600">{model.total_parameters.toLocaleString()}</span>
                </div>
                <div className="flex justify-between">
                    <span>Activations</span>
                    <span className="font-semibold text-slate-700 text-right text-[10px]">{model.activation}</span>
                </div>
            </div>
        </Card>
    );
}


/* ── Main Page ── */

export default function DeepLearningPage() {
    const [data, setData] = useState<DLAnalysis | null>(null);
    const [loading, setLoading] = useState(false);
    const [hasRun, setHasRun] = useState(false);
    const [expandedDoc, setExpandedDoc] = useState<string | null>(null);
    const [user, setUser] = useState<any>(null);
    const [riskThreshold, setRiskThreshold] = useState(0.45);
    const [showFixPrompt, setShowFixPrompt] = useState(false);
    const [isUpdatingSettings, setIsUpdatingSettings] = useState(false);
    const router = useRouter();

    useEffect(() => {
        const token = localStorage.getItem("token");
        const userInfo = localStorage.getItem("user");
        if (!token || !userInfo) {
            router.push("/login");
            return;
        }
        setUser(JSON.parse(userInfo));
    }, [router]);

    // Live Polling Config
    useEffect(() => {
        if (!user) return;
        if (!hasRun) runAnalysis();

        // 10s auto-refresh for dynamic analysis on document approvals
        const interval = setInterval(() => {
            pulseAnalysis();
        }, 10000);
        return () => clearInterval(interval);
    }, [user, hasRun, riskThreshold]);

    const pulseAnalysis = async () => {
        try {
            const token = localStorage.getItem("token");
            const res = await fetch(`${API_BASE}/deep-learning-analysis?threshold=${riskThreshold}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (res.ok) {
                const result = await res.json();
                setData(result);
            }
        } catch (err) {
            // Quiet fail on pulse
        }
    }

    const runAnalysis = async (customThreshold?: number) => {
        setLoading(true);
        setData(null);
        try {
            const token = localStorage.getItem("token");
            const t = customThreshold !== undefined ? customThreshold : riskThreshold;
            const res = await fetch(`${API_BASE}/deep-learning-analysis?threshold=${t}`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (res.ok) {
                const result = await res.json();
                setData(result);
                if (customThreshold === undefined && result.applied_threshold) {
                    setRiskThreshold(result.applied_threshold);
                }
                setHasRun(true);
            }
        } catch (err) {
            console.error("DL Analysis failed", err);
        } finally {
            setLoading(false);
        }
    };

    const handleThresholdChange = (newVal: string) => {
        const val = parseFloat(newVal);
        setRiskThreshold(val);
        setShowFixPrompt(true);
    };

    const saveThresholdPermanently = async () => {
        setIsUpdatingSettings(true);
        try {
            const token = localStorage.getItem("token");
            const res = await fetch(`${API_BASE}/update-settings`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`
                },
                body: JSON.stringify({ key: "risk_threshold", value: riskThreshold.toString() })
            });
            if (res.ok) {
                setShowFixPrompt(false);
                runAnalysis(riskThreshold);
            }
        } catch (err) {
            console.error("Failed to save settings", err);
        } finally {
            setIsUpdatingSettings(false);
        }
    };

    if (!user) return null;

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
                            <span className="h-8 w-8 bg-gradient-to-br from-violet-600 to-indigo-700 rounded-lg flex items-center justify-center text-white text-sm">🧠</span>
                            Deep Learning Lab
                        </h1>
                        <p className="text-sm text-slate-500 mt-1">Neural network analysis of your knowledge base embeddings</p>
                    </div>
                    <div className="flex items-center gap-3">
                        <Link href="/analytics">
                            <Button variant="ghost" className="rounded-xl text-slate-500 hover:text-slate-900">
                                Brain Health
                            </Button>
                        </Link>
                        <Link href="/">
                            <Button variant="ghost" className="rounded-xl text-slate-500 hover:text-slate-900">
                                Dashboard
                            </Button>
                        </Link>
                    </div>
                </motion.header>

                {/* Run Analysis CTA */}
                {!hasRun && !loading && (
                    <motion.div
                        initial={{ opacity: 0, scale: 0.95 }}
                        animate={{ opacity: 1, scale: 1 }}
                        className="mb-10"
                    >
                        <Card className="p-10 rounded-3xl border-slate-200 bg-gradient-to-br from-slate-900 via-slate-800 to-violet-900 text-white text-center relative overflow-hidden">
                            <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_50%,rgba(139,92,246,0.15),transparent_50%)]" />
                            <div className="absolute inset-0 bg-[radial-gradient(circle_at_70%_80%,rgba(99,102,241,0.1),transparent_50%)]" />
                            <div className="relative z-10">
                                <NeuralNetworkViz />
                                <h2 className="text-xl font-black mt-4">Deep Learning Analysis Engine</h2>
                                <p className="text-sm text-slate-300 mt-2 max-w-xl mx-auto">
                                    Run PyTorch neural networks on your ChromaDB document embeddings.
                                    The <strong>PolicyClassifier MLP</strong> categorizes documents, while the
                                    <strong> AnomalyAutoencoder</strong> detects semantic outliers using reconstruction error.
                                </p>
                                <Button
                                    onClick={() => runAnalysis()}
                                    className="mt-6 bg-white text-slate-900 hover:bg-slate-100 rounded-xl px-8 py-3 font-bold shadow-xl shadow-black/20 text-sm"
                                >
                                    ⚡ Run Deep Learning Analysis
                                </Button>
                            </div>
                        </Card>
                    </motion.div>
                )}

                {/* Loading State */}
                {loading && (
                    <div className="flex flex-col items-center justify-center py-20 gap-6">
                        <div className="relative">
                            <div className="h-16 w-16 rounded-full border-4 border-slate-100" />
                            <div className="absolute inset-0 h-16 w-16 rounded-full border-4 border-violet-600 border-t-transparent animate-spin" />
                        </div>
                        <div className="text-center">
                            <h3 className="text-lg font-bold text-slate-900 animate-pulse">Running Neural Networks...</h3>
                            <p className="text-sm text-slate-400 mt-1">Forward-passing embeddings through PolicyClassifier & AnomalyAutoencoder</p>
                        </div>
                        <div className="flex items-center gap-3 text-xs text-slate-400">
                            <span className="animate-bounce" style={{ animationDelay: "0s" }}>🧬</span>
                            Fetching embeddings →
                            <span className="animate-bounce" style={{ animationDelay: "0.2s" }}>🔢</span>
                            Matrix multiplication →
                            <span className="animate-bounce" style={{ animationDelay: "0.4s" }}>📊</span>
                            Softmax + MSE
                        </div>
                    </div>
                )}

                {/* Results */}
                <AnimatePresence mode="wait">
                    {data && data.status === "success" && (
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0 }}
                            className="space-y-8"
                        >
                            <div className="flex items-center justify-between mb-8 pb-4 border-b border-slate-100">
                                <div>
                                    <h1 className="text-3xl font-black text-slate-900 tracking-tight">Neural Analysis Ledger</h1>
                                    <p className="text-slate-500 mt-2 text-sm leading-relaxed max-w-2xl">
                                        Deep learning outputs, latent concept classifications, and automated risk scaling for all accepted policies in the corporate vault.
                                    </p>
                                </div>
                                <div className="text-right">
                                    <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-50 border border-emerald-100 text-emerald-700 text-[10px] font-bold shadow-sm mb-1">
                                        <span className="relative flex h-2 w-2">
                                            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                                            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                                        </span>
                                        LIVE INFERENCE ACTIVE
                                    </div>
                                    <p className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">
                                        Last Updated: {new Date().toLocaleTimeString()}
                                    </p>
                                </div>
                            </div>

                            {/* Summary Stats Row */}
                            <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                                {[
                                    { label: "Documents Analyzed", value: data.documents_analyzed, icon: "📄", color: "from-blue-500/10 to-blue-500/5" },
                                    { label: "Chunks Processed", value: data.total_chunks_processed, icon: "🧬", color: "from-emerald-500/10 to-emerald-500/5" },
                                    { label: "Anomalies Detected", value: data.summary.anomalies_detected, icon: "🚨", color: data.summary.anomalies_detected > 0 ? "from-rose-500/10 to-rose-500/5" : "from-emerald-500/10 to-emerald-500/5" },
                                    { label: "Avg Risk Score", value: data.summary_risk_score, icon: "⚖️", color: data.summary_risk_score > 0.6 ? "from-rose-500/10 to-rose-500/5" : "from-blue-500/10 to-blue-500/5" },
                                    { label: "Inference Time", value: `${data.inference_time_seconds}s`, icon: "⚡", color: "from-amber-500/10 to-amber-500/5" },
                                    { label: "Framework", value: "PyTorch", icon: "🔥", color: "from-violet-500/10 to-violet-500/5" },
                                ].map((stat, i) => (
                                    <motion.div
                                        key={i}
                                        initial={{ opacity: 0, y: 20 }}
                                        animate={{ opacity: 1, y: 0 }}
                                        transition={{ delay: i * 0.08 }}
                                    >
                                        <Card className={`p-4 rounded-2xl border-slate-100 bg-gradient-to-br ${stat.color}`}>
                                            <div className="flex items-center justify-between mb-1">
                                                <span className="text-lg">{stat.icon}</span>
                                            </div>
                                            <p className="text-lg font-black text-slate-900">{stat.value}</p>
                                            <p className="text-[9px] font-bold uppercase tracking-[0.15em] text-slate-400">{stat.label}</p>
                                        </Card>
                                    </motion.div>
                                ))}
                            </div>

                            {/* Re-run & Threshold Adjuster */}
                            <div className="flex flex-col md:flex-row items-center justify-between gap-6 p-6 rounded-3xl bg-white border border-slate-100 shadow-sm">
                                <div className="flex-1 w-full max-w-md">
                                    <div className="flex items-center justify-between mb-2">
                                        <label className="text-[10px] font-black uppercase tracking-widest text-slate-400">Neural Risk Sensitivity Threshold</label>
                                        <span className="text-sm font-black text-violet-600 bg-violet-50 px-3 py-1 rounded-lg border border-violet-100">{riskThreshold}</span>
                                    </div>
                                    <input
                                        type="range"
                                        min="0.1"
                                        max="0.9"
                                        step="0.05"
                                        value={riskThreshold}
                                        onChange={(e) => handleThresholdChange(e.target.value)}
                                        className="w-full h-2 bg-slate-100 rounded-lg appearance-none cursor-pointer accent-violet-600"
                                    />
                                    <div className="flex justify-between mt-1 text-[9px] font-bold text-slate-300 uppercase">
                                        <span>High Sensitivity</span>
                                        <span>Conservative</span>
                                    </div>
                                </div>

                                <div className="flex items-center gap-3">
                                    <AnimatePresence>
                                        {showFixPrompt && (
                                            <motion.div
                                                initial={{ opacity: 0, x: 10 }}
                                                animate={{ opacity: 1, x: 0 }}
                                                exit={{ opacity: 0, x: 10 }}
                                                className="flex items-center gap-2 pr-4 border-r border-slate-100 mr-2"
                                            >
                                                <span className="text-[10px] font-bold text-slate-500">Fix for future verifications?</span>
                                                <Button
                                                    size="sm"
                                                    onClick={saveThresholdPermanently}
                                                    disabled={isUpdatingSettings}
                                                    className="h-7 px-3 text-[9px] bg-emerald-600 text-white rounded-lg hover:bg-emerald-700"
                                                >
                                                    {isUpdatingSettings ? "Saving..." : "Yes, Save"}
                                                </Button>
                                                <Button
                                                    size="sm"
                                                    variant="ghost"
                                                    onClick={() => { setShowFixPrompt(false); runAnalysis(riskThreshold); }}
                                                    className="h-7 px-3 text-[9px] text-slate-400 hover:text-slate-600"
                                                >
                                                    No, Temp Only
                                                </Button>
                                            </motion.div>
                                        )}
                                    </AnimatePresence>
                                    <Button
                                        onClick={() => runAnalysis()}
                                        disabled={loading}
                                        variant="ghost"
                                        className="rounded-xl text-violet-600 hover:bg-violet-50 text-sm font-bold flex items-center gap-2"
                                    >
                                        🔄 Re-run Analysis
                                    </Button>
                                </div>
                            </div>

                            {/* Model Architecture + Category Distribution */}
                            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                                {/* Model Architectures */}
                                <div className="lg:col-span-2 grid grid-cols-1 md:grid-cols-2 gap-4">
                                    <motion.div initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.3 }}>
                                        <ModelArchCard model={data.model_architecture.classifier} icon="🧪" />
                                    </motion.div>
                                    <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.4 }}>
                                        <ModelArchCard model={data.model_architecture.autoencoder} icon="🔬" />
                                    </motion.div>
                                    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.45 }} className="md:col-span-2">
                                        <ModelArchCard model={data.model_architecture.risk_scorer} icon="⚖️" />
                                    </motion.div>
                                </div>

                                {/* Category Distribution */}
                                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.5 }}>
                                    <Card className="p-5 rounded-2xl border-slate-100 h-full">
                                        <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400 mb-4">
                                            Neural Classification Distribution
                                        </h3>
                                        {Object.entries(data.summary.category_distribution).length > 0 ? (
                                            <div className="space-y-3">
                                                {Object.entries(data.summary.category_distribution).map(([cat, count], i) => {
                                                    const total = data.documents_analyzed;
                                                    const pct = total > 0 ? Math.round((count / total) * 100) : 0;
                                                    const colors = ["bg-blue-500", "bg-emerald-500", "bg-violet-500", "bg-amber-500", "bg-rose-500"];
                                                    return (
                                                        <ProbabilityBar
                                                            key={cat}
                                                            label={cat}
                                                            value={pct}
                                                            color={colors[i % colors.length]}
                                                            delay={0.5 + i * 0.1}
                                                        />
                                                    );
                                                })}
                                            </div>
                                        ) : (
                                            <p className="text-sm text-slate-400 italic">No categories detected.</p>
                                        )}
                                        <div className="mt-4 pt-3 border-t border-slate-100">
                                            <p className="text-[10px] text-slate-400">
                                                Embedding Model: <span className="font-bold text-slate-600">{data.model_architecture.embedding_model}</span>
                                            </p>
                                        </div>
                                    </Card>
                                </motion.div>
                            </div>

                            {/* Per-Document Results Table */}
                            <motion.div
                                initial={{ opacity: 0, y: 20 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: 0.6 }}
                            >
                                <Card className="rounded-2xl border-slate-100 overflow-hidden">
                                    <div className="p-5 border-b border-slate-100">
                                        <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400">
                                            Per-Document Neural Analysis
                                        </h3>
                                    </div>
                                    <div className="divide-y divide-slate-50">
                                        {data.documents.map((doc, i) => (
                                            <motion.div
                                                key={doc.file_name}
                                                initial={{ opacity: 0 }}
                                                animate={{ opacity: 1 }}
                                                transition={{ delay: 0.7 + i * 0.05 }}
                                                className="hover:bg-slate-50/50 transition-colors"
                                            >
                                                <div
                                                    className="p-4 flex items-center gap-4 cursor-pointer"
                                                    onClick={() => setExpandedDoc(expandedDoc === doc.file_name ? null : doc.file_name)}
                                                >
                                                    {/* File Info */}
                                                    <div className="flex-1 min-w-0">
                                                        <p className="text-sm font-bold text-slate-900 truncate">{doc.file_name}</p>
                                                        <div className="flex items-center gap-2 mt-0.5 whitespace-nowrap overflow-hidden">
                                                            <span className="text-[10px] text-slate-400">{doc.chunks_count} chunks</span>
                                                            <span className="text-[10px] text-slate-300">•</span>
                                                            <span className="text-[10px] text-slate-400 capitalize truncate">{doc.document_type}</span>
                                                            {doc.ingestion_timestamp && (
                                                                <>
                                                                    <span className="text-[10px] text-slate-300">•</span>
                                                                    <span className="text-[10px] text-slate-400 font-medium text-emerald-600">
                                                                        {new Date(doc.ingestion_timestamp).toLocaleString()}
                                                                    </span>
                                                                </>
                                                            )}
                                                        </div>
                                                    </div>

                                                    {/* Classification */}
                                                    <div className="text-right hidden md:block">
                                                        <p className="text-xs font-bold text-violet-600">{doc.classification.predicted_category}</p>
                                                        <p className="text-[10px] text-slate-400">{doc.classification.confidence}% confidence</p>
                                                    </div>

                                                    {/* Anomaly Status */}
                                                    <div className="flex flex-col items-end gap-1">
                                                        <StatusBadge status={doc.anomaly_detection.status} />
                                                        <RiskBadge level={doc.risk_analysis.level} />
                                                    </div>

                                                    {/* Expand Arrow */}
                                                    <span className={`text-slate-300 text-xs transition-transform ${expandedDoc === doc.file_name ? "rotate-180" : ""}`}>
                                                        ▼
                                                    </span>
                                                </div>

                                                {/* Expanded Details */}
                                                <AnimatePresence>
                                                    {expandedDoc === doc.file_name && (
                                                        <motion.div
                                                            initial={{ height: 0, opacity: 0 }}
                                                            animate={{ height: "auto", opacity: 1 }}
                                                            exit={{ height: 0, opacity: 0 }}
                                                            transition={{ duration: 0.2 }}
                                                            className="overflow-hidden"
                                                        >
                                                            <div className="px-4 pb-4 pt-0">
                                                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 p-4 bg-slate-50 rounded-xl">
                                                                    {/* Classification Probabilities */}
                                                                    <div>
                                                                        <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-3">
                                                                            Softmax Output (Classification)
                                                                        </p>
                                                                        <div className="space-y-2">
                                                                            {Object.entries(doc.classification.all_probabilities).map(([cat, prob], j) => {
                                                                                const isTop = cat === doc.classification.predicted_category;
                                                                                return (
                                                                                    <ProbabilityBar
                                                                                        key={cat}
                                                                                        label={cat}
                                                                                        value={prob}
                                                                                        color={isTop ? "bg-violet-500" : "bg-slate-300"}
                                                                                        delay={j * 0.05}
                                                                                    />
                                                                                );
                                                                            })}
                                                                        </div>
                                                                    </div>

                                                                    {/* Anomaly Details */}
                                                                    <div>
                                                                        <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-3">
                                                                            Autoencoder Reconstruction
                                                                        </p>
                                                                        <div className="space-y-3">
                                                                            <div className="flex justify-between items-center text-xs">
                                                                                <span className="text-slate-500">Reconstruction Error (MSE)</span>
                                                                                <span className="font-bold text-slate-900 font-mono">
                                                                                    {doc.anomaly_detection.reconstruction_error.toFixed(6)}
                                                                                </span>
                                                                            </div>
                                                                            <div className="flex justify-between items-center text-xs">
                                                                                <span className="text-slate-500">Anomaly Threshold</span>
                                                                                <span className="font-bold text-slate-900 font-mono">
                                                                                    {data.summary.anomaly_threshold.toFixed(6)}
                                                                                </span>
                                                                            </div>
                                                                            <div className="flex justify-between items-center text-xs">
                                                                                <span className="text-slate-500">Mean Error (Baseline)</span>
                                                                                <span className="font-bold text-slate-900 font-mono">
                                                                                    {data.summary.mean_reconstruction_error.toFixed(6)}
                                                                                </span>
                                                                            </div>
                                                                            <div className="mt-2 p-3 rounded-lg bg-slate-50 border border-slate-100 italic">
                                                                                <p className="text-[11px] font-medium text-slate-600 leading-relaxed">
                                                                                    {doc.anomaly_detection.reason ? (
                                                                                        <>
                                                                                            {doc.anomaly_detection.status === "NORMAL" ? "✅ " : doc.anomaly_detection.status === "WARNING" ? "⚠️ " : "🚨 "}
                                                                                            {doc.anomaly_detection.reason}
                                                                                        </>
                                                                                    ) : (
                                                                                        doc.anomaly_detection.status === "NORMAL"
                                                                                            ? "✅ This document's embedding reconstructs well — it fits the learned distribution of standard policies."
                                                                                            : doc.anomaly_detection.status === "WARNING"
                                                                                                ? "⚠️ Reconstruction error is elevated — the document's semantic structure partially diverges from the norm."
                                                                                                : "🚨 High reconstruction error — this document is a statistical outlier. Review for potential conflicts or anomalous content."
                                                                                    )}
                                                                                </p>
                                                                            </div>
                                                                        </div>
                                                                    </div>
                                                                    {/* Risk Analysis Details */}
                                                                    <div className="md:col-span-2 border-t border-slate-200 mt-2 pt-4">
                                                                        <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400 mb-3">
                                                                            Supervised Risk Scoring (MLP Regression)
                                                                        </p>
                                                                        <div className="flex items-center gap-6">
                                                                            <div className="flex-1">
                                                                                <div className="flex justify-between items-center mb-1">
                                                                                    <span className="text-xs text-slate-500 font-medium">Policy Liability Score</span>
                                                                                    <span className={`text-base font-black ${doc.risk_analysis.level === 'High' ? 'text-rose-600' : 'text-slate-900'}`}>
                                                                                        {(doc.risk_analysis.score * 100).toFixed(1)}%
                                                                                    </span>
                                                                                </div>
                                                                                <div className="h-3 rounded-full bg-slate-200 overflow-hidden">
                                                                                    <motion.div
                                                                                        className={`h-full ${doc.risk_analysis.level === 'High' ? 'bg-rose-500' : doc.risk_analysis.level === 'Medium' ? 'bg-amber-500' : 'bg-emerald-500'}`}
                                                                                        initial={{ width: 0 }}
                                                                                        animate={{ width: `${doc.risk_analysis.score * 100}%` }}
                                                                                        transition={{ duration: 1, ease: "easeOut" }}
                                                                                    />
                                                                                </div>
                                                                                <div className="flex justify-between mt-1">
                                                                                    <span className="text-[8px] font-bold text-slate-400 uppercase">Safe</span>
                                                                                    <span className="text-[8px] font-bold text-slate-400 uppercase">Critical Liability</span>
                                                                                </div>
                                                                            </div>
                                                                            <div className="w-1/3 bg-white p-3 rounded-xl border border-slate-100 italic text-[10px] text-slate-500">
                                                                                {doc.risk_analysis.reason ? (
                                                                                    <>
                                                                                        {doc.risk_analysis.level === 'High' ? "⚠️ " : doc.risk_analysis.level === 'Medium' ? "ℹ️ " : "✅ "}
                                                                                        {doc.risk_analysis.reason}
                                                                                    </>
                                                                                ) : (
                                                                                    doc.risk_analysis.level === 'High'
                                                                                        ? "⚠️ This document has high risk features. Human legal review recommended."
                                                                                        : doc.risk_analysis.level === 'Medium'
                                                                                            ? "ℹ️ Moderate complexity detected. standard review recommended."
                                                                                            : "✅ Document appears standard with minimal structural risks."
                                                                                )}
                                                                            </div>
                                                                        </div>
                                                                    </div>
                                                                </div>
                                                            </div>
                                                        </motion.div>
                                                    )}
                                                </AnimatePresence>
                                            </motion.div>
                                        ))}
                                    </div>

                                    {data.documents.length === 0 && (
                                        <div className="p-8 text-center">
                                            <p className="text-sm text-slate-400 italic">No documents found in the knowledge base.</p>
                                        </div>
                                    )}
                                </Card>
                            </motion.div>
                        </motion.div>
                    )}

                    {/* Empty State */}
                    {data && data.status === "empty" && (
                        <motion.div
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            className="text-center py-20"
                        >
                            <span className="text-4xl">📭</span>
                            <h3 className="text-lg font-bold text-slate-900 mt-4">No Embeddings Found</h3>
                            <p className="text-sm text-slate-500 mt-2 max-w-md mx-auto">
                                {data.message || "Upload documents to the knowledge base first, then come back to analyze them with deep learning."}
                            </p>
                            <Link href="/">
                                <Button className="mt-6 bg-slate-900 text-white rounded-xl px-6">
                                    Go Upload Documents
                                </Button>
                            </Link>
                        </motion.div>
                    )}

                    {/* Error State */}
                    {data && data.status === "error" && (
                        <motion.div
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            className="text-center py-20"
                        >
                            <span className="text-4xl">⚠️</span>
                            <h3 className="text-lg font-bold text-slate-900 mt-4">Analysis Error</h3>
                            <p className="text-sm text-rose-500 mt-2">{data.message}</p>
                        </motion.div>
                    )}
                </AnimatePresence>

                {/* Footer */}
                <footer className="mt-20 pt-8 border-t border-slate-200 text-center text-slate-400 text-xs tracking-tight">
                    &copy; 2026 SynapseOS Deep Learning Lab &bull; PyTorch Neural Networks &bull; BAAI/bge-small-en Embeddings
                </footer>
            </div>
        </main>
    );
}
