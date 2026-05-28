import requests
import os

BASE_URL = "http://localhost:8000"

def populate():
    # 1. Login
    print("Logging in...")
    login_res = requests.post(f"{BASE_URL}/login", json={
        "email": "admin@synapseos.com",
        "password": "admin123"
    })
    if login_res.status_code != 200:
        print(f"Login failed: {login_res.text}")
        return
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Prepare files
    files_to_upload = [
        ("Employee_Handbook_v1.txt", "This is the corporate employee handbook version 1. All employees must follow the rules. Office hours are 9 AM to 5 PM."),
        ("Security_Protocol_2026.txt", "Security protocols for 2026. Access to the main lab is restricted to Level 4 personnel only. Badge swipes are logged."),
    ]

    for filename, content in files_to_upload:
        print(f"Uploading {filename}...")
        with open(filename, "w") as f:
            f.write(content)
        
        with open(filename, "rb") as f:
            upload_res = requests.post(
                f"{BASE_URL}/upload-document",
                headers=headers,
                data={
                    "uploader_email": "admin@synapseos.com",
                    "role_required": "employee"
                },
                files={"file": (filename, f, "text/plain")}
            )
        
        print(f"Result for {filename}: {upload_res.status_code} - {upload_res.json().get('status')}")
        os.remove(filename)

    # 3. Upload a conflicting document to show "Pending"
    filename = "Employee_Handbook_v2.txt"
    content = "This is the corporate employee handbook version 2. Office hours are now 10 AM to 6 PM. This overrides version 1."
    print(f"Uploading conflicting {filename}...")
    with open(filename, "w") as f:
        f.write(content)
    
    # We'll upload this as a regular employee to trigger conflict holding
    # or just as admin and see if it bypasses or not.
    # main.py says if is_admin_upload, it bypasses.
    # So let's login as employee.
    
    emp_login = requests.post(f"{BASE_URL}/login", json={
        "email": "employee@synapseos.com",
        "password": "employee123"
    })
    emp_token = emp_login.json()["access_token"]
    emp_headers = {"Authorization": f"Bearer {emp_token}"}

    with open(filename, "rb") as f:
        upload_res = requests.post(
            f"{BASE_URL}/upload-document",
            headers=emp_headers,
            data={
                "uploader_email": "employee@synapseos.com",
                "role_required": "employee"
            },
            files={"file": (filename, f, "text/plain")}
        )
    
    print(f"Result for {filename} (Employee): {upload_res.status_code} - {upload_res.json().get('status')}")
    os.remove(filename)

if __name__ == "__main__":
    populate()
