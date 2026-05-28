"""
SynapseOS Graph Database — Neo4j Integration with NetworkX Fallback

This module provides a unified graph database layer:
  - When NEO4J_URI is configured, it uses Neo4j (Aura/Community/Enterprise)
  - Otherwise, it uses NetworkX as an embedded graph engine

The graph stores:
  - Document nodes with metadata (type, chunks, role, dates)
  - CONFLICTS_WITH relationships (from conflict detection)
  - SUPERSEDES relationships (version management)
  - SAME_TOPIC relationships (topic clustering)
  - UPLOADED_BY relationships (authorship tracking)
"""

import os
import json
from typing import Optional

import networkx as nx

# ── Neo4j Configuration ──
NEO4J_URI = os.getenv("NEO4J_URI", "")  # e.g. "bolt://localhost:7687" or "neo4j+s://xxx.databases.neo4j.io"
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

# Global state
_neo4j_driver = None
_nx_graph: Optional[nx.DiGraph] = None
_using_neo4j = False


def init_graph_db():
    """Initialize the graph database connection."""
    global _neo4j_driver, _nx_graph, _using_neo4j

    # Try Neo4j first
    if NEO4J_URI and NEO4J_PASSWORD:
        try:
            from neo4j import GraphDatabase
            _neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
            _neo4j_driver.verify_connectivity()
            _using_neo4j = True
            print("[OK] Neo4j connected successfully at", NEO4J_URI)

            # Create indexes for performance
            with _neo4j_driver.session() as session:
                session.run("CREATE INDEX IF NOT EXISTS FOR (d:Document) ON (d.file_name)")
                session.run("CREATE INDEX IF NOT EXISTS FOR (u:User) ON (u.email)")
            return
        except Exception as e:
            print(f"[WARN] Neo4j connection failed ({e}), falling back to NetworkX")

    # Fallback to NetworkX
    _nx_graph = nx.DiGraph()
    _using_neo4j = False
    print("[OK] Graph engine initialized (NetworkX embedded mode)")


def is_using_neo4j() -> bool:
    """Check if Neo4j is the active backend."""
    return _using_neo4j


def sync_graph_from_sources():
    """
    Sync all document data from SQLite into the graph database.
    This is much faster than pulling from ChromaDB for metadata.
    """
    from synapse_api.db.database import get_connection

    print("[SYNC] Starting graph sync from SQLite...")

    # 1. Get all document data from SQLite
    conn = get_connection()
    docs = conn.execute("""
        SELECT upload_id, file_name, status, uploaded_by, conflict_type, conflict_details, created_at 
        FROM pending_documents
    """).fetchall()
    
    # 2. Build document nodes
    doc_map = {}
    for d in docs:
        fname = d["file_name"]
        # Simplified metadata for the graph
        doc_map[fname] = {
            "file_name": fname,
            "document_type": "policy" if "policy" in fname.lower() else "contract" if "contract" in fname.lower() else "general",
            "role_required": "general",
            "chunks": 10, # Approximate or placeholder since we're skipping ChromaDB for speed
            "superseded": False,
            "superseded_by": "",
            "effective_date": d["created_at"][:10] if d["created_at"] else "",
            "department": "legal" if "contract" in fname.lower() else "general",
        }

    # 3. Create nodes
    for fname, info in doc_map.items():
        _upsert_document_node(info)


    # 4. Build supersession edges
    for fname, info in doc_map.items():
        if info["superseded"] and info["superseded_by"]:
            _create_relationship(fname, info["superseded_by"], "SUPERSEDES", {
                "type": "version_update",
            })

    # 5. Build conflict edges from SQLite
    conn = get_connection()
    conflicts = conn.execute("""
        SELECT file_name, conflicting_doc_name, conflict_type, status, uploaded_by
        FROM pending_documents
        WHERE conflicting_doc_name IS NOT NULL AND conflicting_doc_name != ''
    """).fetchall()

    for row in conflicts:
        r = dict(row)
        _create_relationship(r["file_name"], r["conflicting_doc_name"], "CONFLICTS_WITH", {
            "conflict_type": r["conflict_type"] or "content_overlap",
            "status": r["status"],
        })
        # Also create UPLOADED_BY edges
        if r.get("uploaded_by"):
            _upsert_user_node(r["uploaded_by"])
            _create_relationship(r["file_name"], r["uploaded_by"], "UPLOADED_BY", {})

    # 6. Build same-topic edges
    type_groups = {}
    for fname, info in doc_map.items():
        t = info["document_type"]
        if t not in type_groups:
            type_groups[t] = []
        type_groups[t].append(fname)

    for doc_type, files in type_groups.items():
        if len(files) > 1:
            for i in range(len(files)):
                for j in range(i + 1, min(i + 4, len(files))):
                    _create_relationship(files[i], files[j], "SAME_TOPIC", {
                        "topic": doc_type,
                    })

    # 7. Build UPLOADED_BY edges from all pending docs
    all_uploads = conn.execute("SELECT DISTINCT uploaded_by FROM pending_documents").fetchall()
    for row in all_uploads:
        email = row[0]
        _upsert_user_node(email)

    conn.close()

    node_count, edge_count = _get_graph_stats()
    print(f"[OK] Graph sync complete: {node_count} nodes, {edge_count} relationships")


def _upsert_document_node(info: dict):
    """Create or update a Document node."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            session.run("""
                MERGE (d:Document {file_name: $file_name})
                SET d.document_type = $document_type,
                    d.role_required = $role_required,
                    d.chunks = $chunks,
                    d.superseded = $superseded,
                    d.superseded_by = $superseded_by,
                    d.effective_date = $effective_date,
                    d.department = $department
            """, **info)
    else:
        _nx_graph.add_node(info["file_name"], **info, node_type="Document")


def delete_document_node(file_name: str):
    """Permanently remove a document node and its edges from the graph."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            session.run("MATCH (d:Document {file_name: $name}) DETACH DELETE d", name=file_name)
    else:
        if _nx_graph.has_node(file_name):
            _nx_graph.remove_node(file_name)


def _upsert_user_node(email: str):
    """Create or update a User node."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            session.run("MERGE (u:User {email: $email})", email=email)
    else:
        _nx_graph.add_node(f"user:{email}", email=email, node_type="User")


def _create_relationship(source: str, target: str, rel_type: str, properties: dict):
    """Create a relationship between two nodes."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            # Dynamic relationship type via APOC or string interpolation
            query = f"""
                MATCH (a {{file_name: $source}})
                MATCH (b {{file_name: $target}})
                MERGE (a)-[r:{rel_type}]->(b)
                SET r += $props
            """
            session.run(query, source=source, target=target, props=properties)
    else:
        # For UPLOADED_BY, target is an email
        target_key = f"user:{target}" if rel_type == "UPLOADED_BY" else target
        source_key = source
        _nx_graph.add_edge(source_key, target_key, rel_type=rel_type, **properties)


def _get_graph_stats() -> tuple:
    """Get node and edge counts."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
            edges = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            return nodes, edges
    else:
        return _nx_graph.number_of_nodes(), _nx_graph.number_of_edges()


# ═══════════════════════════════════════
# GRAPH QUERIES — Used by the API
# ═══════════════════════════════════════

def query_full_graph() -> dict:
    """Return all nodes and edges for the Knowledge Graph visualization."""
    if _using_neo4j:
        return _query_full_graph_neo4j()
    else:
        return _query_full_graph_networkx()


def _query_full_graph_neo4j() -> dict:
    """Cypher query to get full graph."""
    nodes = []
    edges = []
    with _neo4j_driver.session() as session:
        # Get all Document nodes
        result = session.run("""
            MATCH (d:Document)
            RETURN d.file_name AS id, d.document_type AS type, d.chunks AS chunks,
                   d.role_required AS roleRequired, d.superseded AS superseded,
                   d.superseded_by AS supersededBy, d.effective_date AS effectiveDate
        """)
        for record in result:
            fname = record["id"]
            nodes.append({
                "id": fname,
                "label": fname[:30] + ("..." if len(fname) > 30 else ""),
                "fullLabel": fname,
                "type": record["type"] or "unknown",
                "chunks": record["chunks"] or 0,
                "roleRequired": record["roleRequired"] or "user",
                "superseded": record["superseded"] or False,
                "supersededBy": record["supersededBy"] or "",
                "effectiveDate": record["effectiveDate"] or "",
            })

        # Get all relationships
        result = session.run("""
            MATCH (a:Document)-[r]->(b:Document)
            RETURN a.file_name AS source, b.file_name AS target, type(r) AS relType,
                   properties(r) AS props
        """)
        for record in result:
            rel_type = record["relType"]
            edge_type = "conflict" if rel_type == "CONFLICTS_WITH" else \
                        "superseded" if rel_type == "SUPERSEDES" else "same_topic"
            edges.append({
                "source": record["source"],
                "target": record["target"],
                "type": edge_type,
                "label": record["props"].get("conflict_type", rel_type.lower().replace("_", " ")),
            })

    return {"nodes": nodes, "edges": edges, "engine": "neo4j"}


def _query_full_graph_networkx() -> dict:
    """NetworkX query to get full graph."""
    nodes = []
    edges = []

    for node_id, data in _nx_graph.nodes(data=True):
        if data.get("node_type") != "Document":
            continue
        nodes.append({
            "id": data.get("file_name", node_id),
            "label": data.get("file_name", node_id)[:30] + ("..." if len(data.get("file_name", node_id)) > 30 else ""),
            "fullLabel": data.get("file_name", node_id),
            "type": data.get("document_type", "unknown"),
            "chunks": data.get("chunks", 0),
            "roleRequired": data.get("role_required", "user"),
            "superseded": data.get("superseded", False),
            "supersededBy": data.get("superseded_by", ""),
            "effectiveDate": data.get("effective_date", ""),
        })

    seen_edges = set()
    for source, target, data in _nx_graph.edges(data=True):
        rel_type = data.get("rel_type", "SAME_TOPIC")
        if rel_type == "UPLOADED_BY":
            continue  # Skip user edges for the doc graph

        edge_type = "conflict" if rel_type == "CONFLICTS_WITH" else \
                    "superseded" if rel_type == "SUPERSEDES" else "same_topic"

        edge_key = f"{source}<>{target}<>{rel_type}"
        if edge_key not in seen_edges:
            seen_edges.add(edge_key)
            edges.append({
                "source": source,
                "target": target,
                "type": edge_type,
                "label": data.get("conflict_type", data.get("topic", rel_type.lower())),
            })

    return {"nodes": nodes, "edges": edges, "engine": "networkx"}


def query_document_neighbors(file_name: str, depth: int = 2) -> dict:
    """Find all documents within N hops of a given document."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            result = session.run(f"""
                MATCH path = (start:Document {{file_name: $fname}})-[*1..{depth}]-(neighbor:Document)
                RETURN DISTINCT neighbor.file_name AS name, neighbor.document_type AS type,
                       length(path) AS distance
                ORDER BY distance
            """, fname=file_name)
            return [dict(r) for r in result]
    else:
        if file_name not in _nx_graph:
            return []
        # BFS to find neighbors within depth
        neighbors = []
        visited = {file_name}
        queue = [(file_name, 0)]
        while queue:
            node, d = queue.pop(0)
            if d > 0 and _nx_graph.nodes[node].get("node_type") == "Document":
                neighbors.append({
                    "name": node,
                    "type": _nx_graph.nodes[node].get("document_type", "unknown"),
                    "distance": d,
                })
            if d < depth:
                for neighbor in list(_nx_graph.successors(node)) + list(_nx_graph.predecessors(node)):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append((neighbor, d + 1))
        return neighbors


def query_central_documents(limit: int = 10) -> list:
    """Find the most connected (central) documents using PageRank or degree centrality."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            result = session.run("""
                MATCH (d:Document)
                WITH d, size([(d)-[]-() | 1]) AS connections
                RETURN d.file_name AS name, d.document_type AS type,
                       d.chunks AS chunks, connections
                ORDER BY connections DESC
                LIMIT $limit
            """, limit=limit)
            return [dict(r) for r in result]
    else:
        # Use NetworkX degree centrality
        doc_nodes = [n for n, d in _nx_graph.nodes(data=True) if d.get("node_type") == "Document"]
        if not doc_nodes:
            return []
        centrality = nx.degree_centrality(_nx_graph)
        ranked = sorted(
            [(n, centrality.get(n, 0)) for n in doc_nodes],
            key=lambda x: x[1],
            reverse=True
        )[:limit]
        return [{
            "name": n,
            "type": _nx_graph.nodes[n].get("document_type", "unknown"),
            "chunks": _nx_graph.nodes[n].get("chunks", 0),
            "connections": _nx_graph.degree(n),
            "centrality": round(score, 4),
        } for n, score in ranked]


def query_conflict_paths(doc_a: str, doc_b: str) -> list:
    """Find the shortest path between two documents through the graph."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            result = session.run("""
                MATCH path = shortestPath(
                    (a:Document {file_name: $a})-[*]-(b:Document {file_name: $b})
                )
                RETURN [n IN nodes(path) | n.file_name] AS path_nodes,
                       length(path) AS hops
            """, a=doc_a, b=doc_b)
            record = result.single()
            if record:
                return {"path": record["path_nodes"], "hops": record["hops"]}
            return {"path": [], "hops": -1}
    else:
        try:
            undirected = _nx_graph.to_undirected()
            path = nx.shortest_path(undirected, doc_a, doc_b)
            return {"path": path, "hops": len(path) - 1}
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return {"path": [], "hops": -1}


def query_graph_communities() -> list:
    """Detect document communities/clusters using graph algorithms."""
    if _using_neo4j:
        with _neo4j_driver.session() as session:
            # Use connected components as a simple community detection
            result = session.run("""
                MATCH (d:Document)
                WITH d, d.document_type AS community
                RETURN community, collect(d.file_name) AS members, count(d) AS size
                ORDER BY size DESC
            """)
            return [dict(r) for r in result]
    else:
        undirected = _nx_graph.to_undirected()
        doc_graph = undirected.subgraph(
            [n for n, d in _nx_graph.nodes(data=True) if d.get("node_type") == "Document"]
        )
        communities = list(nx.connected_components(doc_graph))
        result = []
        for i, community in enumerate(communities):
            members = list(community)
            # Determine dominant type
            types = [_nx_graph.nodes[n].get("document_type", "unknown") for n in members]
            dominant = max(set(types), key=types.count) if types else "unknown"
            result.append({
                "community": dominant,
                "members": members,
                "size": len(members),
            })
        result.sort(key=lambda x: x["size"], reverse=True)
        return result


def close_graph_db():
    """Cleanup graph database connections."""
    global _neo4j_driver
    if _neo4j_driver:
        _neo4j_driver.close()
        _neo4j_driver = None
