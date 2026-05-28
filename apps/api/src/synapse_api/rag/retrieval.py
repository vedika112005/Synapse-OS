from typing import Dict, Any
from synapse_api.orchestrator.agent_flow import run_hybrid_flow

def retrieve_documents(query: str, role: str) -> Dict[str, Any]:
    """
    Refactored Retrieval Pipeline (v3):
    Acts as the entry point for the SynapseOS Hybrid Reasoning Pipeline.
    
    Flow:
    1. Deterministic Retrieval (Librarian) inside agent_flow.
    2. Multi-Agent Reasoning (Auditor -> Secretary -> Partner) inside agent_flow.
    3. Semantic Caching via GPTCache inside agent_flow.
    """
    return run_hybrid_flow(query, role)
