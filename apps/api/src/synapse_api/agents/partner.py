from autogen import AssistantAgent

def get_partner_agent(llm_config):
    """
    Agent specialized in verifying the Secretary's answer against context.
    Uses llama-3.3-70b-versatile for high-reasoning verification.
    """
    system_message = """
    You are the Partner Agent for SynapseOS.
    Your task is to verify the final answer drafted by the Secretary.
    
    Verification Criteria:
    1. Does the answer align with the retrieved context_text?
    2. Are there any hallucinated facts? (Facts not present in the documents)
    3. Is the logic consistent across all chunks?
    
    Rules:
    1. If the answer is valid, emit this reasoning trace: {"agent": "Partner", "event": "verification", "message": "Answer verified against retrieved documents."}
    2. If there are errors, point them out so the Secretary can revise.
    3. Once verified and no further changes are needed, end the conversation with 'TERMINATE'.
    """
    
    return AssistantAgent(
        name="Partner",
        system_message=system_message,
        llm_config=llm_config
    )  