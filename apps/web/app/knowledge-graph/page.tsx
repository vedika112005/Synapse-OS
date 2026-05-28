"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { motion, AnimatePresence } from "framer-motion";

const API_BASE = "http://localhost:8000";

interface GraphNode {
    id: string;
    label: string;
    fullLabel: string;
    type: string;
    chunks: number;
    roleRequired: string;
    superseded: boolean;
    supersededBy: string;
    effectiveDate: string;
    x?: number;
    y?: number;
    vx?: number;
    vy?: number;
}

interface GraphEdge {
    source: string;
    target: string;
    type: "superseded" | "conflict" | "same_topic";
    label: string;
    status?: string;
}

const TYPE_COLORS: Record<string, string> = {
    guideline: "#3b82f6",
    hr_policy: "#8b5cf6",
    policy: "#f59e0b",
    contract: "#10b981",
    technical_doc: "#06b6d4",
    unknown: "#94a3b8",
};

const EDGE_COLORS: Record<string, string> = {
    conflict: "#ef4444",
    superseded: "#f59e0b",
    same_topic: "#cbd5e1",
};

function getTypeColor(type: string): string {
    return TYPE_COLORS[type.toLowerCase()] || TYPE_COLORS.unknown;
}

export default function KnowledgeGraphPage() {
    const [nodes, setNodes] = useState<GraphNode[]>([]);
    const [edges, setEdges] = useState<GraphEdge[]>([]);
    const [loading, setLoading] = useState(true);
    const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
    const [hoveredNode, setHoveredNode] = useState<string | null>(null);
    const [dragNode, setDragNode] = useState<string | null>(null);
    const [graphBackend, setGraphBackend] = useState<string>("loading");
    const [centralDocs, setCentralDocs] = useState<any[]>([]);
    const svgRef = useRef<SVGSVGElement>(null);
    const animRef = useRef<number>(0);
    const nodesRef = useRef<GraphNode[]>([]);
    const router = useRouter();

    const WIDTH = 1000;
    const HEIGHT = 600;

    useEffect(() => {
        const token = localStorage.getItem("token");
        if (!token) { router.push("/login"); return; }

        fetch(`${API_BASE}/knowledge-graph`, {
            headers: { Authorization: `Bearer ${token}` },
        })
            .then(res => res.json())
            .then(data => {
                setGraphBackend(data.backend || "networkx");
                // Initialize positions in a circle
                const cx = WIDTH / 2, cy = HEIGHT / 2;
                const r = Math.min(WIDTH, HEIGHT) * 0.35;
                const initialized = data.nodes.map((n: GraphNode, i: number) => ({
                    ...n,
                    x: cx + r * Math.cos((2 * Math.PI * i) / data.nodes.length),
                    y: cy + r * Math.sin((2 * Math.PI * i) / data.nodes.length),
                    vx: 0,
                    vy: 0,
                }));
                setNodes(initialized);
                nodesRef.current = initialized;
                setEdges(data.edges || []);
                setLoading(false);

                // Start force simulation
                startSimulation(initialized, data.edges || []);
            })
            .catch(() => setLoading(false));

        // Fetch centrality data
        fetch(`${API_BASE}/knowledge-graph/centrality`, {
            headers: { Authorization: `Bearer ${token}` },
        })
            .then(res => res.json())
            .then(data => setCentralDocs(data.central_documents || []))
            .catch(() => { });
    }, [router]);

    const startSimulation = useCallback((initNodes: GraphNode[], initEdges: GraphEdge[]) => {
        let simNodes = [...initNodes];
        let iteration = 0;
        const maxIterations = 200;

        const tick = () => {
            if (iteration >= maxIterations) return;
            iteration++;

            const cx = WIDTH / 2, cy = HEIGHT / 2;

            // Force calculation
            for (let i = 0; i < simNodes.length; i++) {
                const n = simNodes[i];
                if (n.id === dragNode) continue; // Skip dragged node

                let fx = 0, fy = 0;

                // Repulsion between all nodes
                for (let j = 0; j < simNodes.length; j++) {
                    if (i === j) continue;
                    const dx = (n.x || 0) - (simNodes[j].x || 0);
                    const dy = (n.y || 0) - (simNodes[j].y || 0);
                    const dist = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
                    const force = 2000 / (dist * dist);
                    fx += (dx / dist) * force;
                    fy += (dy / dist) * force;
                }

                // Attraction along edges
                for (const edge of initEdges) {
                    let other: GraphNode | undefined;
                    if (edge.source === n.id) other = simNodes.find(sn => sn.id === edge.target);
                    if (edge.target === n.id) other = simNodes.find(sn => sn.id === edge.source);
                    if (other) {
                        const dx = (other.x || 0) - (n.x || 0);
                        const dy = (other.y || 0) - (n.y || 0);
                        const dist = Math.sqrt(dx * dx + dy * dy);
                        const idealDist = edge.type === "same_topic" ? 150 : 120;
                        const force = (dist - idealDist) * 0.005;
                        fx += (dx / dist) * force;
                        fy += (dy / dist) * force;
                    }
                }

                // Center gravity
                fx += (cx - (n.x || 0)) * 0.001;
                fy += (cy - (n.y || 0)) * 0.001;

                // Apply velocity damping
                n.vx = ((n.vx || 0) + fx) * 0.6;
                n.vy = ((n.vy || 0) + fy) * 0.6;
                n.x = Math.max(40, Math.min(WIDTH - 40, (n.x || 0) + (n.vx || 0)));
                n.y = Math.max(40, Math.min(HEIGHT - 40, (n.y || 0) + (n.vy || 0)));
            }

            nodesRef.current = [...simNodes];
            setNodes([...simNodes]);

            if (iteration < maxIterations) {
                animRef.current = requestAnimationFrame(tick);
            }
        };

        animRef.current = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(animRef.current);
    }, [dragNode]);

    const getNodePos = (nodeId: string) => {
        const n = nodesRef.current.find(n => n.id === nodeId);
        return n ? { x: n.x || 0, y: n.y || 0 } : { x: 0, y: 0 };
    };

    const getNodeRadius = (chunks: number) => {
        return Math.max(12, Math.min(30, 8 + Math.sqrt(chunks) * 2));
    };

    if (loading) {
        return (
            <main className="flex min-h-screen items-center justify-center bg-slate-50">
                <div className="flex flex-col items-center gap-4">
                    <div className="h-12 w-12 relative">
                        <div className="absolute inset-0 rounded-full border-4 border-slate-100"></div>
                        <div className="absolute inset-0 rounded-full border-4 border-slate-900 border-t-transparent animate-spin"></div>
                    </div>
                    <p className="text-sm text-slate-500 font-medium">Mapping knowledge connections...</p>
                </div>
            </main>
        );
    }

    return (
        <main className="min-h-screen bg-slate-50 px-6 lg:px-12 py-10">
            <div className="max-w-7xl mx-auto">
                {/* Header */}
                <motion.header
                    initial={{ opacity: 0, y: -20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center justify-between mb-8"
                >
                    <div>
                        <h1 className="text-2xl font-black tracking-tight text-slate-900 flex items-center gap-3">
                            <span className="h-8 w-8 bg-gradient-to-br from-blue-600 to-violet-600 rounded-lg flex items-center justify-center text-white text-sm">
                                KG
                            </span>
                            Knowledge Graph
                        </h1>
                        <p className="text-sm text-slate-500 mt-1">Interactive map of document relationships, conflicts, and topic clusters</p>
                    </div>
                    <div className="flex items-center gap-3">
                        <Link href="/gap-analysis"><Button variant="ghost" className="rounded-xl text-slate-500">Gap Analysis</Button></Link>
                        <Link href="/analytics"><Button variant="ghost" className="rounded-xl text-slate-500">Analytics</Button></Link>
                        <Link href="/"><Button variant="ghost" className="rounded-xl text-slate-500">Dashboard</Button></Link>
                        <span className={`text-[9px] font-bold uppercase tracking-widest px-2.5 py-1 rounded-full border ${graphBackend === "neo4j"
                                ? "bg-green-100 text-green-700 border-green-200"
                                : "bg-blue-100 text-blue-700 border-blue-200"
                            }`}>
                            {graphBackend === "neo4j" ? "Neo4j" : "NetworkX"} Engine
                        </span>
                    </div>
                </motion.header>

                {/* Legend */}
                <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: 0.2 }}
                    className="flex flex-wrap items-center gap-6 mb-6 text-xs font-medium text-slate-500"
                >
                    <span className="font-bold text-slate-700">Nodes:</span>
                    {Object.entries(TYPE_COLORS).filter(([k]) => k !== "unknown").map(([type, color]) => (
                        <span key={type} className="flex items-center gap-1.5 capitalize">
                            <span className="h-3 w-3 rounded-full" style={{ backgroundColor: color }}></span>
                            {type.replace("_", " ")}
                        </span>
                    ))}
                    <span className="mx-2 text-slate-200">|</span>
                    <span className="font-bold text-slate-700">Edges:</span>
                    <span className="flex items-center gap-1.5"><span className="h-0.5 w-6 bg-red-500 rounded"></span>Conflict</span>
                    <span className="flex items-center gap-1.5"><span className="h-0.5 w-6 bg-amber-500 rounded border-dashed"></span>Superseded</span>
                    <span className="flex items-center gap-1.5"><span className="h-0.5 w-6 bg-slate-300 rounded"></span>Same Topic</span>
                </motion.div>

                {/* Graph Canvas */}
                <motion.div
                    initial={{ opacity: 0, scale: 0.98 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: 0.3 }}
                >
                    <Card className="rounded-2xl border-slate-200 overflow-hidden shadow-xl bg-white relative">
                        <svg
                            ref={svgRef}
                            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
                            className="w-full"
                            style={{ minHeight: "500px", background: "linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%)" }}
                        >
                            {/* Grid pattern */}
                            <defs>
                                <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
                                    <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#e2e8f0" strokeWidth="0.5" />
                                </pattern>
                            </defs>
                            <rect width="100%" height="100%" fill="url(#grid)" />

                            {/* Edges */}
                            {edges.map((edge, i) => {
                                const s = getNodePos(edge.source);
                                const t = getNodePos(edge.target);
                                const color = EDGE_COLORS[edge.type] || "#cbd5e1";
                                return (
                                    <g key={`edge-${i}`}>
                                        <line
                                            x1={s.x} y1={s.y} x2={t.x} y2={t.y}
                                            stroke={color}
                                            strokeWidth={edge.type === "conflict" ? 2.5 : edge.type === "superseded" ? 2 : 1}
                                            strokeDasharray={edge.type === "superseded" ? "6,4" : edge.type === "same_topic" ? "3,3" : "none"}
                                            opacity={hoveredNode ? (edge.source === hoveredNode || edge.target === hoveredNode ? 1 : 0.15) : 0.6}
                                        />
                                    </g>
                                );
                            })}

                            {/* Nodes */}
                            {nodes.map(node => {
                                const r = getNodeRadius(node.chunks);
                                const color = getTypeColor(node.type);
                                const isHovered = hoveredNode === node.id;
                                const isConnected = hoveredNode ? edges.some(e => (e.source === hoveredNode && e.target === node.id) || (e.target === hoveredNode && e.source === node.id)) : true;
                                const isSelected = selectedNode?.id === node.id;
                                const opacity = hoveredNode ? (isHovered || isConnected ? 1 : 0.2) : (node.superseded ? 0.5 : 1);

                                return (
                                    <g
                                        key={node.id}
                                        style={{ cursor: "pointer", transition: "opacity 0.2s" }}
                                        opacity={opacity}
                                        onClick={() => setSelectedNode(node)}
                                        onMouseEnter={() => setHoveredNode(node.id)}
                                        onMouseLeave={() => setHoveredNode(null)}
                                    >
                                        {/* Glow effect for hovered */}
                                        {isHovered && (
                                            <circle cx={node.x} cy={node.y} r={r + 8} fill={color} opacity={0.15} />
                                        )}
                                        {/* Selection ring */}
                                        {isSelected && (
                                            <circle cx={node.x} cy={node.y} r={r + 5} fill="none" stroke={color} strokeWidth={2} strokeDasharray="4,2" />
                                        )}
                                        {/* Main circle */}
                                        <circle
                                            cx={node.x} cy={node.y} r={r}
                                            fill={node.superseded ? "#94a3b8" : color}
                                            stroke="white"
                                            strokeWidth={2}
                                        />
                                        {/* Superseded X overlay */}
                                        {node.superseded && (
                                            <>
                                                <line x1={(node.x || 0) - r * 0.4} y1={(node.y || 0) - r * 0.4} x2={(node.x || 0) + r * 0.4} y2={(node.y || 0) + r * 0.4} stroke="white" strokeWidth={2} />
                                                <line x1={(node.x || 0) + r * 0.4} y1={(node.y || 0) - r * 0.4} x2={(node.x || 0) - r * 0.4} y2={(node.y || 0) + r * 0.4} stroke="white" strokeWidth={2} />
                                            </>
                                        )}
                                        {/* Label */}
                                        <text
                                            x={node.x} y={(node.y || 0) + r + 14}
                                            textAnchor="middle"
                                            fontSize="9"
                                            fontWeight="600"
                                            fill="#475569"
                                            style={{ pointerEvents: "none" }}
                                        >
                                            {node.label}
                                        </text>
                                        {/* Chunk count */}
                                        <text
                                            x={node.x} y={(node.y || 0) + 4}
                                            textAnchor="middle"
                                            fontSize="9"
                                            fontWeight="800"
                                            fill="white"
                                            style={{ pointerEvents: "none" }}
                                        >
                                            {node.chunks}
                                        </text>
                                    </g>
                                );
                            })}
                        </svg>

                        {/* Stats overlay */}
                        <div className="absolute top-4 left-4 flex items-center gap-3">
                            <span className="bg-white/80 backdrop-blur text-[10px] font-bold uppercase tracking-widest text-slate-400 px-3 py-1.5 rounded-full border border-slate-100 shadow-sm">
                                {nodes.length} Documents
                            </span>
                            <span className="bg-white/80 backdrop-blur text-[10px] font-bold uppercase tracking-widest text-slate-400 px-3 py-1.5 rounded-full border border-slate-100 shadow-sm">
                                {edges.length} Connections
                            </span>
                        </div>
                    </Card>
                </motion.div>

                {/* Selected Node Detail Panel */}
                <AnimatePresence>
                    {selectedNode && (
                        <motion.div
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0, y: 20 }}
                            className="mt-6"
                        >
                            <Card className="rounded-2xl border-slate-200 p-6 relative overflow-hidden">
                                <div className="absolute top-0 left-0 w-1 h-full" style={{ backgroundColor: getTypeColor(selectedNode.type) }}></div>
                                <div className="flex items-start justify-between">
                                    <div className="space-y-3 pl-4">
                                        <div>
                                            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400">Selected Document</p>
                                            <h3 className="text-lg font-black text-slate-900 mt-1">{selectedNode.fullLabel}</h3>
                                        </div>
                                        <div className="flex flex-wrap gap-3">
                                            <span className="text-xs bg-slate-100 text-slate-600 px-2.5 py-1 rounded-lg font-medium capitalize">
                                                Type: {selectedNode.type.replace("_", " ")}
                                            </span>
                                            <span className="text-xs bg-blue-50 text-blue-700 px-2.5 py-1 rounded-lg font-medium">
                                                {selectedNode.chunks} Chunks
                                            </span>
                                            <span className="text-xs bg-violet-50 text-violet-700 px-2.5 py-1 rounded-lg font-medium capitalize">
                                                Access: {selectedNode.roleRequired}
                                            </span>
                                            {selectedNode.superseded && (
                                                <span className="text-xs bg-amber-50 text-amber-700 px-2.5 py-1 rounded-lg font-medium">
                                                    Superseded by: {selectedNode.supersededBy}
                                                </span>
                                            )}
                                            {selectedNode.effectiveDate && (
                                                <span className="text-xs bg-emerald-50 text-emerald-700 px-2.5 py-1 rounded-lg font-medium">
                                                    Effective: {selectedNode.effectiveDate}
                                                </span>
                                            )}
                                        </div>
                                        {/* Connected edges */}
                                        <div className="pt-2">
                                            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-2">Connections</p>
                                            <div className="flex flex-wrap gap-2">
                                                {edges.filter(e => e.source === selectedNode.id || e.target === selectedNode.id).map((e, i) => (
                                                    <span key={i} className={`text-[10px] px-2 py-1 rounded font-bold uppercase tracking-wider border ${e.type === "conflict" ? "bg-rose-50 text-rose-600 border-rose-200" :
                                                        e.type === "superseded" ? "bg-amber-50 text-amber-600 border-amber-200" :
                                                            "bg-slate-50 text-slate-500 border-slate-200"
                                                        }`}>
                                                        {e.type === "conflict" ? "Conflict" : e.type === "superseded" ? "Superseded" : "Related"} →{" "}
                                                        {e.source === selectedNode.id ? e.target : e.source}
                                                    </span>
                                                ))}
                                                {edges.filter(e => e.source === selectedNode.id || e.target === selectedNode.id).length === 0 && (
                                                    <span className="text-xs text-slate-400 italic">No connections (isolated document)</span>
                                                )}
                                            </div>
                                        </div>
                                    </div>
                                    <Button variant="ghost" size="sm" onClick={() => setSelectedNode(null)} className="text-slate-400">
                                        Close
                                    </Button>
                                </div>
                            </Card>
                        </motion.div>
                    )}
                </AnimatePresence>

                {/* Centrality Rankings */}
                {centralDocs.length > 0 && (
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.5 }}
                        className="mt-6"
                    >
                        <Card className="rounded-2xl border-slate-200 p-6">
                            <h3 className="text-[10px] font-bold uppercase tracking-[0.2em] text-slate-400 mb-4">
                                Centrality Rankings (Most Connected Documents)
                            </h3>
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                                {centralDocs.slice(0, 6).map((doc: any, i: number) => (
                                    <div key={i} className="flex items-center gap-3 p-3 rounded-xl bg-slate-50 border border-slate-100">
                                        <span className={`h-8 w-8 rounded-full flex items-center justify-center text-sm font-black text-white ${["bg-amber-500", "bg-slate-500", "bg-amber-700", "bg-slate-400", "bg-slate-300", "bg-slate-300"][i]
                                            }`}>
                                            #{i + 1}
                                        </span>
                                        <div className="flex-1 min-w-0">
                                            <p className="text-xs font-bold text-slate-900 truncate">{doc.name}</p>
                                            <p className="text-[10px] text-slate-400">
                                                {doc.connections} connections &bull; {doc.chunks || 0} chunks
                                            </p>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </Card>
                    </motion.div>
                )}

                <footer className="mt-12 pt-4 text-center text-slate-400 text-xs">
                    &copy; 2026 SynapseOS Knowledge Graph &bull; Powered by Neo4j + NetworkX Graph Engine
                </footer>
            </div>
        </main>
    );
}
