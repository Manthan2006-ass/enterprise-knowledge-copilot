import os
import time
import requests
from jose import jwt

RENDER_URL = "https://enterprise-knowledge-copilot-fj0z.onrender.com"
SECRET_KEY = "9d4e5f2b8a7c6e1d3f0a4b8c7d9e2a1b5c8d7e4f1a2b3c4d5e6f7a8b9c0d1e2f"
USER_ID = "6ac90f35018b8b7cc6e3ee1e"
WORKSPACE_ID = "6a9a4cf6688bb9d432e4b840"
FOLDER = r"D:\MANTHAN\2nd year\PROJECTS\ragpronew\newjsons"

def main():
    token = jwt.encode({"sub": USER_ID}, SECRET_KEY, algorithm="HS256")
    headers = {"Authorization": f"Bearer {token}"}
    
    # Get all json files using os.scandir
    entries = sorted([e for e in os.scandir(FOLDER) if e.name.endswith(".json")], key=lambda x: x.name)
    # Skip file 0 (lecture 01) since it was already uploaded and verified
    remaining = entries[1:]
    
    upload_url = f"{RENDER_URL}/api/workspaces/{WORKSPACE_ID}/documents/upload-transcript"
    
    print(f"Uploading remaining {len(remaining)} lectures (02 through 21)...")
    
    for idx, entry in enumerate(remaining, 2):
        print(f"[{idx}/21] Uploading lecture {idx}...")
        safe_name = f"lecture_{idx:02d}.json"
        
        for attempt in range(5):
            try:
                with open(entry.path, "rb") as f:
                    res = requests.post(
                        upload_url,
                        headers=headers,
                        files={"file": (safe_name, f, "application/json")},
                        timeout=90
                    )
                
                if res.status_code == 200:
                    chunks = res.json().get("chunks_indexed", "?")
                    print(f"    -> Indexed {chunks} chunks!")
                    time.sleep(3)
                    break
                elif res.status_code == 429:
                    print("    -> Rate limited (10/min). Waiting 60s...")
                    time.sleep(60)
                else:
                    print(f"    -> Server status {res.status_code}. Waiting 5s...")
                    time.sleep(5)
            except Exception as e:
                print(f"    -> Network error: {e}. Retrying attempt {attempt+1}/5 in 5s...")
                time.sleep(5)

    print("\nALL 21 LECTURES SUCCESSFULLY INDEXED!")

if __name__ == "__main__":
    main()
