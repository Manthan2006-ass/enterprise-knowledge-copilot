import os
import asyncio
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime, timezone

load_dotenv()

ATLAS_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
WORKSPACE_ID = "6a9a4cf6688bb9d432e4b840"
USER_ID = "6ac90f35018b8b7cc6e3ee1e"

lecture_titles = [
    ("Lecture 01 - GenAI Roadmap for Beginners", 31),
    ("Lecture 02 - Generative AI using LangChain", 11),
    ("Lecture 03 - Introduction to LangChain", 22),
    ("Lecture 04 - LangChain Components", 33),
    ("Lecture 05 - LangChain Models Tutorial", 96),
    ("Lecture 06 - Prompts in LangChain", 70),
    ("Lecture 07 - Structured Output in LangChain", 17),
    ("Lecture 08 - Output Parsers in LangChain", 53),
    ("Lecture 09 - Chains in LangChain", 52),
    ("Lecture 10 - What are Runnables in LangChain", 76),
    ("Lecture 11 - LangChain Runnables Part 2", 40),
    ("Lecture 12 - Document Loaders in LangChain", 28),
    ("Lecture 13 - Text Splitters in LangChain", 41),
    ("Lecture 14 - Vector Stores in LangChain", 46),
    ("Lecture 15 - Retrievers in LangChain", 50),
    ("Lecture 16 - Retrieval Augmented Generation (RAG)", 53),
    ("Lecture 17 - YouTube Chatbot using LangChain", 25),
    ("Lecture 18 - Tools in LangChain", 78),
    ("Lecture 19 - Tool Calling in LangChain", 27),
    ("Lecture 20 - Building End-to-End AI Agent", 49),
    ("Lecture 21 - Ollama Masterclass", 4),
]

async def sync():
    client = AsyncIOMotorClient(ATLAS_URI)
    db = client["enterprise_copilot_db"]
    
    # Remove old documents for this workspace
    del_res = await db.documents.delete_many({"workspace_id": WORKSPACE_ID})
    print(f"Removed {del_res.deleted_count} old document records.")
    
    # Insert the clean 21 lectures
    docs_to_insert = []
    for idx, (title, chunk_cnt) in enumerate(lecture_titles, 1):
        docs_to_insert.append({
            "workspace_id": WORKSPACE_ID,
            "user_id": USER_ID,
            "filename": f"{title}.json",
            "chunk_count": chunk_cnt,
            "doc_id": f"campusx_lec_{idx}",
            "has_timestamps": True,
            "uploaded_at": datetime.now(timezone.utc),
        })
    await db.documents.insert_many(docs_to_insert)
    print(f"Inserted {len(docs_to_insert)} clean lecture records in Atlas!")

if __name__ == "__main__":
    asyncio.run(sync())
