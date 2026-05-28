import os
import requests
import time

FOLDER = "c:/SynapseOS/Policies and contracts"
API_URL = "http://localhost:8000/upload-document"

def main():
    if not os.path.exists(FOLDER):
        print("Folder not found.")
        return
        
    for fname in os.listdir(FOLDER):
        path = os.path.join(FOLDER, fname)
        if os.path.isfile(path) and not fname.startswith("."):
            print(f"Uploading {fname}...")
            with open(path, "rb") as f:
                files = {"file": (fname, f, "application/octet-stream")}
                data = {"uploader_email": "admin@synapseos.com", "role_required": "general"}
                try:
                    resp = requests.post(API_URL, files=files, data=data)
                    print(f"  -> {resp.status_code}: {resp.json()}")
                    time.sleep(2) # brief pause to allow backend ingestion background queue
                except Exception as e:
                    print(f"  -> Error: {e}")

if __name__ == "__main__":
    main()
