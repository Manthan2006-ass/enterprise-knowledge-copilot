import os
import json
import shutil
import time
import chromadb
from chromadb.utils import embedding_functions

FOLDER = r"D:\MANTHAN\2nd year\PROJECTS\ragpronew\newjsons"
WORKSPACE_ID = "6a9a4cf6688bb9d432e4b840"  # CampusX GenAI Playlist
DB_PATH = "./chroma_db"

def main():
    print("Initializing ChromaDB with DefaultEmbeddingFunction (all-MiniLM-L6-v2)...")
    ef = embedding_functions.DefaultEmbeddingFunction()
    
    # Clean fresh directory
    if os.path.exists(DB_PATH):
        shutil.rmtree(DB_PATH)
        
    client = chromadb.PersistentClient(path=DB_PATH)
    col = client.get_or_create_collection(
        name="workspace_documents",
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"}
    )
    
    entries = sorted([e for e in os.scandir(FOLDER) if e.name.endswith(".json")], key=lambda x: x.name)
    print(f"Found {len(entries)} transcript files to embed...")
    
    total_chunks = 0
    t0 = time.time()
    
    for idx, entry in enumerate(entries, 1):
        with open(entry.path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        chunks = data.get("chunks", [])
        if not chunks:
            continue
            
        docs, metas, ids = [], [], []
        for i, chunk in enumerate(chunks):
            txt = (chunk.get("text") or "").strip()
            if not txt:
                continue
            docs.append(txt)
            metas.append({
                "workspace_id": WORKSPACE_ID,
                "user_id": "6ac90f35018b8b7cc6e3ee1e",
                "source": chunk.get("title", entry.name),
                "video_number": str(chunk.get("number", idx)),
                "video_title": str(chunk.get("title", entry.name)),
                "start_time": float(chunk.get("start", 0)),
                "end_time": float(chunk.get("end", 0)),
                "chunk_index": i,
            })
            ids.append(f"campusx_{idx}_{i}")
            
        # Add in batches of 50
        for b in range(0, len(docs), 50):
            col.add(
                documents=docs[b:b+50],
                metadatas=metas[b:b+50],
                ids=ids[b:b+50]
            )
            
        total_chunks += len(docs)
        safe_name = entry.name[:35].encode("ascii", "replace").decode()
        print(f"[{idx}/21] Indexed {len(docs)} chunks from {safe_name}")
        
    elapsed = round(time.time() - t0, 2)
    print(f"\nDONE! Indexed {total_chunks} total chunks in {elapsed}s.")
    
    # Test query
    print("\nTesting Query: 'What are chains in LangChain?'")
    results = col.query(query_texts=["What are chains in LangChain?"], n_results=2, where={"workspace_id": WORKSPACE_ID})
    for doc, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        print(f" -> Distance: {round(dist, 4)} | Source: Lecture {meta['video_number']} at {meta['start_time']}s")
        print(f"    Excerpt: {doc[:120]}...\n")

if __name__ == "__main__":
    main()
