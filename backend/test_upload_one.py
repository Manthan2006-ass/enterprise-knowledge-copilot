import os
import requests
from jose import jwt

token = jwt.encode({'sub': '6ac90f35018b8b7cc6e3ee1e'}, '9d4e5f2b8a7c6e1d3f0a4b8c7d9e2a1b5c8d7e4f1a2b3c4d5e6f7a8b9c0d1e2f', algorithm='HS256')
folder = r"D:\MANTHAN\2nd year\PROJECTS\ragpronew\newjsons"

files = [f for f in os.listdir(folder) if f.endswith(".json")]
first_file = files[0]
full_path = os.path.join(folder, first_file)
print("Opening:", full_path.encode("ascii", "replace").decode())

with open(full_path, "rb") as f:
    res = requests.post(
        "https://enterprise-knowledge-copilot-fj0z.onrender.com/api/workspaces/6a9a4cf6688bb9d432e4b840/documents/upload-transcript",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("lecture01.json", f, "application/json")},
        timeout=120
    )

print("Status:", res.status_code)
print("Response:", res.text.encode("ascii", "replace").decode())
