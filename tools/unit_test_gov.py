import os
import sys
import json
from pathlib import Path

# Add the src directory to sys.path
sys.path.append(str(Path('c:/SynapseOS/apps/api/src')))

# Neutralize Pydantic environment auto-loading to avoid validation errors
os.environ["DRIVE_SERVICE_ACCOUNT_PATH"] = "service_account.json"
os.environ["STORAGE_DIR"] = "data/enterprise_storage"
os.environ["REPORT_DIR"] = "data/governance_reports"
os.environ["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY", "missing_key")

# Import after setting env
from synapse_api.services.contract_service import autonomous_contract_review

def run_demo():
    print("="*60)
    print("🚀 SYNAPSE_OS: AUTONOMOUS GOVERNANCE DEMONSTRATION")
    print("="*60)
    
    file_name = "DEMO_AGREEMENT_2026.pdf"
    content = """
    SERVICE LEVEL AGREEMENT (SLA) - CLOUD SERVICES
    This agreement outlines the service availability and support terms.
    
    SECTION 5: LIABILITY
    The Service Provider's total liability for any claim arising from this agreement
    shall be UNLIMITED. This overrides any previous liability caps.
    
    SECTION 8: TERMINATION
    Either party may terminate with 24 hours notice.
    """
    uploader = "admin@synapseos.com"
    
    print(f"\n[STEP 1] Ingesting New Contract: {file_name}")
    print("[STEP 2] Running Multi-Agent Comparative Reasoning...")
    
    try:
        result = autonomous_contract_review(file_name, content, uploader)
        
        print("\n" + "-"*40)
        print("🏛️ GOVERNANCE AUDIT REPORT: SUMMARY")
        print("-"*40)
        print(f"STATUS:        {result['status'].upper()}")
        print(f"REPORT ID:     {result['report_id']}")
        print(f"PDF GENERATED: {result['report_pdf']}")
        print("\n[AI REASONING TRACE]:")
        
        # Print reasoning in a pretty way
        reasoning = result.get('reasoning', 'No reasoning provided.')
        print(reasoning)
        
        print("-"*40)
        print("✅ DEMONSTRATION COMPLETE")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ DEMO FAILED: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    run_demo()
