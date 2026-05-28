import urllib.request
import json

data = json.dumps({"query": "What are the policies covered?", "user_role": "employee"}).encode()
req = urllib.request.Request("http://127.0.0.1:8000/search", data=data, headers={"Content-Type": "application/json"})
resp = urllib.request.urlopen(req)
result = json.loads(resp.read())
print(f"Status: {result['status']}")
print(f"Answer: {result['answer'][:500]}")
print(f"Sources: {len(result.get('sources', []))}")
for s in result.get("sources", []):
    print(f"  - {s.get('file_name', 'unknown')}")
