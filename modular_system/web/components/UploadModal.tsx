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
    conflict?: {
        has_conflict: boolean;
        conflict_type: string | null;
        conflicting_documents: ConflictDoc[];
        conflict_summary: string;
    };
}

export function UploadModal({
    uploaderEmail,
}: { uploaderEmail: string }) {
    const [isOpen, setIsOpen] = React.useState(false);
    const [file, setFile] = React.useState<File | null>(null);
    const [isUploading, setIsUploading] = React.useState(false);
    const [result, setResult] = React.useState<UploadResult | null>(null);
    const [error, setError] = React.useState<string | null>(null);
    const [dragOver, setDragOver] = React.useState(false);
    const fileInputRef = React.useRef<HTMLInputElement>(null);

    const apiBase = "http://localhost:8000";
    const accessToken = typeof window !== 'undefined' ? localStorage.getItem("token") || "" : "";

    function onClose() {
        setIsOpen(false);
        setFile(null);
        setResult(null);
        setError(null);
        setIsUploading(false);
        setDragOver(false);
    }

    async function handleUpload() {
        if (!file) return;
        setIsUploading(true);
        setError(null);
        setResult(null);

        try {
            const formData = new FormData();
            formData.append("file", file);
            formData.append("uploader_email", uploaderEmail);
            formData.append("role_required", "user");

            const headers: Record<string, string> = {};
            if (accessToken) {
                headers["Authorization"] = `Bearer ${accessToken}`;
            }

            const res = await fetch(`${apiBase}/upload-document`, {
                method: "POST",
                headers,
                body: formData,
            });

            if (!res.ok) {
                const data = await res.json().catch(() => ({ detail: "Upload failed" }));
                throw new Error(
                    typeof data.detail === "string" ? data.detail : `Upload failed (${res.status})`
                );
            }

            const data: UploadResult = await res.json();
            setResult(data);
        } catch (e) {
            setError(e instanceof Error ? e.message : "Upload failed.");
        } finally {
            setIsUploading(false);
        }
    }

    function handleDrop(e: React.DragEvent) {
        e.preventDefault();
        setDragOver(false);
        const droppedFile = e.dataTransfer.files[0];
        if (droppedFile) setFile(droppedFile);
    }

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
                                    <p className="mt-2 text-slate-500">
                                        Contribute new data to the SynapseOS brain. Our LLM-based
                                        governance layer will scan for factual conflicts.
                                    </p>
                                </div>

                                {/* Drag/Drop Area */}
                                {!result && (
                                    <div
                                        className={`relative group rounded-2xl border-2 border-dashed p-12 text-center transition-all cursor-pointer ${dragOver ? "border-slate-900 bg-slate-50 scale-[0.99]" : "border-slate-200 hover:border-slate-400"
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
                                                <div className="h-16 w-16 mx-auto rounded-full bg-slate-100 flex items-center justify-center group-hover:scale-110 transition-transform">
                                                    <span className="text-2xl text-slate-600">📁</span>
                                                </div>
                                                <div>
                                                    <p className="text-slate-900 font-bold">Drop your document here</p>
                                                    <p className="text-sm text-slate-400 mt-1">PDF, DOCX, or TXT (Max 10MB)</p>
                                                </div>
                                            </div>
                                        )}
                                    </div>
                                )}

                                {/* Result Handling */}
                                {result && (
                                    <div className="space-y-6">
                                        {result.status === "ingested" ? (
                                            <div className="p-6 rounded-2xl bg-emerald-50 border border-emerald-100 text-center">
                                                <div className="text-4xl mb-4">✨</div>
                                                <h3 className="text-xl font-bold text-emerald-900">Successfully Ingested</h3>
                                                <p className="text-emerald-700 mt-2">{result.message}</p>
                                            </div>
                                        ) : (
                                            <div className="space-y-4">
                                                <div className="p-6 rounded-2xl bg-amber-50 border border-amber-100">
                                                    <div className="flex items-center gap-3">
                                                        <span className="text-2xl">⚠️</span>
                                                        <div>
                                                            <h3 className="font-bold text-amber-900">Factual Conflict Detected</h3>
                                                            <p className="text-sm text-amber-700">Similarity {" > "} 90% found in knowledge base.</p>
                                                        </div>
                                                    </div>
                                                </div>

                                                {result.conflict?.conflicting_documents.map((doc, i) => (
                                                    <div key={i} className="p-4 rounded-xl border border-slate-200 bg-slate-50">
                                                        <div className="flex justify-between items-start mb-2">
                                                            <p className="font-bold text-slate-900 text-sm">📄 {doc.existing_file_name}</p>
                                                            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-700 uppercase">
                                                                {result.conflict?.conflict_type}
                                                            </span>
                                                        </div>
                                                        <p className="text-xs text-slate-500 italic line-clamp-2">
                                                            "{doc.existing_content_preview}"
                                                        </p>
                                                    </div>
                                                ))}

                                                <div className="p-4 rounded-xl bg-slate-900 text-white text-xs">
                                                    <p className="flex items-center gap-2">
                                                        <span className="animate-pulse">📧</span>
                                                        Request sent to mvedika112005@gmail.com for approval.
                                                    </p>
                                                </div>
                                            </div>
                                        )}
                                    </div>
                                )}

                                {error && (
                                    <div className="mt-4 p-4 rounded-xl bg-red-50 border border-red-100 text-sm text-red-600 font-medium">
                                        ❌ {error}
                                    </div>
                                )}

                                <div className="mt-8 flex gap-3 justify-end">
                                    <Button variant="ghost" className="rounded-xl" onClick={onClose}>
                                        {result ? "Finish" : "Cancel"}
                                    </Button>
                                    {!result && (
                                        <Button
                                            onClick={handleUpload}
                                            disabled={!file || isUploading}
                                            className="px-8 rounded-xl bg-slate-900 text-white"
                                        >
                                            {isUploading ? "Analyzing..." : "Confirm Upload"}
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
