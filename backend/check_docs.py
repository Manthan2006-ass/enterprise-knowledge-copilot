import os
import httpx
from dotenv import load_dotenv
from jose import jwt

load_dotenv()

SECRET_KEY = os.environ["SECRET_KEY"]
USER_ID = os.environ["SEED_USER_ID"]
WORKSPACE_ID = os.environ["SEED_WORKSPACE_ID"]
RENDER_URL = os.getenv("RENDER_URL", "http://localhost:8000").rstrip("/")

token = jwt.encode({"sub": USER_ID}, SECRET_KEY, algorithm="HS256")
res = httpx.get(
    f"{RENDER_URL}/api/workspaces/{WORKSPACE_ID}/documents",
    headers={"Authorization": f"Bearer {token}"},
    timeout=30.0
)
docs = res.json().get('documents', [])
print(f"Total documents registered: {len(docs)}")
for d in docs:
    fname = d.get('filename', '').encode('ascii', 'replace').decode()
    print(f" - {fname} ({d.get('chunk_count')} chunks)")
