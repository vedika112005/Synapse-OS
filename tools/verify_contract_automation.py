import os
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).resolve().parents[1] / "apps" / "api" / "src"))

from synapse_api.services.contract_service import autonomous_contract_review

def verify_new_contract():
    print("📋 Verifying NEW contract against 60+ historical references...")
    
    # This contract is very similar to the "Software License Agreement" template used in batch ingestion
    content = """
    Software License Agreement 2.0
    This Agreement grants SynapseOS a license to use the 'NeuralStream Pro' package.
    LICENSE FEE: $15,000 per annum.
    SUPPORT: Vendor provides 24/7 technical support.
    DATA PRIVACY: Vendor complies with GDPR regulations.
    """
    
    # We temporarily neutralize the .env during execution to avoid Pydantic errors
    # (Since I'm running this script from the same environment context)
    for key in ["DRIVE_SERVICE_ACCOUNT_PATH", "NEO4J_USER", "DRIVE_UPLOAD_FOLDER_ID"]:
        if key in os.environ:
            del os.environ[key]

    try:
        res = autonomous_contract_review("NeuralStream Pro License v2", content, "admin@synapseos.com")
        print("\n--- AUTOMATED REVIEW RESULT ---")
        print(f"Status: {res.get('status')}")
        print(f"Reason: {res.get('reasoning')}")
        print(f"Report PDF: {res.get('report_pdf')}")
        # The sources are not returned in the new autonomous summary so we skip it to prevent key errors.
        print("-------------------------------\n")
    except Exception as e:
        print(f"❌ Verification Failed: {e}")

if __name__ == "__main__":
    verify_new_contract()
