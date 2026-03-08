import os
import json
from typing import List, Dict, Any
from autogen import GroupChat, GroupChatManager, UserProxyAgent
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
    # Use modern Llama 3.3 for reasoning stability
    return {
        "config_list": [
            {
                "model": "llama-3.3-70b-versatile",
                "api_key": os.getenv("GROQ_API_KEY"),
                "base_url": "https://api.groq.com/openai/v1",
                "api_type": "openai"
            }
        ],
        "cache_seed": 42,
        "temperature": 0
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
            "drive_link": meta.get("drive_link", ""),
            "timestamp_resolved": meta.get("timestamp_resolved", ""),
            "document_type": meta.get("document_type", ""),
            "chunk_text": doc
        })
        # Build context_text for agents
        context_text += f"\n--- DOCUMENT {idx+1} [Type: {meta.get('document_type', 'unknown')}, Date: {meta.get('timestamp_resolved', 'unknown')}] ---\n{doc}\n"

    # Strict context limit to stay within Groq trial quotas (approx 1500 tokens)
    context_text = context_text[:6000]

    # 5. AutoGen Reasoning GroupChat
    # Unified model for stability on trial keys
    config_stable = get_llm_config("llama-3.3-70b-versatile")
    
    # Initialize agents
    auditor = get_auditor_agent(config_stable)
    secretary = get_secretary_agent(config_stable)
    partner = get_partner_agent(config_stable)
    
    user_proxy = UserProxyAgent(
        name="UserProxy",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=0,
        code_execution_config=False
    )
    
    groupchat = GroupChat(
        agents=[auditor, secretary, partner],
        messages=[],
        max_round=6,
        speaker_selection_method="round_robin"
    )
    
    manager = GroupChatManager(groupchat=groupchat, llm_config=config_stable)
    
    # Trigger the reasoning flow
    initial_message = f"""
    The user is asking: '{query}'
    
    Retrieved Context:
    {context_text}
    
    Please analyze, draft, and verify the answer.
    """
    
    user_proxy.initiate_chat(manager, message=initial_message)
    
    # 6. Result Aggregation
    chat_history = groupchat.messages
    final_answer = "I'm sorry, I couldn't generate an answer."
    status = "COMPLETED"
    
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
