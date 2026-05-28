"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { motion, AnimatePresence } from "framer-motion";
import { AnswerCard } from "@/components/AnswerCard";
import { SourcesList } from "@/components/SourcesList";
import { UploadModal } from "@/components/UploadModal";
import { SubmissionsTable } from "@/components/SubmissionsTable";
import { PolicyWriter } from "@/components/PolicyWriter";
import { DecisionSection } from "@/components/DecisionSection";



export default function Home() {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [user, setUser] = useState<any>(null);
  const [stats, setStats] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"search" | "create" | "governance" | "decisions" | "vault">("search");
  const router = useRouter();

  // 1. Auth Guard
  useEffect(() => {
    const token = localStorage.getItem("token");
    const userInfo = localStorage.getItem("user");
    if (!token || !userInfo) {
      router.push("/login");
      return;
    }
    setUser(JSON.parse(userInfo));

    // 2. Fetch Stats
    const fetchStats = async () => {
      try {
        const res = await fetch("/api/stats");
        if (res.ok) setStats(await res.json());
      } catch (err) {
        console.error("Stats fetch failed", err);
      }
    };
    fetchStats();
  }, [router]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    setResult(null);

    const token = localStorage.getItem("token");
    try {
      const res = await fetch("/api/search", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ query, user_role: user?.role }),
      });

      if (res.ok) {
        setResult(await res.json());
      } else if (res.status === 429) {
        setError("Rate limit exceeded for the AI model. Try again in 60 seconds.");
      } else if (res.status === 401) {
        localStorage.clear();
        router.push("/login");
      } else {
        const d = await res.json().catch(() => ({ detail: "Unknown reasoning error" }));
        setError(d.detail || "The reasoning engine encountered an internal error.");
      }
    } catch (err) {
      console.error("Search failed", err);
      setError("Network error: Could not reach the SynapseOS brain.");
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.clear();
    router.push("/login");
  };

  // Roles like 'viewer' only see the contributor dashboard (uploads)
  const canSearch = user?.role === "admin" || user?.role === "super_admin" || user?.role === "employee" || user?.role === "manager";
  const isAdmin = user?.role === "admin" || user?.role === "super_admin";

  if (!user) return null;

  return (
    <main className="flex min-h-screen flex-col bg-slate-50 items-center px-6 lg:px-12 py-12">
      <div className="w-full max-w-5xl">

        {/* Header with User Info */}
        <header className="flex items-center justify-between mb-12">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">SynapseOS <span className="text-slate-400 font-light text-sm ml-2">v2.0 Beta</span></h1>
            <p className="text-sm text-slate-500 mt-1">AI-Driven Knowledge Governance & Compliance</p>
          </div>

          <div className="flex items-center gap-4">
            <Link href="/deep-learning">
              <Button variant="ghost" size="sm" className="rounded-xl text-slate-500 hover:text-slate-900 flex items-center gap-1.5">
                <span>🧠</span> Deep Learning
              </Button>
            </Link>
            <Link href="/analytics">
              <Button variant="ghost" size="sm" className="rounded-xl text-slate-500 hover:text-slate-900 flex items-center gap-1.5">
                <span>📊</span> Brain Health
              </Button>
            </Link>
            <div className="hidden md:block">
              <UploadModal uploaderEmail={user.email} />
            </div>
            <div className="text-right ml-4">
              <p className="text-sm font-semibold text-slate-900">{user.email}</p>
              <span className={`inline-flex items-center rounded-full px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${user.role === 'admin' ? 'bg-amber-100 text-amber-700' : 'bg-slate-100 text-slate-600'
                }`}>
                {user.role}
              </span>
            </div>
            <Button variant="ghost" size="sm" onClick={handleLogout} className="rounded-lg border-slate-200">
              Logout
            </Button>
          </div>
        </header>

        {/* Status Dashboard (Stats) */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-12">
          <div className="bg-white border border-slate-200 p-5 rounded-2xl shadow-sm">
            <p className="text-xs font-semibold text-slate-500 uppercase flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-500"></span> Knowledge Base Chunks
            </p>
            <p className="text-2xl font-bold text-slate-900 mt-2">{stats?.total_chunks_in_knowledge_base || "..."}</p>
          </div>
          <div className="bg-white border border-slate-200 p-5 rounded-2xl shadow-sm">
            <p className="text-xs font-semibold text-slate-500 uppercase flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-amber-500"></span> Pending Reviews
            </p>
            <p className="text-2xl font-bold text-slate-900 mt-2">{stats?.pending_conflict_reviews || "0"}</p>
          </div>
          <div className="bg-white border border-slate-200 p-5 rounded-2xl shadow-sm flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Self Correction</p>
              <p className="text-xs text-slate-400 mt-1">Add manual overrides here</p>
            </div>
            <UploadModal uploaderEmail={user.email} />
          </div>
        </div>

        {/* Unified Tab Controls */}
        {canSearch && (
          <div className="flex border-b border-slate-200 mb-8 gap-6">
            <button
              onClick={() => setActiveTab("search")}
              className={`pb-4 text-sm font-semibold relative transition-all ${activeTab === "search" ? "text-slate-900" : "text-slate-400 hover:text-slate-600"
                }`}
            >
              Ask & Search
              {activeTab === "search" && (
                <motion.div
                  layoutId="activeTabBorder"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-slate-900"
                />
              )}
            </button>

            {isAdmin && (
              <button
                onClick={() => setActiveTab("create")}
                className={`pb-4 text-sm font-semibold relative transition-all ${activeTab === "create" ? "text-slate-900" : "text-slate-400 hover:text-slate-600"
                  }`}
              >
                Direct Policy Writer
                {activeTab === "create" && (
                  <motion.div
                    layoutId="activeTabBorder"
                    className="absolute bottom-0 left-0 right-0 h-0.5 bg-slate-900"
                  />
                )}
              </button>
            )}

            <button
              onClick={() => setActiveTab("governance")}
              className={`pb-4 text-sm font-semibold relative transition-all ${activeTab === "governance" ? "text-slate-900" : "text-slate-400 hover:text-slate-600"
                }`}
            >
              {isAdmin ? "Governance Queue" : "My Submissions"}
              {activeTab === "governance" && (
                <motion.div
                  layoutId="activeTabBorder"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-slate-900"
                />
              )}
            </button>

            <button
              onClick={() => setActiveTab("decisions")}
              className={`pb-4 text-sm font-semibold relative transition-all ${activeTab === "decisions" ? "text-slate-900" : "text-slate-400 hover:text-slate-600"
                }`}
            >
              Autonomous Decisions
              {activeTab === "decisions" && (
                <motion.div
                  layoutId="activeTabBorder"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-slate-900"
                />
              )}
            </button>

          </div>
        )}

        {/* Search Experience - Conditional based on Role */}
        {canSearch ? (
          <div className="space-y-12">
            {/* 1. Search Experience Tab */}
            {((user?.role !== 'admin' && user?.role !== 'super_admin') || activeTab === "search") && (
              <>
                {/* Search Input */}
                <form onSubmit={handleSearch} className="relative group">
                  <Input
                    placeholder="Ask the SynapseOS reasoning engine..."
                    className="h-16 pl-6 pr-32 rounded-2xl text-lg border-slate-200 focus-visible:ring-slate-900 shadow-xl shadow-slate-200/50 transition-all group-focus-within:border-slate-400"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                  <div className="absolute right-3 top-3 bottom-3 border-l border-slate-100 pl-3 flex items-center">
                    <Button
                      type="submit"
                      disabled={loading}
                      className="rounded-xl bg-slate-900 text-white hover:bg-slate-800 transition shadow-lg h-full px-6 flex items-center gap-2"
                    >
                      {loading ? (
                        <>
                          <span className="h-4 w-4 rounded-full border-2 border-slate-400 border-t-white animate-spin"></span>
                          Reasoning...
                        </>
                      ) : "Search"}
                    </Button>
                  </div>
                </form>
                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mt-4 p-4 rounded-xl border border-rose-200 bg-rose-50 text-rose-700 text-sm font-medium flex items-center justify-between"
                  >
                    <div className="flex items-center gap-2">
                      <span>🛑</span> {error}
                    </div>
                    <Button variant="ghost" size="sm" onClick={() => setError(null)} className="h-8 px-2 hover:bg-rose-100">
                      Dismiss
                    </Button>
                  </motion.div>
                )}

                <AnimatePresence mode="wait">
                  {result ? (
                    <motion.div
                      initial={{ opacity: 0, scale: 0.98 }}
                      animate={{ opacity: 1, scale: 1 }}
                      exit={{ opacity: 0, scale: 0.98 }}
                      className="grid grid-cols-1 lg:grid-cols-3 gap-8"
                    >
                      <div className="lg:col-span-2 space-y-8">
                        <AnswerCard answer={result.answer} status={result.status} trace={result.reasoning_trace} />
                      </div>
                      <div className="lg:col-span-1">
                        <SourcesList sources={result.sources} />
                      </div>
                    </motion.div>
                  ) : (
                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      className="pt-12"
                    >
                      <div className="mb-6 flex items-center justify-between">
                        <div>
                          <h3 className="text-lg font-bold text-slate-900">Recent Contributions</h3>
                          <p className="text-sm text-slate-500">Documents you personally added to the knowledge base</p>
                        </div>
                      </div>
                      <SubmissionsTable />
                    </motion.div>
                  )}
                </AnimatePresence>
              </>
            )}

            {/* 2. Direct Policy Writer Tab */}
            {isAdmin && activeTab === "create" && (
              <motion.div
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 15 }}
              >
                <PolicyWriter />
              </motion.div>
            )}

            {/* 3. Governance Audit Tab */}
            {isAdmin && activeTab === "governance" && (
              <motion.div
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 15 }}
              >
                <SubmissionsTable />
              </motion.div>
            )}

            {(isAdmin || !isAdmin) && activeTab === "decisions" && (
              <motion.div
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 15 }}
              >
                <DecisionSection />
              </motion.div>
            )}


          </div>
        ) : (
          <div className="space-y-8">
            <div className="p-8 rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50 text-center">
              <h2 className="text-xl font-bold text-slate-900">Contributor Dashboard</h2>
              <p className="text-slate-500 mt-2 max-w-lg mx-auto">
                Welcome to SynapseOS. You are currently in the **Viewer** tier.
                You can upload new documents for the brain to learn, but search access requires an **Admin Upgrade**.
              </p>
              <div className="mt-6 flex justify-center gap-3">
                <Button variant="default" className="bg-slate-900 text-white hover:bg-slate-800 rounded-xl px-6">
                  Request Knowledge Access
                </Button>
                <Link href="#" onClick={(e) => e.preventDefault()} className="inline-flex items-center text-sm font-semibold text-slate-900 px-4">
                  Learn about RBAC →
                </Link>
              </div>
            </div>

            <SubmissionsTable />
          </div>
        )}

        {/* Loading / Thinking View */}
        {loading && !result && (
          <div className="mt-20 py-16 flex flex-col items-center justify-center space-y-6 text-center">
            <div className="h-16 w-16 relative">
              <div className="absolute inset-0 rounded-full border-4 border-slate-100"></div>
              <div className="absolute inset-0 rounded-full border-4 border-slate-900 border-t-transparent animate-spin"></div>
            </div>
            <div>
              <h3 className="text-xl font-bold text-slate-900 animate-pulse">Consulting Agents...</h3>
              <p className="text-sm text-slate-400 mt-2 max-w-sm mx-auto">
                Auditor, Secretary, and Partner are analyzing the knowledge base patterns for your query. This may take up to 20 seconds.
              </p>
            </div>
            <div className="flex items-center gap-4 py-2">
              <span className="text-lg opacity-40 grayscale animate-bounce" style={{ animationDelay: '0s' }}>🔍</span>
              <span className="text-lg opacity-40 grayscale animate-bounce" style={{ animationDelay: '0.2s' }}>🛡️</span>
              <span className="text-lg opacity-40 grayscale animate-bounce" style={{ animationDelay: '0.4s' }}>✍️</span>
              <span className="text-lg opacity-40 grayscale animate-bounce" style={{ animationDelay: '0.6s' }}>💼</span>
            </div>
          </div>
        )}

        <footer className="mt-20 pt-8 border-t border-slate-200 text-center text-slate-400 text-xs tracking-tight">
          &copy; 2026 SynapseOS Corporate Brain &bull; Powered by Multi-Agent Reasoning
        </footer>
      </div>
    </main >
  );
}
