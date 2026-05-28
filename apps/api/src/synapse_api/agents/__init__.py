from autogen import AssistantAgent, UserProxyAgent
from typing import Dict, Any

def create_librarian_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """Agent: Handles ChromaDB querying with role-based filtering."""
    return AssistantAgent(
        name="Librarian",
        system_message="You are the Librarian. Search ChromaDB for relevant documents using role-based filtering.",
        llm_config=llm_config
    )

def create_auditor_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """Agent: Logic-only agent that flags discrepancies between retrieved docs."""
    return AssistantAgent(
        name="Auditor",
        system_message=(
            "You are the Auditor. Flag discrepancies between Policy documents and Meeting transcripts. "
            "Output JSON-structured reasoning traces with conflict_type: TEMPORAL_OVERRIDE if applicable."
        ),
        llm_config=llm_config
    )

def create_secretary_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """Agent: Drafts responses using a low-cost LLM."""
    return AssistantAgent(
        name="Secretary",
        system_message="You are the Secretary. Draft clear responses based on the Auditor's findings.",
        llm_config=llm_config
    )

def create_partner_agent(llm_config: Dict[str, Any]) -> AssistantAgent:
    """Agent: High-reasoning verifier that checks for hallucinations and confirms Veto status."""
    return AssistantAgent(
        name="Partner",
        system_message="You are the Partner. Verify the final response for accuracy and confirm Veto status.",
        llm_config=llm_config
    )

def create_user_proxy() -> UserProxyAgent:
    """Entry point for the agent orchestra."""
    return UserProxyAgent(
        name="User_Proxy",
        human_input_mode="NEVER",
        max_consecutive_auto_reply=10,
        is_termination_msg=lambda x: x.get("content", "").find("TERMINATE") >= 0
    )
