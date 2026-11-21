import httpx
from jose import jwt

token = jwt.encode({'sub': '6ac90f35018b8b7cc6e3ee1e'}, '9d4e5f2b8a7c6e1d3f0a4b8c7d9e2a1b5c8d7e4f1a2b3c4d5e6f7a8b9c0d1e2f', algorithm='HS256')
res = httpx.get(
    'https://enterprise-knowledge-copilot-fj0z.onrender.com/api/workspaces/6a9a4cf6688bb9d432e4b840/documents',
    headers={'Authorization': f'Bearer {token}'},
    timeout=30.0
)
docs = res.json().get('documents', [])
print(f"Total documents registered: {len(docs)}")
for d in docs:
    fname = d.get('filename', '').encode('ascii', 'replace').decode()
    print(f" - {fname} ({d.get('chunk_count')} chunks)")
