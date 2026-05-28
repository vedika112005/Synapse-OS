"use client";

import { useState, useEffect } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { motion, AnimatePresence } from "framer-motion";

export function EnterpriseVault() {
    const [documents, setDocuments] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [user, setUser] = useState<any>(null);
    const [actionLoading, setActionLoading] = useState<string | null>(null);

    useEffect(() => {
        const userInfo = localStorage.getItem("user");
        if (userInfo) setUser(JSON.parse(userInfo));

        const fetchDocs = async () => {
            const token = localStorage.getItem("token");
            if (!token) return;

            try {
                const res = await fetch("/api/all-documents", {
                    headers: { Authorization: `Bearer ${token}` },
                });
                if (res.ok) {
                    const data = await res.json();
                    setDocuments(data.documents || []);
                }
            } catch (err) {
                console.error("Vault fetch failed", err);
                setError("Your session may have expired. Please re-login to access the Vault.");
            } finally {
                setLoading(false);
            }
        };

        fetchDocs();
    }, []);

    const [error, setError] = useState<string | null>(null);

    const handleAction = async (upload_id: string, action: 'approve' | 'reject') => {
        const token = localStorage.getItem("token");
        setActionLoading(upload_id);
        try {
            const res = await fetch("/api/resolve-conflict-api", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`
                },
                body: JSON.stringify({ upload_id, action })
            });
            if (res.ok) {
                // Refresh list
                setDocuments(prev => prev.map(d => d.upload_id === upload_id ? { ...d, status: action === 'approve' ? 'approved' : 'rejected' } : d));
            } else {
                alert("Action failed.");
            }
        } catch (err) {
            console.error("Action error", err);
        } finally {
            setActionLoading(null);
        }
    };

    const handleDelete = async (upload_id: string) => {
        if (!confirm("Are you sure you want to permanently delete this document? This will remove all AI vectors and wipe the actual file.")) return;

        const token = localStorage.getItem("token");
        setActionLoading(upload_id);
        try {
            const res = await fetch(`/api/document/${upload_id}`, {
                method: "DELETE",
                headers: { Authorization: `Bearer ${token}` }
            });
            if (res.ok) {
                setDocuments(prev => prev.filter(d => d.upload_id !== upload_id));
            } else {
                alert("Failed to delete document.");
            }
        } catch (err) {
            console.error("Delete failed", err);
        } finally {
            setActionLoading(null);
        }
    };

    if (loading) return <p className="text-sm text-slate-500 italic py-8 text-center">Opening Enterprise Vault...</p>;

    const isAdmin = user?.role === 'admin' || user?.role === 'super_admin';

    return (
        <Card className="rounded-2xl border-slate-200 bg-white p-8 shadow-xl overflow-hidden border">
            <div className="mb-6 flex items-center justify-between">
                <div>
                    <h3 className="text-lg font-bold text-slate-900">
                        🗃️ Enterprise Knowledge Vault
                    </h3>
                    <p className="text-sm text-slate-500 mt-1">
                        Central registry of all knowledge assets within the SynapseOS brain, including pending and approved documents.
                        {isAdmin ? " Admin control mode active." : " View and download access enabled for all corporate data."}
                    </p>
                </div>
            </div>

            {error && (
                <div className="mb-6 p-4 rounded-xl bg-amber-50 border border-amber-100 text-amber-700 text-sm font-medium text-center">
                    ⚠️ {error}
                </div>
            )}

            <div className="space-y-4">
                <AnimatePresence>
                    {documents.length > 0 ? (
                        documents.map((doc) => (
                            <motion.div
                                key={doc.upload_id}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, scale: 0.95 }}
                                className="group p-5 rounded-2xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 bg-slate-50/30 hover:bg-slate-50 border-slate-200"
                            >
                                <div className="space-y-1 flex-1">
                                    <div className="flex items-center gap-3">
                                        <p className="font-bold text-slate-900 text-base">📄 {doc.file_name}</p>
                                        <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider flex items-center gap-1 border ${doc.status === 'approved'
                                            ? 'bg-emerald-100 text-emerald-700 border-emerald-200' :
                                            doc.status === 'rejected' ? 'bg-rose-100 text-rose-700 border-rose-200' :
                                                'bg-amber-100 text-amber-700 border-amber-200'}`}>
                                            <span className={`h-1 w-1 rounded-full ${doc.status === 'approved' ? 'bg-emerald-600' : doc.status === 'rejected' ? 'bg-rose-600' : 'bg-amber-600'} animate-pulse`}></span>
                                            {doc.status === 'rejected' ? 'Vetoed' : doc.status}
                                        </span>
                                    </div>
                                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-400 font-medium mt-2">
                                        <span>Uploaded By: {doc.uploaded_by}</span>
                                        <span className="h-1 w-1 rounded-full bg-slate-300"></span>
                                        <span>Date: {doc.created_at?.slice(0, 10) || "Unknown"}</span>
                                        <span className="h-1 w-1 rounded-full bg-slate-300"></span>
                                        <span className="font-mono text-[9px] text-slate-300">UID: {doc.upload_id.split("-")[0]}</span>
                                    </div>
                                </div>

                                <div className="flex items-center gap-2">
                                    <Button
                                        size="sm"
                                        onClick={() => window.open(doc.download_url, '_blank')}
                                        className="h-8 px-4 text-xs font-bold bg-indigo-50 text-indigo-700 border-indigo-100 hover:bg-indigo-600 hover:text-white rounded-lg transition-colors border"
                                    >
                                        View / Download
                                    </Button>

                                    {isAdmin && (
                                        <div className="flex items-center gap-1">
                                            {doc.status === 'pending_review' && (
                                                <>
                                                    <Button
                                                        size="sm"
                                                        onClick={() => handleAction(doc.upload_id, 'approve')}
                                                        disabled={!!actionLoading}
                                                        className="h-8 px-3 text-[10px] font-bold bg-emerald-50 text-emerald-600 border border-emerald-100 hover:bg-emerald-600 hover:text-white rounded-lg transition-colors"
                                                    >
                                                        Approve
                                                    </Button>
                                                    <Button
                                                        size="sm"
                                                        onClick={() => handleAction(doc.upload_id, 'reject')}
                                                        disabled={!!actionLoading}
                                                        className="h-8 px-3 text-[10px] font-bold bg-rose-50 text-rose-600 border border-rose-100 hover:bg-rose-600 hover:text-white rounded-lg transition-colors"
                                                    >
                                                        Reject
                                                    </Button>
                                                </>
                                            )}
                                            {doc.status === 'rejected' && (
                                                <Button
                                                    size="sm"
                                                    onClick={() => handleAction(doc.upload_id, 'approve')}
                                                    disabled={!!actionLoading}
                                                    className="h-8 px-3 text-[10px] font-bold bg-white border border-slate-200 text-slate-600 hover:bg-emerald-600 hover:text-white rounded-lg transition-colors"
                                                >
                                                    Re-Authorize
                                                </Button>
                                            )}
                                            <Button
                                                size="sm"
                                                onClick={() => handleDelete(doc.upload_id)}
                                                disabled={actionLoading === doc.upload_id}
                                                className="h-8 px-3 text-[10px] uppercase font-bold tracking-wider bg-rose-50 text-rose-600 border border-rose-200 hover:bg-rose-600 hover:text-white rounded-lg transition-colors"
                                            >
                                                {actionLoading === doc.upload_id ? "..." : "Delete Permanently"}
                                            </Button>
                                        </div>
                                    )}
                                </div>
                            </motion.div>
                        ))
                    ) : (
                        <div className="text-center py-16 rounded-2xl border-2 border-dashed border-slate-100 bg-slate-50/50">
                            <span className="text-5xl mb-4 block filter grayscale opacity-50">📂</span>
                            <p className="text-slate-900 font-bold text-lg">Knowledge Vault is Empty</p>
                            <p className="text-sm text-slate-400 mt-2">No documents have been fully approved and ingested yet.</p>
                        </div>
                    )}
                </AnimatePresence>
            </div>
        </Card>
    );
}
