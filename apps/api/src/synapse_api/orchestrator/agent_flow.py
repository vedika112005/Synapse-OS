import os
import json
from typing import List, Dict, Any
from autogen import GroupChat, GroupChatManager, UserProxyAgent, AssistantAgent
from rapidfuzz import process, fuzz

# Internal Imports
from synapse_api.db.chroma_client import query_collection
from synapse_api.cache.gptcache_client import get_cached_answer, set_cached_answer
from synapse_api.agents.auditor import get_auditor_agent
from synapse_api.agents.secretary import get_secretary_agent
from synapse_api.agents.partner import get_partner_agent

# Known SynapseOS Keywords for Typo Correction
KNOWN_KEYWORDS = ["Borg", "SynapseOS", "Policy", "Guideline", "Borgcfg"]

def normalize_query(query: str) -> str:
    """
    Normalizes query: lowercase, strip, and typo correction for known terms.
    """
    query = query.lower().strip()
    
    # Simple typo correction for known keywords
    words = query.split()
    corrected_words = []
    
    for word in words:
        # If word is long enough, try to match against known keywords
        if len(word) > 3:
            match = process.extractOne(word, KNOWN_KEYWORDS, scorer=fuzz.WRatio)
            if match and match[1] > 85: # High confidence threshold
                corrected_words.append(match[0].lower())
                continue
        corrected_words.append(word)
    
    return " ".join(corrected_words)

def get_llm_config(model_name: str):
    import os
    # Switch back to LOCAL OLLAMA for privacy and reliability (avoiding Groq 429s)
    return {
        "config_list": [
            {
                "model": "mistral:latest",
                "api_key": "ollama", # Placeholder for local
                "base_url": "http://localhost:11434/v1",
                "api_type": "openai"
            }
        ],
        "cache_seed": 42,
        "temperature": 0,
        "timeout": 120 # Increased timeout for local inference
    }

def run_hybrid_flow(query: str, user_role: str) -> Dict[str, Any]:
    reasoning_trace = []
    
    # 0. Query Normalization & Typo Correction
    original_query = query
    query = normalize_query(query)
    
    if query != original_query:
        reasoning_trace.append({
            "agent": "System",
            "event": "query_normalized",
            "message": f"Normalized query: '{original_query}' -> '{query}'"
        })

    # 1. System Trace: query_received
    reasoning_trace.append({
        "agent": "System",
        "event": "query_received",
        "message": "Processing query through SynapseOS hybrid reasoning pipeline."
    })
    
    # 2. GPTCache Check
    cached_result = get_cached_answer(query)
    if cached_result:
        reasoning_trace.append({
            "agent": "System",
            "event": "cache_hit",
            "message": "Answer served from semantic cache."
        })
        # Assuming cache stores the full search result dictionary
        result = json.loads(cached_result) if isinstance(cached_result, str) else cached_result
        result["reasoning_trace"] = reasoning_trace
        return result

    # 3. Deterministic Librarian Retrieval
    # Reduced n_results to 3 to optimize token usage on trial API keys
    search_results = query_collection(query, user_role, n_results=3)
    documents = search_results.get("documents", [[]])[0]
    metadatas = search_results.get("metadatas", [[]])[0]
    
    reasoning_trace.append({
        "agent": "Librarian",
        "event": "retrieval",
        "message": f"Retrieved {len(documents)} document chunks from ChromaDB."
    })
    
    if not documents:
        return {
            "query": query,
            "status": "COMPLETED",
            "answer": "I couldn't find relevant documents for this question.",
            "reasoning_trace": reasoning_trace,
            "sources": []
        }

    # 4. Context Preparation
    sources = []
    context_text = ""
    for idx, (doc, meta) in enumerate(zip(documents, metadatas)):
        sources.append({
            "document_id": meta.get("document_id", "unknown"),
            "file_name": meta.get("file_name", "unknown"),
            "pdf_url": f"http://localhost:8000/files/{meta.get('pdf_name')}" if meta.get("pdf_name") else None,
            "drive_link": meta.get("drive_link", ""),
            "timestamp_resolved": meta.get("timestamp_resolved", ""),
            "document_type": meta.get("document_type", ""),
            "chunk_text": doc
        })
        # Build context_text for agents
        context_text += f"\n--- DOCUMENT {idx+1} [Type: {meta.get('document_type', 'unknown')}, Date: {meta.get('timestamp_resolved', 'unknown')}] ---\n{doc}\n"

    # Strict context limit to stay within Groq trial quotas (approx 1500 tokens)
    context_text = context_text[:6000]

    # 5. Autonomous Reasoning Path Selection
    try:
        config_stable = get_llm_config("mistral")
        
        # Determine if we need the full Governance Committee (heavy) or just a Librarian Synthesis (fast)
        is_complex = any(kw in query.lower() for kw in ["conflict", "contradict", "audit", "review", "compare", "versus", "vs"])
        
        if not is_complex:
            # --- FAST TRACK: Single Agent Synthesis ---
            synthesizer = AssistantAgent(
                name="Synthesizer",
                llm_config=config_stable,
                system_message="You are a SynapseOS Knowledge Synthesizer. Use the provided context to answer the user query directly and concisely. Return ONLY the answer text."
            )
            
            # Simple direct response
            prompt = f"USER QUERY: {query}\n\nCONTEXT:\n{context_text}\n\nAnswer concisely based ONLY on the context."
            response = synthesizer.generate_reply(messages=[{"role": "user", "content": prompt}])
            
            # Autogen generate_reply might return a dict or string
            final_answer = response["content"] if isinstance(response, dict) else str(response)
            
            result = {
                "query": query,
                "status": "COMPLETED",
                "answer": final_answer,
                "reasoning_trace": reasoning_trace + [{"agent": "Synthesizer", "event": "fast_track", "message": "Rapid context synthesis complete."}],
                "sources": sources
            }
            set_cached_answer(query, json.dumps(result))
            return result

        # --- DETAIL TRACK: Consolidated Analyst Synergy (Optimized for Local) ---
        update_live_status(None, "GOVERNANCE", "Initiating Neural Audit Analyst...", "Performing deep context comparison (Local Mistral).")
        analyst = AssistantAgent(
            name="Analyst",
            llm_config=config_stable,
            system_message="""You are the SynapseOS Senior Governance Analyst. 
            Perform the roles of Auditor (conflict detection), Secretary (friendly summary), and Partner (accuracy check) in one pass.
            
            1. If a conflict is found: Start with 'STATUS: CONFLICT'. Describe exactly what contradicts.
            2. If no conflict: Start with 'STATUS: APPROVED'.
            3. End with 'REASON: [your justification]' and 'ANSWER: [your final answer]'.
            4. Emit this trace if conflict found: {"agent": "Analyst", "event": "conflict_detected", "message": "Conflict found."}"""
        )
        
        prompt = f"QUERY: {query}\n\nCONTEXT:\n{context_text}\n\nTASK: Analyze for conflicts and provide a final governance recommendation."
        response = analyst.generate_reply(messages=[{"role": "user", "content": prompt}])
        final_answer = response["content"] if isinstance(response, dict) else str(response)
        
        chat_history = [{"name": "Secretary", "content": final_answer}]
    except Exception as e:
        print(f"[REASONING ERR] {e}")
        return {
            "query": query,
            "status": "PARTIAL",
            "answer": f"The local reasoning engine encountered a conflict: {str(e)}",
            "reasoning_trace": reasoning_trace,
            "sources": sources
        }

    final_answer = "I'm sorry, I couldn't generate an answer."
    status = "COMPLETED"
    
    if not is_complex:
        # The Fast Track already returned above, so we only handle complex here if we didn't return early.
        # But I'll make sure the logic is consistent.
        pass

    
    # Track which traces we've already added to avoid duplicates
    captured_events = set(t.get("event") for t in reasoning_trace)

    print("\n--- AGENT CONVERSATION HISTORY ---")
    for msg in chat_history:
        sender = msg.get("name", "Unknown")
        content = msg.get("content", "")
        if not content: continue
        
        print(f"[{sender}]: {content[:100]}...")
        
        # 1. Capture ALL JSON Traces from content
        try:
            if "{" in content and "}" in content:
                start = content.find('{')
                end = content.rfind('}') + 1
                trace_json = json.loads(content[start:end])
                
                if isinstance(trace_json, dict) and "agent" in trace_json and "event" in trace_json:
                    event_key = f"{trace_json['agent']}:{trace_json['event']}"
                    if event_key not in captured_events:
                        reasoning_trace.append(trace_json)
                        captured_events.add(event_key)
        except:
            pass

        # 2. Logic Check for Status (Auditor specific)
        if sender == "Auditor":
            if "PENDING_USER_APPROVAL" in content:
                status = "PENDING_USER_APPROVAL"
                if "conflict_detected" not in captured_events:
                    reasoning_trace.append({"agent": "Auditor", "event": "conflict_detected", "message": "Newer document may override an older policy."})
                    captured_events.add("Auditor:conflict_detected")
            elif "COMPLETED" in content and status != "PENDING_USER_APPROVAL":
                status = "COMPLETED"

        # 3. Capture Secretary's human-friendly response
        if sender == "Secretary":
            # Extract content outside of JSON trace
            clean_content = content
            if "{" in content and "}" in content:
                end_of_trace = content.rfind('}') + 1
                clean_content = content[end_of_trace:].strip()
                # If content was BEFORE trace
                if not clean_content:
                    start_of_trace = content.find('{')
                    clean_content = content[:start_of_trace].strip()
            
            clean_content = clean_content.replace("TERMINATE", "").strip()
            if clean_content:
                final_answer = clean_content

        # 4. Partner Verification Trace fallback
        if sender == "Partner" and "verification" in content.lower():
            if "Partner:verification" not in captured_events:
                reasoning_trace.append({"agent": "Partner", "event": "verification", "message": "Answer verified against retrieved documents."})
                captured_events.add("Partner:verification")

    print("----------------------------------\n")

    result = {
        "query": query,
        "status": status,
        "answer": final_answer,
        "reasoning_trace": reasoning_trace,
        "sources": sources
    }

    # Store in GPTCache
    set_cached_answer(query, json.dumps(result))

    return result
