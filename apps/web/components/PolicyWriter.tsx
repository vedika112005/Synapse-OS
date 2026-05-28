"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";

interface Risk {
    risk_level: "high" | "medium" | "low";
    description: string;
    mitigation: string;
}

interface Conflict {
    existing_file_name: string;
    conflict_type: string;
    analysis: string;
    similarity_score?: number;
    existing_content_preview?: string;
}

interface VerificationResult {
    department: string;
    category_reasoning: string;
    risks: Risk[];
    conflicts: Conflict[];
    suggestions: string[];
}

export function PolicyWriter() {
    const [title, setTitle] = React.useState("");
    const [content, setContent] = React.useState("");
    const [roleRequired, setRoleRequired] = React.useState("general");
    const [isVerifying, setIsVerifying] = React.useState(false);
    const [isPublishing, setIsPublishing] = React.useState(false);
    const [verification, setVerification] = React.useState<VerificationResult | null>(null);
    const [editableSuggestions, setEditableSuggestions] = React.useState<string[]>([]);
    const [publishStatus, setPublishStatus] = React.useState<{ status: string; message: string; pdfUrl?: string } | null>(null);
    const [error, setError] = React.useState<string | null>(null);
    const apiBase = "http://localhost:8000";

    // Sync editableSuggestions when verification data arrives/changes
    React.useEffect(() => {
        if (verification?.suggestions) {
            setEditableSuggestions(verification.suggestions);
        } else {
            setEditableSuggestions([]);
        }
    }, [verification]);

    async function handleVerify() {
        if (!title.trim() || !content.trim()) {
            setError("Title and policy content cannot be empty.");
            return;
        }

        setIsVerifying(true);
        setError(null);
        setVerification(null);
        setPublishStatus(null);

        const token = localStorage.getItem("token");
        try {
            const res = await fetch(`${apiBase}/verify-policy`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`
                },
                body: JSON.stringify({
                    title,
                    content,
                    role_required: roleRequired
                })
            });

            if (!res.ok) {
                const data = await res.json().catch(() => ({ detail: "Verification failed." }));
                throw new Error(data.detail || "Server verification error.");
            }

            const data: VerificationResult = await res.json();
            setVerification(data);
            setEditableSuggestions(data.suggestions || []);
        } catch (err: any) {
            setError(err.message || "Failed to contact verification engine.");
        } finally {
            setIsVerifying(false);
        }
    }

    async function handlePublish() {
        if (!title.trim() || !content.trim() || !verification) return;

        setIsPublishing(true);
        setError(null);

        const token = localStorage.getItem("token");
        try {
            const res = await fetch(`${apiBase}/create-policy-direct`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`
                },
                body: JSON.stringify({
                    title,
                    content,
                    department: verification.department,
                    role_required: roleRequired
                })
            });

            if (!res.ok) {
                const data = await res.json().catch(() => ({ detail: "Publishing failed." }));
                throw new Error(data.detail || "Server error while publishing.");
            }

            const data = await res.json();
            setPublishStatus({
                status: "success",
                message: data.message,
                pdfUrl: data.pdf_name ? `${apiBase}/files/${data.pdf_name}` : undefined
            });
            // Clear content on success
            setTitle("");
            setContent("");
            setVerification(null);
        } catch (err: any) {
            setError(err.message || "Failed to publish policy.");
        } finally {
            setIsPublishing(false);
        }
    }

    const applySuggestion = (index: number) => {
        const suggestion = editableSuggestions[index];
        if (!suggestion) return;

        const timestamp = new Date().toLocaleDateString();
        const amendmentBlock = `\n\n---
### 💡 LLM Amendment (Applied ${timestamp})
${suggestion}
---`;
        setContent(prev => prev + amendmentBlock);
    };

    const updateSuggestion = (index: number, value: string) => {
        setEditableSuggestions(prev => {
            const next = [...prev];
            next[index] = value;
            return next;
        });
    };

    return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
            {/* Editor Panel */}
            <Card className="p-6 rounded-2xl border border-slate-200 bg-white shadow-xl">
                <h3 className="text-lg font-bold text-slate-900 mb-2">✍️ Direct Policy Workspace</h3>
                <p className="text-sm text-slate-500 mb-6">
                    Compose policies directly in Markdown or plain text. Verify drafts using the LLM auditor before publishing.
                </p>

                <div className="space-y-6">
                    <div>
                        <label className="block text-xs font-bold text-slate-500 uppercase mb-2">Policy Title</label>
                        <Input
                            placeholder="e.g. Employee Social Media Code of Conduct"
                            value={title}
                            onChange={(e) => setTitle(e.target.value)}
                            className="rounded-xl border-slate-200 focus-visible:ring-slate-900"
                        />
                    </div>

                    <div>
                        <label className="block text-xs font-bold text-slate-500 uppercase mb-2">Target Visibility Role</label>
                        <select
                            value={roleRequired}
                            onChange={(e) => setRoleRequired(e.target.value)}
                            className="w-full h-10 px-3 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-slate-900"
                        >
                            <option value="general">General (Everyone)</option>
                            <option value="user">User (Employees & Managers)</option>
                            <option value="admin">Admin Only</option>
                        </select>
                    </div>

                    <div>
                        <label className="block text-xs font-bold text-slate-500 uppercase mb-2">Policy Body (Markdown Supported)</label>
                        <textarea
                            rows={12}
                            placeholder="Draft your organization policy statement here..."
                            value={content}
                            onChange={(e) => setContent(e.target.value)}
                            className="w-full p-4 rounded-xl border border-slate-200 text-sm font-sans focus:outline-none focus:ring-2 focus:ring-slate-900 resize-y"
                        />
                    </div>

                    {error && (
                        <div className="p-4 rounded-xl bg-red-50 border border-red-100 text-sm text-red-700 font-medium">
                            ❌ {error}
                        </div>
                    )}

                    {publishStatus && (
                        <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-100 text-sm text-emerald-700 font-medium space-y-2">
                            <div className="flex items-center gap-2">
                                <span>✨ {publishStatus.message}</span>
                            </div>
                            {publishStatus.pdfUrl && (
                                <Button
                                    variant="secondary"
                                    size="sm"
                                    onClick={() => window.open(publishStatus.pdfUrl!, '_blank')}
                                    className="bg-white border border-emerald-200 text-emerald-700 hover:bg-emerald-100 text-xs py-1 h-8 rounded-lg"
                                >
                                    📄 View Generated PDF
                                </Button>
                            )}
                        </div>
                    )}

                    <div className="flex justify-end gap-3 pt-2">
                        <Button
                            variant="secondary"
                            onClick={handleVerify}
                            disabled={isVerifying || !title.trim() || !content.trim()}
                            className="rounded-xl px-6"
                        >
                            {isVerifying ? "Verifying..." : "Verify Policy"}
                        </Button>
                        <Button
                            onClick={handlePublish}
                            disabled={isPublishing || !verification}
                            className="bg-slate-900 text-white hover:bg-slate-800 rounded-xl px-6"
                        >
                            {isPublishing ? "Publishing..." : "Publish Policy"}
                        </Button>
                    </div>
                </div>
            </Card>

            {/* Analysis & Suggestions Panel */}
            <div className="space-y-6">
                <AnimatePresence mode="wait">
                    {isVerifying && (
                        <motion.div
                            initial={{ opacity: 0, scale: 0.98 }}
                            animate={{ opacity: 1, scale: 1 }}
                            exit={{ opacity: 0 }}
                            className="p-12 text-center bg-white border border-slate-200 rounded-2xl shadow-xl space-y-4"
                        >
                            <div className="h-12 w-12 mx-auto rounded-full border-4 border-slate-100 border-t-slate-900 animate-spin" />
                            <h4 className="font-bold text-slate-900">Auditing Proposed Policy...</h4>
                            <p className="text-xs text-slate-400 max-w-sm mx-auto">
                                The compliance agent is scanning vector stores for conflicts, identifying security/legal risks, and assessing taxonomy.
                            </p>
                        </motion.div>
                    )}

                    {!isVerifying && !verification && !publishStatus && (
                        <div className="p-12 text-center border-2 border-dashed border-slate-200 bg-slate-50/50 rounded-2xl">
                            <span className="text-4xl mb-4 block">🤖</span>
                            <h4 className="font-bold text-slate-950">AI Governance Co-Pilot</h4>
                            <p className="text-xs text-slate-500 max-w-xs mx-auto mt-2">
                                Write or paste a draft on the left, then click **Verify Policy** to run real-time risk checks and get suggestions.
                            </p>
                        </div>
                    )}

                    {!isVerifying && verification && (
                        <motion.div
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="space-y-6"
                        >
                            {/* Department Card */}
                            <Card className="p-6 rounded-2xl border border-slate-200 bg-white shadow-xl">
                                <h4 className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-3">Classification Verdict</h4>
                                <div className="flex items-center gap-3 mb-2">
                                    <span className="text-[10px] bg-slate-900 text-white font-bold px-3 py-1 rounded-full uppercase tracking-wider">
                                        {verification.department}
                                    </span>
                                    <span className="text-xs text-slate-500">Inferred Category</span>
                                </div>
                                <p className="text-xs text-slate-600 italic bg-slate-50 p-3 rounded-lg border border-slate-100 mt-2">
                                    "{verification.category_reasoning}"
                                </p>
                            </Card>

                            {/* Risks Card */}
                            <Card className="p-6 rounded-2xl border border-slate-200 bg-white shadow-xl">
                                <h4 className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-4">Risk & Compliance Assessment</h4>
                                {verification.risks.length > 0 ? (
                                    <div className="space-y-3">
                                        {verification.risks.map((risk, i) => (
                                            <div
                                                key={i}
                                                className={`p-4 rounded-xl border ${risk.risk_level === 'high' ? 'bg-red-50/40 border-red-100' :
                                                    risk.risk_level === 'medium' ? 'bg-amber-50/40 border-amber-100' :
                                                        'bg-blue-50/40 border-blue-100'
                                                    }`}
                                            >
                                                <div className="flex items-center gap-2 mb-2">
                                                    <span className={`text-[8px] font-bold uppercase tracking-wider px-2 py-0.5 rounded ${risk.risk_level === 'high' ? 'bg-red-200 text-red-800' :
                                                        risk.risk_level === 'medium' ? 'bg-amber-200 text-amber-800' :
                                                            'bg-blue-200 text-blue-800'
                                                        }`}>
                                                        {risk.risk_level} Risk
                                                    </span>
                                                </div>
                                                <p className="text-xs font-semibold text-slate-900">{risk.description}</p>
                                                <p className="text-[11px] text-slate-500 mt-1.5 border-t border-slate-100/50 pt-1.5">
                                                    <strong>Mitigation:</strong> {risk.mitigation}
                                                </p>
                                            </div>
                                        ))}
                                    </div>
                                ) : (
                                    <p className="text-xs text-emerald-600 font-medium">✅ Policy looks fully compliant with no major risks detected.</p>
                                )}
                            </Card>

                            {/* Conflicts Card */}
                            <Card className="p-6 rounded-2xl border border-slate-200 bg-white shadow-xl">
                                <h4 className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-4">Database Conflict Check</h4>
                                {verification.conflicts.length > 0 ? (
                                    <div className="space-y-3">
                                        {verification.conflicts.map((conf, i) => (
                                            <div key={i} className="p-4 rounded-xl border border-slate-150 bg-slate-50">
                                                <div className="flex justify-between items-center mb-2">
                                                    <span className="text-xs font-bold text-slate-900">📄 {conf.existing_file_name}</span>
                                                    <span className="text-[8px] font-bold px-2 py-0.5 rounded bg-amber-100 text-amber-800 uppercase">
                                                        {conf.conflict_type.replace('_', ' ')}
                                                    </span>
                                                </div>
                                                <p className="text-xs text-slate-600">{conf.analysis}</p>
                                                {conf.existing_content_preview && (
                                                    <div className="mt-2 text-[10px] text-slate-400 bg-white p-3 rounded-xl border border-slate-100 italic">
                                                        "{conf.existing_content_preview}"
                                                    </div>
                                                )}
                                            </div>
                                        ))}
                                    </div>
                                ) : (
                                    <p className="text-xs text-slate-500">✅ No factual overlaps or version conflicts detected in the knowledge store.</p>
                                )}
                            </Card>

                            {/* Suggestions Card */}
                            <Card className="p-6 rounded-2xl border border-slate-200 bg-white shadow-xl">
                                <h4 className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-4">Improvement Suggestions</h4>
                                {verification.suggestions.length > 0 ? (
                                    <div className="space-y-4">
                                        {editableSuggestions.map((sug, i) => (
                                            <div key={i} className="flex flex-col gap-3 p-4 rounded-xl border border-slate-200 bg-white shadow-sm hover:border-slate-300 transition-all">
                                                <div className="relative group">
                                                    <textarea
                                                        value={sug}
                                                        onChange={(e) => updateSuggestion(i, e.target.value)}
                                                        rows={3}
                                                        className="w-full text-xs text-slate-600 leading-relaxed bg-slate-50/50 border border-slate-100 rounded-lg p-3 focus:outline-none focus:ring-2 focus:ring-slate-900 focus:bg-white transition-all resize-y"
                                                        placeholder="Edit this suggestion before appending..."
                                                    />
                                                    <div className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity">
                                                        <span className="text-[8px] bg-slate-900 text-white px-1.5 py-0.5 rounded uppercase font-bold tracking-tighter">Editable</span>
                                                    </div>
                                                </div>
                                                <div className="flex justify-end pt-1">
                                                    <Button
                                                        size="sm"
                                                        onClick={() => applySuggestion(i)}
                                                        className="h-8 text-[10px] bg-slate-900 text-white hover:bg-slate-800 rounded-lg whitespace-nowrap shadow-sm px-4 flex items-center gap-1.5"
                                                    >
                                                        <span className="text-lg">＋</span> Append Clause
                                                    </Button>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                ) : (
                                    <p className="text-xs text-slate-500">Draft content is highly clear and covers requirements.</p>
                                )}
                            </Card>
                        </motion.div>
                    )}
                </AnimatePresence>
            </div>
        </div>
    );
}
