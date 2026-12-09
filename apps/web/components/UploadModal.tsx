"use client";

import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

interface UploadModalProps {
    open: boolean;
    onClose: () => void;
    userEmail: string;
    apiBase: string;
    accessToken: string;
}

interface ConflictDoc {
    existing_file_name: string;
    similarity_score: number;
    existing_timestamp: string;
    existing_content_preview: string;
}

interface UploadResult {
    status: string;
    upload_id: string;
    message: string;
    decision?: string;
    reason?: string;
    report_url?: string;
    conflict?: {
        has_conflict: boolean;
        conflict_type: string | null;
        conflicting_documents: ConflictDoc[];
        conflict_summary: string;
    };
}

interface UploadStatus {
    status: string;
    stage: string;
    details: string;
    trace?: { timestamp: string, message: string }[];
    result?: any;
}

export function UploadModal({
    uploaderEmail,
}: { uploaderEmail: string }) {
    const [isOpen, setIsOpen] = React.useState(false);
    const [file, setFile] = React.useState<File | null>(null);
    const [isUploading, setIsUploading] = React.useState(false);
    const [currentStatus, setCurrentStatus] = React.useState<UploadStatus | null>(null);
    const [result, setResult] = React.useState<UploadResult | null>(null);
    const [error, setError] = React.useState<string | null>(null);
    const [dragOver, setDragOver] = React.useState(false);
    const fileInputRef = React.useRef<HTMLInputElement>(null);

    // Dynamically resolve API base to match the browser's current hostname (localhost vs 127.0.0.1)
    const apiBase = typeof window !== 'undefined'
        ? `http://${window.location.hostname === 'localhost' ? '127.0.0.1' : window.location.hostname}:8000`
        : "http://127.0.0.1:8000";
    const accessToken = typeof window !== 'undefined' ? localStorage.getItem("token") || "" : "";

    function onClose() {
        setIsOpen(false);
        setFile(null);
        setResult(null);
        setError(null);
        setIsUploading(false);
        setCurrentStatus(null);
        setDragOver(false);
    }

    async function pollStatus(uploadId: string) {
        const interval = setInterval(async () => {
            try {
                const res = await fetch(`/api/upload-status/${uploadId}`);
                if (res.ok) {
                    const data: UploadStatus = await res.json();
                    setCurrentStatus(data);
                    if (data.status === "completed" || data.status === "error") {
                        clearInterval(interval);
                    }
                }
            } catch (err) {
                console.error("Polling error:", err);
            }
        }, 1500);
        return interval;
    }

    async function handleUpload() {
        try {
            if (!file) {
                setError("No file selected.");
                return;
            }
            setIsUploading(true);
            setError(null);
            setResult(null);
            setCurrentStatus({ status: "processing", stage: "INITIATING", details: "Handshaking with SynapseBrain..." });

            const formData = new FormData();
            formData.append("file", file);
            formData.append("uploader_email", uploaderEmail);
            formData.append("role_required", "user");

            const headers: Record<string, string> = {
                // DO NOT set Content-Type, browser handles it for FormData
            };
            if (accessToken) {
                headers["Authorization"] = `Bearer ${accessToken}`;
            }

            console.log("Initiating upload...", { fileName: file.name, size: file.size });

            const res = await fetch("/api/upload-document", {
                method: "POST",
                headers,
                body: formData,
            });

            if (!res.ok) {
                const data = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
                throw new Error(
                    typeof data.detail === "string" ? data.detail : `Upload Error: HTTP ${res.status}`
                );
            }

            const data = await res.json();
            if (!data.upload_id) throw new Error("Backend did not return a valid upload session ID.");

            const uploadId = data.upload_id;

            // Start polling
            const poll = async () => {
                try {
                    const statusRes = await fetch(`/api/upload-status/${uploadId}`);
                    if (!statusRes.ok) throw new Error(`Status check failed (${statusRes.status})`);

                    const statusData = await statusRes.json();
                    setCurrentStatus(statusData);

                    if (statusData.status === "processing" || statusData.status === "initiating") {
                        setTimeout(poll, 1500);
                    } else if (statusData.status === "completed") {
                        setIsUploading(false);
                        setResult(statusData.result || { status: "ingested", message: "Successfully processed." });
                    } else if (statusData.status === "error") {
                        setIsUploading(false);
                        setError(statusData.details || "The Neural Analyst encountered a conflict or error.");
                    }
                } catch (pe) {
                    console.error("Poll Error:", pe);
                    setTimeout(poll, 3000);
                }
            };
            poll();

        } catch (e) {
            console.error("Fatal Upload Error:", e);
            setError(e instanceof Error ? e.message : "A connection error occurred. Please refresh.");
            setIsUploading(false);
        }
    }

    function handleDrop(e: React.DragEvent) {
        e.preventDefault();
        setDragOver(false);
        const droppedFile = e.dataTransfer.files[0];
        if (droppedFile) setFile(droppedFile);
    }

    const STAGES = [
        { id: "EXTRACTING_TEXT", label: "Extraction", icon: "📑" },
        { id: "COMPLIANCE_SEARCH", label: "Knowledge Search", icon: "🔍" },
        { id: "AI_GOVERNANCE", label: "Multi-Agent Audit", icon: "🤖" },
        { id: "FINISHED", label: "Finalized", icon: "✅" },
    ];

    return (
        <>
            <Button
                onClick={() => setIsOpen(true)}
                className="bg-slate-900 text-white hover:bg-slate-800 rounded-xl"
            >
                Upload Document
            </Button>

            <AnimatePresence>
                {isOpen && (
                    <motion.div
                        className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-6"
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        onClick={onClose}
                    >
                        <motion.div
                            className="w-full max-w-2xl max-h-[85vh] overflow-y-auto"
                            initial={{ opacity: 0, scale: 0.95, y: 20 }}
                            animate={{ opacity: 1, scale: 1, y: 0 }}
                            exit={{ opacity: 0, scale: 0.95, y: 20 }}
                            onClick={(e) => e.stopPropagation()}
                        >
                            <Card className="p-8 shadow-2xl border-slate-200">
                                <div className="mb-6">
                                    <h2 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
                                        <span>📤</span> Upload Knowledge
                                    </h2>
                                    <p className="mt-1 text-slate-500 text-sm">
                                        Contribute new data to the SynapseOS brain.
                                    </p>
                                </div>

                                {/* Drag/Drop Area */}
                                {!result && !isUploading && (
                                    <div
                                        className={`relative group rounded-2xl border-2 border-dashed p-10 text-center transition-all cursor-pointer ${dragOver ? "border-slate-900 bg-slate-50" : "border-slate-200"
                                            }`}
                                        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                                        onDragLeave={() => setDragOver(false)}
                                        onDrop={handleDrop}
                                        onClick={() => fileInputRef.current?.click()}
                                    >
                                        <input ref={fileInputRef} type="file" accept=".pdf,.docx,.txt" className="hidden" onChange={(e) => {
                                            const f = e.target.files?.[0];
                                            if (f) setFile(f);
                                        }} />

                                        {file ? (
                                            <div className="space-y-2">
                                                <div className="text-4xl">📄</div>
                                                <p className="text-lg font-bold text-slate-900">{file.name}</p>
                                                <p className="text-sm text-slate-400">{(file.size / 1024).toFixed(1)} KB</p>
                                            </div>
                                        ) : (
                                            <div className="space-y-4">
                                                <div className="h-12 w-12 mx-auto rounded-full bg-slate-100 flex items-center justify-center group-hover:scale-110 transition-transform">
                                                    <span className="text-xl text-slate-600">📁</span>
                                                </div>
                                                <div>
                                                    <p className="text-slate-900 font-bold">Drop your document here</p>
                                                    <p className="text-xs text-slate-400 mt-1">PDF, DOCX, or TXT</p>
                                                </div>
                                            </div>
                                        )}
                                    </div>
                                )}

                                {/* Progress Stepper */}
                                {isUploading && currentStatus && (
                                    <div className="py-6 space-y-8">
                                        <div className="flex justify-between items-center px-4 relative">
                                            {/* Progress Bar Background */}
                                            <div className="absolute top-1/2 left-8 right-8 h-0.5 bg-slate-100 -translate-y-1/2 -z-10" />

                                            {STAGES.map((s, i) => {
                                                const isPast = STAGES.findIndex(st => st.id === currentStatus.stage) >= i;
                                                const isActive = currentStatus.stage === s.id;

                                                return (
                                                    <div key={s.id} className="flex flex-col items-center gap-3">
                                                        <motion.div
                                                            className={`w-10 h-10 rounded-full flex items-center justify-center border-2 transition-all ${isActive ? "bg-slate-900 border-slate-900 text-white scale-110 shadow-lg" :
                                                                isPast ? "bg-emerald-500 border-emerald-500 text-white" :
                                                                    "bg-white border-slate-200 text-slate-300"
                                                                }`}
                                                            animate={isActive ? { scale: [1, 1.1, 1] } : {}}
                                                            transition={{ repeat: Infinity, duration: 2 }}
                                                        >
                                                            {isPast && !isActive ? "✓" : s.icon}
                                                        </motion.div>
                                                        <span className={`text-[10px] font-bold uppercase tracking-wider ${isActive ? "text-slate-900" : "text-slate-400"}`}>
                                                            {s.label}
                                                        </span>
                                                    </div>
                                                );
                                            })}
                                        </div>

                                        <div className="text-center bg-slate-50 p-4 rounded-xl border border-slate-100">
                                            <p className="text-sm font-medium text-slate-600 animate-pulse">
                                                {currentStatus.details}
                                            </p>
                                        </div>

                                        {/* Neural Lifecycle Workflow */}
                                        <div className="space-y-4">
                                            <div className="flex items-center justify-between">
                                                <h4 className="text-xs font-black uppercase tracking-[0.2em] text-slate-400">Neural Lifecycle Workflow</h4>
                                                <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                                            </div>

                                            <div className="space-y-3 relative before:absolute before:left-[11px] before:top-2 before:bottom-2 before:w-px before:bg-slate-200">
                                                {currentStatus.trace && currentStatus.trace.length > 0 ? (
                                                    currentStatus.trace.map((t, idx) => (
                                                        <motion.div
                                                            key={idx}
                                                            initial={{ opacity: 0, x: -10 }}
                                                            animate={{ opacity: 1, x: 0 }}
                                                            className="flex gap-4 relative"
                                                        >
                                                            <div className="w-6 h-6 rounded-full bg-white border border-slate-200 flex items-center justify-center shrink-0 z-10 shadow-sm">
                                                                <div className="w-1.5 h-1.5 rounded-full bg-slate-900" />
                                                            </div>
                                                            <div className="pt-0.5 space-y-1">
                                                                <div className="flex items-center gap-3">
                                                                    <span className="text-[10px] font-mono text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded uppercase">{new Date(t.timestamp).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })}</span>
                                                                    <span className="text-xs font-bold text-slate-900">{t.message.split(':')[0]}</span>
                                                                </div>
                                                                <p className="text-xs text-slate-500 leading-relaxed italic">"{t.message}"</p>
                                                            </div>
                                                        </motion.div>
                                                    ))
                                                ) : (
                                                    <p className="text-xs text-slate-400 italic pl-10 py-4 italic">Establishing secure ingestion channel...</p>
                                                )}
                                            </div>
                                        </div>
                                    </div>
                                )}

                                {/* Result Handling */}
                                {result && (
                                    <div className="space-y-6">
                                        {result?.status === "ingested" ? (
                                            <div className="p-6 rounded-2xl bg-emerald-50 border border-emerald-100 text-center">
                                                <div className="text-4xl mb-4">✨</div>
                                                <h3 className="text-xl font-bold text-emerald-900">Categorized as Relevant</h3>
                                                <p className="text-emerald-700 mt-2 text-sm">{result?.message}</p>
                                                <div className="mt-3 p-3 bg-white/60 rounded-xl border border-emerald-100/50 text-xs italic text-emerald-800">
                                                    "The neural analyst confirmed this document aligns with corporate policy structures and has been absorbed into the knowledge graph."
                                                </div>
                                                {result?.report_url && (
                                                    <a href={result?.report_url} target="_blank" className="mt-4 inline-block text-xs font-bold text-emerald-600 hover:text-emerald-800">📄 VIEW FULL AUDIT REPORT →</a>
                                                )}
                                            </div>
                                        ) : result?.status === "irrelevant" || result?.decision === "irrelevant" ? (
                                            <div className="p-6 rounded-2xl bg-amber-50 border border-amber-200">
                                                <div className="flex items-center gap-4 mb-4">
                                                    <div className="w-12 h-12 rounded-full bg-amber-100 flex items-center justify-center text-3xl">
                                                        👽
                                                    </div>
                                                    <div>
                                                        <h3 className="font-bold text-lg text-amber-900">Document Flagged: Irrelevant</h3>
                                                        <p className="text-sm text-amber-700 uppercase tracking-widest font-bold">Upload Rejected</p>
                                                    </div>
                                                </div>
                                                <div className="p-4 bg-white rounded-xl border border-amber-100 shadow-sm relative overflow-hidden">
                                                    <div className="absolute top-0 left-0 w-1 h-full bg-amber-400" />
                                                    <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Automated Categorization Feedback</p>
                                                    {(() => {
                                                        const reasonStr = result?.reason || "This document appears to be outside the scope of acceptable corporate knowledge.";
                                                        if (!reasonStr.includes(" - ") && !reasonStr.match(/(Conflict Type:|Conflicting with|LLM Reasoning)/)) {
                                                            return <p className="text-sm font-medium text-slate-700 italic">"{reasonStr}"</p>;
                                                        }
                                                        const points = reasonStr.split(/(?=Conflict Type:)|(?=Conflicting with \d+)| - |(?=LLM Reasoning Trace:)/g).filter(Boolean);
                                                        return (
                                                            <ul className="text-xs text-slate-700 space-y-1.5 list-none">
                                                                {points.map((pt, i) => {
                                                                    const cleanText = pt.trim().replace(/^-\s*/, '');
                                                                    if (!cleanText) return null;
                                                                    const isHeader = cleanText.includes("CONFLICT DETECTED:") || cleanText.includes("LLM Reasoning Trace:") || cleanText.includes("Conflict Type:");
                                                                    return (
                                                                        <li key={i} className={`leading-relaxed relative pl-4 ${isHeader ? 'font-bold' : ''}`}>
                                                                            <span className="absolute left-0 top-1.5 w-1.5 h-1.5 rounded-full bg-amber-400 opacity-60"></span>
                                                                            {cleanText}
                                                                        </li>
                                                                    );
                                                                })}
                                                            </ul>
                                                        )
                                                    })()}
                                                </div>
                                                {result?.report_url && (
                                                    <a href={result?.report_url} target="_blank" className="mt-4 inline-block text-xs font-bold text-amber-600 hover:text-amber-800">📄 READ STRUCTURAL OUTLIER REPORT →</a>
                                                )}
                                            </div>
                                        ) : (
                                            <div className="space-y-4">
                                                <div className="p-6 rounded-2xl bg-slate-900 text-white shadow-xl">
                                                    <div className="flex items-center gap-4">
                                                        <div className="w-12 h-12 rounded-full bg-white/10 flex items-center justify-center text-2xl">
                                                            {result?.status?.includes("complete") ? "🤖" : "⚠️"}
                                                        </div>
                                                        <div>
                                                            <h3 className="font-bold text-lg">Autonomous Review Result</h3>
                                                            <p className="text-sm text-slate-300 uppercase tracking-widest font-semibold">
                                                                Decision: {result?.decision || "Conflict Detected"}
                                                            </p>
                                                        </div>
                                                    </div>

                                                    {result?.reason && (
                                                        <div className="mt-4 p-4 bg-white/5 rounded-lg border border-white/10">
                                                            {(() => {
                                                                const reasonStr = result.reason;
                                                                // If it's a short/simple reason, just print it.
                                                                if (!reasonStr.includes(" - ") && !reasonStr.match(/(Conflict Type:|Conflicting with|LLM Reasoning)/)) {
                                                                    return <p className="text-xs italic text-slate-200">"{reasonStr}"</p>;
                                                                }
                                                                // Split the giant text blob automatically by structural keywords
                                                                const points = reasonStr.split(/(?=Conflict Type:)|(?=Conflicting with \d+)| - |(?=LLM Reasoning Trace:)/g).filter(Boolean);
                                                                return (
                                                                    <ul className="text-[11px] text-slate-300 space-y-2 list-none">
                                                                        {points.map((pt, i) => {
                                                                            const cleanText = pt.trim().replace(/^-\s*/, '');
                                                                            if (!cleanText) return null;
                                                                            // Highlight keys for better UX reading
                                                                            const isHeader = cleanText.includes("CONFLICT DETECTED:") || cleanText.includes("LLM Reasoning Trace:") || cleanText.includes("Conflict Type:");
                                                                            return (
                                                                                <li key={i} className={`leading-relaxed relative pl-4 ${isHeader ? 'text-slate-100 font-semibold mb-1' : ''}`}>
                                                                                    <span className="absolute left-0 top-1.5 w-1.5 h-1.5 rounded-full bg-emerald-500 opacity-60"></span>
                                                                                    {cleanText}
                                                                                </li>
                                                                            );
                                                                        })}
                                                                    </ul>
                                                                )
                                                            })()}
                                                        </div>
                                                    )}

                                                    {result?.report_url && (
                                                        <a
                                                            href={result?.report_url}
                                                            target="_blank"
                                                            className="mt-4 inline-flex items-center gap-2 text-xs font-bold text-emerald-400 hover:text-emerald-300 transition-colors"
                                                        >
                                                            📄 VIEW FULL AUDIT REPORT →
                                                        </a>
                                                    )}
                                                </div>

                                                {result.conflict?.conflicting_documents.map((doc, i) => (
                                                    <div key={i} className="p-4 rounded-xl border border-slate-200 bg-slate-50">
                                                        <div className="flex justify-between items-start mb-2">
                                                            <p className="font-bold text-slate-900 text-xs">📄 {doc.existing_file_name}</p>
                                                            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-700 uppercase">
                                                                {result.conflict?.conflict_type}
                                                            </span>
                                                        </div>
                                                        <p className="text-[10px] text-slate-500 italic line-clamp-2">
                                                            "{doc.existing_content_preview}"
                                                        </p>
                                                    </div>
                                                ))}
                                            </div>
                                        )}
                                    </div>
                                )}

                                {error && (
                                    <div className="mt-4 p-4 rounded-xl bg-red-50 border border-red-100 text-sm text-red-600 font-medium text-center">
                                        ❌ {error}
                                    </div>
                                )}

                                <div className="mt-8 flex gap-3 justify-end border-t pt-6">
                                    <Button variant="ghost" className="rounded-xl text-slate-500" onClick={onClose}>
                                        {result ? "Close" : "Cancel"}
                                    </Button>
                                    {!result && !isUploading && (
                                        <Button
                                            onClick={handleUpload}
                                            disabled={!file}
                                            className="px-8 rounded-xl bg-slate-900 text-white hover:bg-slate-800 shadow-lg"
                                        >
                                            Confirm Upload
                                        </Button>
                                    )}
                                </div>
                            </Card>
                        </motion.div>
                    </motion.div>
                )}
            </AnimatePresence>
        </>
    );
}
