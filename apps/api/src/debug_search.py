import os
from synapse_api.orchestrator.agent_flow import run_hybrid_flow

# Mock environment if needed
os.environ["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY", "")

def debug_search():
    try:
        print("Starting debug search...")
        result = run_hybrid_flow("What are the policies?", "employee")
        print("Search successful!")
        print(f"Status: {result['status']}")
        print(f"Answer: {result['answer'][:200]}...")
    except Exception as e:
        import traceback
        print("Search failed with error:")
        traceback.print_exc()

if __name__ == "__main__":
    debug_search()
