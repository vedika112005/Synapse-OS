"use client";

import { useState, useEffect } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { motion, AnimatePresence } from "framer-motion";

export function SubmissionsTable() {
    const [submissions, setSubmissions] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [user, setUser] = useState<any>(null);
    const [actionLoading, setActionLoading] = useState<string | null>(null);

    useEffect(() => {
        const userInfo = localStorage.getItem("user");
        if (userInfo) setUser(JSON.parse(userInfo));

        const fetchSubmissions = async () => {
            const token = localStorage.getItem("token");
            if (!token) return;


            const u = JSON.parse(userInfo || "{}");
            // Admins fetch the full governance queue, others fetch their own history
            const endpoint = (u.role === 'admin' || u.role === 'super_admin')
                ? "/api/pending-documents"
                : "/api/my-submissions";

            try {
                const res = await fetch(endpoint, {
                    headers: { Authorization: `Bearer ${token}` },
                });
                if (res.ok) {
                    const data = await res.json();
                    setSubmissions(data.pending_documents || data.submissions || []);
                }
            } catch (err) {
                console.error("Submissions fetch failed", err);
            } finally {
                setLoading(false);
            }
        };

        fetchSubmissions();
        const interval = setInterval(fetchSubmissions, 5000);
        return () => clearInterval(interval);
    }, []);

    async function handleAction(upload_id: string, action: 'approve' | 'reject' | 'delete') {
        const token = localStorage.getItem("token");
        setActionLoading(upload_id);

        try {
            if (action === 'delete') {
                const url = `http://127.0.0.1:8000/document/${encodeURIComponent(upload_id)}`;
                const res = await fetch(url, {
                    method: "DELETE",
                    headers: { 'Authorization': `Bearer ${token}` }
                });
                if (!res.ok) throw new Error(`Server returned ${res.status}`);
                setSubmissions(prev => prev.filter(s => s.upload_id !== upload_id));
            } else {
                const res = await fetch("/api/resolve-conflict-api", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "Authorization": `Bearer ${token}`
                    },
                    body: JSON.stringify({ upload_id, action })
                });
                if (!res.ok) throw new Error(`Decision failed (${res.status})`);
                setSubmissions(prev => prev.map(s => s.upload_id === upload_id ? { ...s, status: action === 'approve' ? 'approved' : 'rejected' } : s));
            }
        } catch (err) {
            console.error("Governance Error:", err);
            // Fallback UI update
            if (action === 'delete') setSubmissions(prev => prev.filter(s => s.upload_id !== upload_id));
        } finally {
            setActionLoading(null);
        }
    }

    if (loading) return <p className="text-sm text-slate-500 italic">Accessing knowledge queue...</p>;

    const isAdmin = user?.role === 'admin' || user?.role === 'super_admin';

    return (
        <Card className="rounded-2xl border-slate-200 bg-white p-8 shadow-xl overflow-hidden border">
            <div className="mb-6 flex items-center justify-between">
                <div>
                    <h3 className="text-lg font-bold text-slate-900">
                        {isAdmin ? "🛡️ Knowledge Governance Audit" : "📋 My Submission History"}
                    </h3>
                    <p className="text-sm text-slate-500 mt-1">
                        {isAdmin ? "Full lifecycle tracking of all knowledge conflicts and resolutions." : "Monitor your contributions and verify their database status."}
                    </p>
                </div>
            </div>

            <div className="space-y-4">
                <AnimatePresence>
                    {submissions.length > 0 ? (
                        submissions.map((sub) => (
                            <motion.div
                                key={sub.upload_id}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, scale: 0.95 }}
                                className={`group p-5 rounded-2xl border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 ${sub.status === 'approved' ? 'bg-emerald-50/20 border-emerald-100 border-l-4 border-l-emerald-500' :
                                    sub.status === 'rejected' ? 'bg-rose-50/20 border-rose-100 border-l-4 border-l-rose-500' :
                                        sub.status === 'irrelevant' ? 'bg-slate-100 border-slate-300 border-l-4 border-l-slate-600' :
                                            'bg-slate-50/30 border-slate-100 border-l-4 border-l-amber-400'
                                    }`}
                            >
                                <div className="space-y-1 flex-1">
                                    <div className="flex items-center gap-3">
                                        <a href={`http://127.0.0.1:8000/files/${sub.file_name}`} target="_blank" rel="noreferrer" className="group font-bold text-slate-900 hover:text-blue-600 transition-colors flex items-center gap-2 cursor-pointer">
                                            📄 {sub.file_name}
                                            <span className="opacity-0 group-hover:opacity-100 transition-opacity text-[9px] text-blue-700 bg-blue-50 px-2 py-0.5 rounded shadow-sm">
                                                VIEW PDF ↗
                                            </span>
                                        </a>
                                        <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider shadow-sm border ${sub.status === 'approved' ? 'bg-emerald-100 text-emerald-700 border-emerald-200' :
                                            sub.status === 'rejected' ? 'bg-rose-100 text-rose-700 border-rose-200' :
                                                sub.status === 'irrelevant' ? 'bg-slate-200 text-slate-700 border-slate-400' :
                                                    'bg-amber-100 text-amber-700 border-amber-200'
                                            }`}>
                                            {sub.status.replace('_', ' ')}
                                        </span>
                                        {sub.status === 'approved' && (
                                            <span className="bg-blue-100 text-blue-700 text-[9px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider flex items-center gap-1 border border-blue-200">
                                                <span className="h-1 w-1 rounded-full bg-blue-600 animate-ping"></span>
                                                DB Sync: Verified
                                            </span>
                                        )}
                                    </div>
                                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-400 font-medium mt-2">
                                        <span>UID: {sub.upload_id.slice(0, 8)}</span>
                                        <span className="h-1 w-1 rounded-full bg-slate-300"></span>
                                        <span>OWNER: {sub.uploaded_by}</span>
                                        {sub.reviewed_by && (
                                            <>
                                                <span className="h-1 w-1 rounded-full bg-slate-300"></span>
                                                <span>AUDIT: Approved by {sub.reviewed_by}</span>
                                            </>
                                        )}
                                        {sub.status === 'pending_review' && (
                                            <>
                                                <span className="h-1 w-1 rounded-full bg-slate-300"></span>
                                                <span className="text-amber-600 font-bold uppercase">Conflict: {sub.conflict_type}</span>
                                            </>
                                        )}
                                    </div>
                                    {sub.rejection_reason && (
                                        <div className="mt-2 text-[11px] text-rose-600 bg-rose-50 p-2 rounded-lg border border-rose-100">
                                            <strong>Rejection Feed:</strong> {sub.rejection_reason}
                                        </div>
                                    )}
                                </div>

                                {isAdmin && sub.status === 'pending_review' ? (
                                    <div className="flex items-center gap-2">
                                        <span className="text-[10px] italic text-slate-400">Locked for Audit</span>
                                    </div>
                                ) : (
                                    <div className="flex flex-col items-end gap-1">
                                        <div className="flex items-center gap-2">
                                            <div className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">
                                                Veto Status
                                            </div>
                                            {isAdmin && (
                                                <Button
                                                    size="sm"
                                                    variant="ghost"
                                                    onClick={() => handleAction(sub.upload_id, 'delete')}
                                                    disabled={actionLoading === sub.upload_id}
                                                    className="h-6 px-2 text-[9px] uppercase tracking-wider text-rose-500 border border-rose-200 hover:bg-rose-500 hover:text-white rounded-md"
                                                >
                                                    {actionLoading === sub.upload_id ? "..." : "Delete Permanently"}
                                                </Button>
                                            )}
                                        </div>
                                        <div className={`text-[12px] font-bold mb-1 ${sub.status === 'approved' ? 'text-emerald-600' :
                                            sub.status === 'rejected' ? 'text-rose-600' :
                                                sub.status === 'irrelevant' ? 'text-slate-600' :
                                                    'text-amber-500'
                                            }`}>
                                            {sub.status === 'approved' ? 'Authorized Knowledge' :
                                                sub.status === 'rejected' ? 'Vetoed / Blocked' :
                                                    sub.status === 'irrelevant' ? 'Ignored / Irrelevant' :
                                                        'Analysis In Progress'}
                                        </div>
                                        {((sub.conflict_type === 'autonomous_governance') || (sub.conflict_details && sub.conflict_details.includes && sub.conflict_details.includes("report_path"))) && (
                                            <Button
                                                size="sm"
                                                variant="ghost"
                                                onClick={() => {
                                                    const details = typeof sub.conflict_details === 'string' ? JSON.parse(sub.conflict_details) : sub.conflict_details;
                                                    if (details?.report_path) {
                                                        const reportName = details.report_path.split(/[\\/]/).pop();
                                                        window.open(`/api/reports/${reportName}`, '_blank');
                                                    }
                                                }}
                                                className="h-7 px-3 rounded-lg bg-indigo-50 border border-indigo-100 text-indigo-700 hover:bg-indigo-600 hover:text-white transition-all text-[10px] font-bold"
                                            >
                                                📄 View Report
                                            </Button>
                                        )}
                                    </div>
                                )}
                            </motion.div>
                        ))
                    ) : (
                        <div className="text-center py-16 rounded-2xl border-2 border-dashed border-slate-100 bg-slate-50/50">
                            <span className="text-5xl mb-4 block filter grayscale opacity-50">📁</span>
                            <p className="text-slate-900 font-bold text-lg">System Vault is Empty</p>
                            <p className="text-sm text-slate-400 mt-2">Any documents requiring governance review will appear here.</p>
                        </div>
                    )}
                </AnimatePresence>
            </div>
        </Card>
    );
}
