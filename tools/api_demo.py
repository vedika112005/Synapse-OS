import requests
import json
import os
import time
import sys
import io

# Fix Unicode character mapping errors on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

def run_api_demo():
    print("="*60)
    print("🚀 SYNAPSE_OS: API-BASED GOVERNANCE DEMONSTRATION")
    print("="*60)
    
    url = "http://localhost:8000/upload-document"
    
    # We'll use a text file for simplicity in this demo, but the logic is the same for images
    # We'll name it 'contract' to trigger the autonomous flow
    file_name = "DEMO_CONTRACT_RISK_2026.txt"
    content = """
    CONFIDENTIAL CONTRACTUAL AGREEMENT
    PARTIES: SynapseOS Corp and DemoClient
    
    CLAUSE 10: LIABILITY
    The Contractor shall be liable for ALL damages without limitation.
    This clause is intentionally risky to trigger AI REJECTION.
    """
    
    with open(file_name, "w") as f:
        f.write(content)
    
    print(f"\n[STEP 1] Uploading Contract: {file_name}")
    
    # Ensure uploader_email is set to something that looks like an admin if needed
    data = {
        "uploader_email": "admin@synapseos.com",
        "role_required": "admin"
    }
    
    with open(file_name, "rb") as f:
        files = {"file": (file_name, f, "text/plain")}
        try:
            response = requests.post(url, files=files, data=data)
            response.raise_for_status()
            result = response.json()
            
            print("\n" + "-"*40)
            print("🏛️ API RESPONSE")
            print("-"*40)
            print(json.dumps(result, indent=2))
            
            if result.get("status") == "autonomous_review_complete":
                print("\n✅ SUCCESS: Autonomous Pipeline Triggered!")
                print(f"Decision: {result.get('decision')}")
                print(f"Report ID: {result.get('report_id')}")
            else:
                print(f"\n⚠️ Status was: {result.get('status')}")
                print("Likely falls back to standard ingestion if reasoning failed.")
            
        except Exception as e:
            print(f"\n❌ API CALL FAILED: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Error Response: {e.response.text}")
    
    # Cleanup
    if os.path.exists(file_name):
        os.remove(file_name)
        
    print("\n" + "="*60)

if __name__ == "__main__":
    # Give the server a moment if it just restarted
    time.sleep(2)
    run_api_demo()
