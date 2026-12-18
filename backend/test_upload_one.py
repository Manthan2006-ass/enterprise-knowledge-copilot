import os
import requests
from dotenv import load_dotenv
from jose import jwt

load_dotenv()

SECRET_KEY = os.environ["SECRET_KEY"]
USER_ID = os.environ["SEED_USER_ID"]
WORKSPACE_ID = os.environ["SEED_WORKSPACE_ID"]
RENDER_URL = os.getenv("RENDER_URL", "http://localhost:8000").rstrip("/")
token = jwt.encode({"sub": USER_ID}, SECRET_KEY, algorithm="HS256")
folder = os.getenv("TRANSCRIPTS_FOLDER", "./transcripts")

files = [f for f in os.listdir(folder) if f.endswith(".json")]
first_file = files[0]
full_path = os.path.join(folder, first_file)
print("Opening:", full_path.encode("ascii", "replace").decode())

with open(full_path, "rb") as f:
    res = requests.post(
        f"{RENDER_URL}/api/workspaces/{WORKSPACE_ID}/documents/upload-transcript",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("lecture01.json", f, "application/json")},
        timeout=120
    )

print("Status:", res.status_code)
print("Response:", res.text.encode("ascii", "replace").decode())
