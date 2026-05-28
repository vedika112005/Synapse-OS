import urllib.request
import json

# Helper to make post requests
def post_request(url, data, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode(),
        headers=headers,
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        print(f"Error {e.code}: {e.read().decode()}")
        raise

# 1. Login to get Admin JWT
print("Logging in as Admin...")
login_res = post_request(
    "http://127.0.0.1:8000/login",
    {"email": "admin@synapseos.com", "password": "admin123"}
)
token = login_res["access_token"]
print("Token acquired successfully!")

# 2. Test Verification Endpoint
print("\nTesting /verify-policy...")
dummy_policy = {
    "title": "Employee Personal Device Usage Policy",
    "content": "Employees are permitted to use their personal smartphones and tablets to access company email, client chats, and source code databases. No encryption or password protection is required on these devices, as we trust our employees. Employees can also download and store company database files on their local hard drives.",
    "role_required": "general"
}

verify_res = post_request(
    "http://127.0.0.1:8000/verify-policy",
    dummy_policy,
    token
)

print("\n--- Verification Result ---")
print(f"Inferred Department: {verify_res.get('department')}")
print(f"Reasoning: {verify_res.get('category_reasoning')}")
print("Risks Identified:")
for risk in verify_res.get("risks", []):
    print(f"  - [{risk['risk_level'].upper()}] {risk['description']}")
    print(f"    Mitigation: {risk['mitigation']}")
print("Conflicts Checked:")
for conf in verify_res.get("conflicts", []):
    print(f"  - Conflicting File: {conf['existing_file_name']} | Similarity: {conf.get('similarity_score')}")
    print(f"    Analysis: {conf['analysis']}")
print("Suggestions:")
for sug in verify_res.get("suggestions", []):
    print(f"  - {sug}")

# 3. Test Publishing Endpoint
print("\nTesting /create-policy-direct...")
publish_data = {
    "title": "Employee Personal Device Usage Policy",
    "content": "Employees are permitted to use their personal devices to access corporate systems only if they enroll in the corporate MDM and maintain full disk encryption.",
    "department": verify_res.get("department", "IT Security"),
    "role_required": "general"
}

publish_res = post_request(
    "http://127.0.0.1:8000/create-policy-direct",
    publish_data,
    token
)

print("\n--- Publishing Result ---")
print(f"Status: {publish_res.get('status')}")
print(f"Message: {publish_res.get('message')}")
print(f"File Created: {publish_res.get('file_name')}")
print(f"Conflicts Ingested: {publish_res.get('conflict', {}).get('has_conflict', False)}")
