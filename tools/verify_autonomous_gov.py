import requests
import os
from pathlib import Path
import json

def test_autonomous_flow():
    root = Path('c:/SynapseOS')
    artifact_dir = Path('C:/Users/Vedhika/.gemini/antigravity/brain/62a53f7e-16a7-4736-a959-08732904961f')
    image_paths = list(artifact_dir.glob('*test_contract_image*.png'))
    if not image_paths:
        print("❌ Could not find test contract image!")
        return
    image_path = image_paths[0]
    upload_url = "http://127.0.0.1:8000/upload-document"
    
    print(f"🚀 Testing Autonomous Flow with: {image_path.name}")
    
    with open(image_path, "rb") as f:
        files = {"file": (image_path.name, f, "image/png")}
        data = {
            "uploader_email": "admin@synapseos.com",
            "role_required": "admin"
        }
        
        # We need the JWT token if the endpoint requires it. 
        # But looking at main.py, upload-document uses _get_user_from_request which is optional for metadata.
        # However, to be safe, we'll try without first or use a known token.
        
        response = requests.post(upload_url, files=files, data=data)
    print(f"Initial Status Code: {response.status_code}")
    res_data = response.json()
    print(f"Initial Response: {json.dumps(res_data, indent=2)}")
    
    if response.status_code == 200:
        upload_id = res_data.get("upload_id")
        status_url = f"http://127.0.0.1:8000/upload-status/{upload_id}"
        
        print(f"⏳ Polling status for {upload_id}...")
        import time
        for _ in range(30): # Poll for up to 30s
            status_res = requests.get(status_url)
            status_data = status_res.json()
            
            stage = status_data.get("stage", "UNKNOWN")
            details = status_data.get("details", "")
            trace = status_data.get("trace", [])
            
            if trace:
                latest_thought = trace[-1]["message"]
                print(f"💭 AI Thought: {latest_thought}")
            
            print(f"Current Stage: {stage} - {details}")
            
            if status_data.get("status") == "completed":
                print("\n✅ SUCCESS: Autonomous review triggered and completed.")
                result = status_data.get("result", {})
                print(f"Decision: {result.get('status')}")
                print(f"Reason: {result.get('reasoning')}")
                print(f"Report ID: {result.get('report_id')}")
                return
            elif status_data.get("status") == "error":
                print(f"❌ FAILURE: Processing error - {status_data.get('details')}")
                return
            
            time.sleep(1.5)
        print("❌ FAILURE: Polling timed out.")
    else:
        print(f"❌ FAILURE: API Error {response.status_code}")

if __name__ == "__main__":
    test_autonomous_flow()
