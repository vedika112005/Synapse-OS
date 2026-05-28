import os
import sys
from pathlib import Path

# Fix for Pydantic v2 extra_forbidden errors caused by conflicting .env variables
for key in ["DRIVE_SERVICE_ACCOUNT_PATH", "NEO4J_USER", "DRIVE_UPLOAD_FOLDER_ID"]:
    if key in os.environ:
        del os.environ[key]

# Add src to path
sys.path.append(str(Path(__file__).resolve().parents[1] / "apps" / "api" / "src"))

from synapse_api.services.contract_service import autonomous_contract_review

# Sample Contract Templates for Batch Ingestion
CONTRACT_TEMPLATES = [
    {
        "title": "Vendor Master Agreement 2024 - {id}",
        "content": "This Vendor Master Agreement ('Agreement') is entered into as of {date}, by and between SynapseOS ('Company') and Global Logistics Corp ('Vendor'). The Vendor shall provide shipping and logistics services as described in the Statement of Work. LIABILITY: Vendor's liability for any breach of this agreement shall be limited to $50,000. TERMINATION: Either party may terminate this agreement with 30 days written notice."
    },
    {
        "title": "Software License Agreement - {id}",
        "content": "This Software License Agreement ('Agreement') grants SynapseOS a non-exclusive, non-transferable license to use the 'NeuralStream' software package. LICENSE FEE: $12,000 per annum. SUPPORT: Vendor provides 24/7 technical support with a response time of 4 hours. DATA PRIVACY: Vendor shall comply with all GDPR and CCPA regulations regarding data processed through the software."
    },
    {
        "title": "Office Lease Agreement - {id}",
        "content": "This Lease Agreement ('Lease') is for the premises located at 404 Silicon Way, Floor 12. TERM: 5 years starting {date}. RENT: $8,500 per month. MAINTENANCE: Landlord is responsible for structural maintenance and HVAC systems. TENANT IMPROVEMENTS: Any structural changes require prior written approval from the Landlord."
    }
]

def run_batch_ingestion(count: int = 60):
    print(f"🚀 Starting Batch Ingestion of {count} Historical Contracts...")
    
    for i in range(count):
        template = CONTRACT_TEMPLATES[i % len(CONTRACT_TEMPLATES)]
        date_str = (Path(__file__).resolve().parents[0] / "dummy").name # Just a placeholder for variety
        title = template["title"].format(id=i+1)
        content = template["content"].format(date="2024-01-01", id=i+1)
        
        try:
            res = autonomous_contract_review(title, content, "admin@synapseos.ia")
            print(f"✅ Ingested: {title} | Status: {res['status']}")
        except Exception as e:
            print(f"❌ Failed: {title} | Error: {e}")

if __name__ == "__main__":
    # Ensure environment variables are set (like GROQ_API_KEY)
    if not os.getenv("GROQ_API_KEY"):
        print("⚠️ Warning: GROQ_API_KEY not found. Results may be limited.")
    
    run_batch_ingestion(60)
