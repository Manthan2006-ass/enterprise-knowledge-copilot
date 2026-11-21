import os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv()
db = MongoClient(os.getenv("MONGO_URI"))[os.getenv("DB_NAME")]
rows = list(db.chunks.aggregate([
    {"$match": {"workspace_id": "6a9a4cf6688bb9d432e4b840"}},
    {"$group": {"_id": "$video_number", "chunks": {"$sum": 1}, "uploads": {"$addToSet": "$doc_id"}}},
    {"$sort": {"_id": 1}},
]))
for r in rows:
    print(r["_id"], r["chunks"], "chunks,", len(r["uploads"]), "upload(s)")
print("lectures found:", len(rows))