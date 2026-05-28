"""
SynapseOS LLM Conflict Checker
Uses LLM to perform nuanced fact-checking between new and existing knowledge.
"""

import os
import json
from typing import List, Dict, Any
import requests

OLLAMA_API_URL = "http://127.0.0.1:11434/v1/chat/completions"

def analyze_conflicts_with_llm(new_chunk: str, existing_chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Analyzes potential conflicts between a new chunk and existing chunks using local Mistral.
    """
    context = ""
    for idx, item in enumerate(existing_chunks):
        meta = item.get("metadata", {})
        context += f"\n--- EXISTING DOCUMENT {idx+1} ({meta.get('file_name', 'Unknown')}) ---\n"
        context += item.get("content", "")
        context += f"\nEffective Date: {meta.get('timestamp_resolved', 'Unknown')}\n"

    prompt = f"""
    You are the SynapseOS Conflict Governance Agent. Detect factual contradictions or version update requirements.
    
    NEW DOCUMENT:
    {new_chunk}

    EXISTING CONTEXT:
    {context}

    Determine if the NEW document:
    - CONTRADICTS existing facts -> IS_CONFLICT: true, TYPE: CONTENT_OVERLAP
    - UPDATES/OVERRIDES an older version -> IS_CONFLICT: true, TYPE: TEMPORAL_OVERRIDE
    - VERSION_CONFLICT -> IS_CONFLICT: true, TYPE: VERSION_CONFLICT
    - NO_CONFLICT -> IS_CONFLICT: false, TYPE: NO_CONFLICT

    Return ONLY JSON:
    {{
        "is_conflict": bool,
        "conflict_type": "CONTENT_OVERLAP" | "TEMPORAL_OVERRIDE" | "VERSION_CONFLICT" | "NO_CONFLICT",
        "analysis": "Short explanation"
    }}
    """

    payload = {
        "model": "mistral",
        "messages": [
            {"role": "system", "content": "You are a precise fact-checking assistant."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0
    }

    try:
        response = requests.post(
            OLLAMA_API_URL,
            json=payload,
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        content = result['choices'][0]['message']['content']
        
        # Strip potential markdown backticks if model didn't follow JSON only instruction
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].strip()

        return json.loads(content)
    except Exception as e:
        print(f"❌ Local LLM Conflict Analysis Failed: {e}")
        return {"is_conflict": False, "analysis": f"Error: {str(e)}", "conflict_type": "NO_CONFLICT"}
