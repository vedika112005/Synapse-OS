"""
SynapseOS Conflict Detection Service
Checks new documents against existing ChromaDB knowledge for conflicts.
"""

import re
import datetime
import json
from typing import Dict, Any, List, Optional, Tuple
from rapidfuzz import fuzz

from synapse_api.db.chroma_client import get_collection, get_bge_ef
from synapse_api.services.llm_conflict_checker import analyze_conflicts_with_llm


def check_document_conflicts(
    new_chunks: List[str],
    new_file_name: str,
    new_metadata: Dict[str, Any],
    similarity_threshold: float = 0.85,
    n_results: int = 5
) -> Dict[str, Any]:
    """
    Pre-ingestion conflict scanner.
    Checks new document chunks against existing ChromaDB data.

    Returns:
        {
            "has_conflict": bool,
            "conflict_type": str | None,
            "conflicting_documents": [...],
            "conflict_summary": str,
            "similarity_scores": [...]
        }
    """
    collection = get_collection()

    # Skip if collection is empty
    if collection.count() == 0:
        return {
            "has_conflict": False,
            "conflict_type": None,
            "conflicting_documents": [],
            "conflict_summary": "No existing documents to compare against.",
            "similarity_scores": [],
        }

    # Take first 3 chunks as representative samples
    sample_chunks = new_chunks[:3]

    all_conflicts = []
    all_scores = []

    for chunk in sample_chunks:
        results = collection.query(
            query_texts=[chunk],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for doc, meta, distance in zip(documents, metadatas, distances):
            # ChromaDB returns L2 distance; convert to similarity
            # For normalized embeddings: similarity ≈ 1 - (distance / 2)
            similarity = max(0, 1 - (distance / 2))
            all_scores.append(similarity)

            if similarity >= similarity_threshold:
                existing_file = meta.get("file_name", "Unknown")

                # Skip if it's the same file (re-upload)
                if existing_file == new_file_name:
                    continue

                all_conflicts.append({
                    "existing_file_name": existing_file,
                    "existing_doc_id": meta.get("document_id", ""),
                    "existing_drive_link": meta.get("drive_link", ""),
                    "existing_timestamp": meta.get("timestamp_resolved", ""),
                    "existing_content_preview": doc[:300],
                    "similarity_score": round(similarity, 4),
                    "existing_doc_type": meta.get("document_type", ""),
                })

    if not all_conflicts:
        return {
            "has_conflict": False,
            "conflict_type": None,
            "conflicting_documents": [],
            "conflict_summary": "No conflicts detected. Document is safe to ingest.",
            "similarity_scores": [round(s, 4) for s in all_scores[:10]],
        }

    seen_files = set()
    unique_conflicts = []
    candidates_for_llm = []

    for c in all_conflicts:
        if c["existing_file_name"] not in seen_files:
            seen_files.add(c["existing_file_name"])
            unique_conflicts.append(c)
            
            # Prepare content for LLM check
            candidates_for_llm.append({
                "content": c["existing_content_preview"], # Ideally we'd fetch full doc but preview is usually enough
                "metadata": {
                    "file_name": c["existing_file_name"],
                    "timestamp_resolved": c["existing_timestamp"]
                }
            })

    # ── LLM REFINEMENT ──
    # Perform LLM analysis on the first sample chunk against the candidates
    llm_verdict = analyze_conflicts_with_llm(sample_chunks[0], candidates_for_llm)
    
    if not llm_verdict.get("is_conflict"):
        # The LLM says these are not actually conflicting (just similar)
        return {
            "has_conflict": False,
            "conflict_type": None,
            "conflicting_documents": [],
            "conflict_summary": f"Similarity detected but LLM verified no conflict: {llm_verdict.get('analysis')}",
            "similarity_scores": [round(s, 4) for s in all_scores[:10]],
        }

    # Override conflict_type with LLM's classification
    conflict_type = llm_verdict.get("conflict_type", "CONTENT_OVERLAP")
    if conflict_type == "NO_CONFLICT":
        conflict_type = "CONTENT_OVERLAP" # Fallback

    # Build summary using LLM's analysis
    summary = _build_conflict_summary(
        new_file_name, 
        [c["existing_file_name"] for c in unique_conflicts], 
        conflict_type, 
        unique_conflicts,
        llm_analysis=llm_verdict.get("analysis")
    )

    return {
        "has_conflict": True,
        "conflict_type": conflict_type,
        "conflicting_documents": unique_conflicts,
        "conflict_summary": summary,
        "similarity_scores": [round(s, 4) for s in all_scores[:10]],
    }


def _classify_conflict(
    new_name: str,
    new_meta: Dict[str, Any],
    conflicts: List[Dict[str, Any]]
) -> str:
    """Classify the type of conflict detected."""

    # Check for version conflict (similar filenames)
    for c in conflicts:
        name_similarity = fuzz.ratio(new_name.lower(), c["existing_file_name"].lower())
        if name_similarity > 70:
            return "VERSION_CONFLICT"

    # Check for temporal conflict (same topic, different dates)
    new_timestamp = new_meta.get("timestamp_resolved", "")
    for c in conflicts:
        if c["existing_timestamp"] and new_timestamp:
            if c["existing_timestamp"] != new_timestamp:
                return "TEMPORAL_OVERRIDE"

    # Default: content overlap
    return "CONTENT_OVERLAP"


def _build_conflict_summary(
    new_name: str,
    conflict_names: List[str],
    conflict_type: str,
    conflicts: List[Dict[str, Any]],
    llm_analysis: Optional[str] = None
) -> str:
    """Build a human-readable conflict summary for the email."""

    type_labels = {
        "TEMPORAL_OVERRIDE": "Temporal Override — The new document may update or override an older version.",
        "VERSION_CONFLICT": "Version Conflict — A similar document already exists with different content.",
        "CONTENT_OVERLAP": "Content Overlap — The new document covers similar topics as existing documents.",
    }

    lines = [
        f"Conflict detected when uploading: {new_name}",
        f"Conflict Type: {type_labels.get(conflict_type, conflict_type)}",
        f"",
        f"Conflicting with {len(conflict_names)} existing document(s):",
    ]

    for c in conflicts[:5]:
        score_pct = round(c["similarity_score"] * 100, 1)
        lines.append(f"  - {c['existing_file_name']} (similarity: {score_pct}%, last updated: {c['existing_timestamp'][:10] if c['existing_timestamp'] else 'unknown'})")

    if llm_analysis:
        lines.append(f"")
        lines.append(f"LLM Reasoning Trace:")
        lines.append(f"  {llm_analysis}")

    return "\n".join(lines)
