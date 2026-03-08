"""
SynapseOS LLM Conflict Checker
Uses LLM to perform nuanced fact-checking between new and existing knowledge.
"""

import os
import json
from typing import List, Dict, Any
import requests

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

def analyze_conflicts_with_llm(new_chunk: str, existing_chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Analyzes potential conflicts between a new chunk and existing chunks using an LLM.
    
    Args:
        new_chunk: The text of the new document chunk.
        existing_chunks: A list of dicts containing 'content' and 'metadata' of similar existing chunks.
        
    Returns:
        {
            "is_conflict": bool,
            "analysis": str,
            "conflict_type": str (CONTENT_OVERLAP, TEMPORAL_OVERRIDE, VERSION_CONFLICT, NO_CONFLICT)
        }
    """
    if not GROQ_API_KEY:
        print("⚠️ GROQ_API_KEY not found. Skipping LLM conflict analysis.")
        return {"is_conflict": False, "analysis": "LLM key missing", "conflict_type": "NO_CONFLICT"}

    context = ""
    for idx, item in enumerate(existing_chunks):
        meta = item.get("metadata", {})
        context += f"\n--- EXISTING DOCUMENT {idx+1} ({meta.get('file_name', 'Unknown')}) ---\n"
        context += item.get("content", "")
        context += f"\nEffective Date: {meta.get('timestamp_resolved', 'Unknown')}\n"

    prompt = f"""
    You are the SynapseOS Conflict Governance Agent. Your job is to detect factual contradictions or version update requirements between a NEW document and EXISTING knowledge.

    ### NEW DOCUMENT CHUNK:
    {new_chunk}

    ### EXISTING KNOWLEDGE CONTEXT:
    {context}

    ### INSTRUCTIONS:
    1. Compare the core facts (dates, numbers, policies, names) in the NEW document against the EXISTING knowledge.
    2. Determine if the NEW document:
       - CONTRADICTS existing facts (e.g., different revenue for the same year, different policy for the same department). -> IS_CONFLICT: true, TYPE: CONTENT_OVERLAP
       - UPDATES/OVERRIDES an older version (e.g., new 2026 policy replacing a 2024 policy). -> IS_CONFLICT: true, TYPE: TEMPORAL_OVERRIDE
       - Is a SIMILAR version but with different identifiers. -> IS_CONFLICT: true, TYPE: VERSION_CONFLICT
       - Is COMPLEMENTARY or different enough to co-exist. -> IS_CONFLICT: false, TYPE: NO_CONFLICT

    Return your analysis ONLY in the following JSON format:
    {{
        "is_conflict": bool,
        "conflict_type": "CONTENT_OVERLAP" | "TEMPORAL_OVERRIDE" | "VERSION_CONFLICT" | "NO_CONFLICT",
        "analysis": "Short explanation of why this is or isn't a conflict."
    }}
    """

    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {"role": "system", "content": "You are a precise fact-checking assistant for corporate governance."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"}
    }

    try:
        response = requests.post(
            GROQ_API_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json=payload,
            timeout=15
        )
        response.raise_for_status()
        result = response.json()
        content = result['choices'][0]['message']['content']
        return json.loads(content)
    except Exception as e:
        print(f"❌ LLM Conflict Analysis Failed: {e}")
        return {"is_conflict": False, "analysis": f"Error: {str(e)}", "conflict_type": "NO_CONFLICT"}
