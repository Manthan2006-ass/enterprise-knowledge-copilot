import asyncio
import json
import re
import time
from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from auth import get_current_user, to_object_id
from database import db
from embedding_utils import embed_query
from llm_provider import chat_completion_stream, chat_completion_sync

router = APIRouter(prefix="/api/chat", tags=["chat"])

PRONOUNS = {"it", "this", "that", "these", "those", "they", "them", "he", "she", "his", "her"}


def needs_condensation(query: str) -> bool:
    """Returns True only if the user query contains ambiguous pronouns or shorthand tokens."""
    tokens = set(re.findall(r"[a-z]+", query.lower()))
    return bool(tokens & PRONOUNS) or len(tokens) <= 3


def condense_query(question: str, history: list[dict]) -> str:
    """Rewrites a follow-up query using chat history into a standalone search phrase."""
    history_str = ""
    for msg in history[-4:]:
        role = "User" if msg.get("role") == "user" else "Assistant"
        history_str += f"{role}: {msg.get('content', '')}\n"

    condense_prompt = (
        "Given the following chat history and a follow-up question, rephrase the "
        "follow-up question to be a standalone question that includes all relevant context.\n\n"
        f"Chat History:\n{history_str}\n"
        f"Follow-up Question: {question}\n\n"
        "Standalone Question:"
    )
    
    messages = [{"role": "user", "content": condense_prompt}]
    return chat_completion_sync(messages, temperature=0.0)


class StreamChatPayload(BaseModel):
    workspace_id: str | None = None
    thread_id: str
    question: str = Field(..., min_length=1)


@router.post("/stream")
async def stream_chat(
    payload: StreamChatPayload,
    user_id: str = Depends(get_current_user)
):
    # ---- TIMER: start ----
    t0 = time.perf_counter()
    t = t0

    def lap(label: str):
        nonlocal t
        now = time.perf_counter()
        print(f"[TIMER] {label}: {now - t:.2f}s (total {now - t0:.2f}s)")
        t = now

    thread_oid = to_object_id(payload.thread_id, "thread_id")

    # Ownership check — thread must exist and belong to the calling user
    thread = await db.threads.find_one({"_id": thread_oid, "user_id": user_id})
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")

    # Fetch last 10 messages from thread history
    recent = await db.messages.find({"thread_id": str(thread_oid)}).sort("created_at", -1).to_list(10)
    history_docs = list(reversed(recent))
    lap("load history")

    # Determine whether this is a workspace (RAG) chat or a normal general chat
    is_workspace_chat = bool(payload.workspace_id and payload.workspace_id != "null")

    if not is_workspace_chat:
        # ── Normal Chat: Direct LLM with multi-turn conversation memory ───────
        system_prompt = (
            "You are a helpful, knowledgeable, and polite AI assistant. "
            "Answer the user's questions clearly, accurately, and thoroughly."
        )
        messages = [{"role": "system", "content": system_prompt}]
        for msg in history_docs:
            role = msg.get("role")
            content = msg.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": payload.question})
        lap("build normal messages")
    else:
        # ── Workspace Chat: RAG with MongoDB Atlas Vector Search ──────────────
        ws_query = {"$or": [{"user_id": user_id}, {"is_public": True}]}
        try:
            ws_oid = ObjectId(payload.workspace_id)
            ws_query["_id"] = {"$in": [ws_oid, payload.workspace_id]}
        except Exception:
            ws_query["_id"] = payload.workspace_id

        workspace = await db.workspaces.find_one(ws_query)
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")

        # CONDITIONAL PRONOUN ROUTER
        if history_docs and needs_condensation(payload.question):
            search_query = await asyncio.to_thread(condense_query, payload.question, history_docs)
            lap("condense (LLM call)")
            query_vector = await asyncio.to_thread(embed_query, search_query)
        else:
            query_vector = await asyncio.to_thread(embed_query, payload.question)
        lap("embed query")

        pipeline = [
            {
                "$vectorSearch": {
                    "index": "vector_index",
                    "path": "embedding",
                    "queryVector": query_vector,
                    "numCandidates": 50,
                    "limit": 5,
                    "filter": {"workspace_id": payload.workspace_id}
                }
            },
            {
                "$project": {
                    "text": 1,
                    "video_number": 1,
                    "video_title": 1,
                    "source": 1,
                    "lecture_number": 1,
                    "start_time": 1,
                    "end_time": 1,
                    "has_timestamps": 1,
                    "score": {"$meta": "vectorSearchScore"}
                }
            }
        ]

        try:
            chunks = await db.chunks.aggregate(pipeline).to_list(5)
        except Exception as e:
            print(f"[chat.py] Vector search warning: {e}")
            chunks = []
        lap("vector search")

        # Determine whether chunks are timestamped video transcripts or standard enterprise documents
        has_video_chunks = any(
            bool(c.get("has_timestamps") or c.get("video_number") or c.get("start_time"))
            for c in chunks
        )

        context_str = ""
        if has_video_chunks:
            for c in chunks:
                raw_lec = c.get("video_number") or c.get("lecture_number") or ""
                try:
                    lec = f"{int(raw_lec):02d}"
                except (ValueError, TypeError):
                    lec = str(raw_lec) if raw_lec else "01"

                start = c.get("start_time", 0)
                mins, secs = divmod(int(start), 60)
                time_str = f"{mins:02d}:{secs:02d}"
                context_str += f"[Lecture {lec} at {time_str}] {c.get('text', '')}\n\n"

            system_prompt = (
                "You are an AI teaching and knowledge assistant grounded in course and lecture recordings.\n"
                "Follow these response rules:\n"
                "1. DOCUMENT/LECTURE PRIORITY: If the question can be answered using the provided lecture context below, "
                "answer thoroughly and ALWAYS cite source timestamps inline using the exact format [Lecture XX at MM:SS] "
                "(for example: [Lecture 19 at 11:30]). Never use 'Lecture N/A'.\n"
                "2. GENERAL KNOWLEDGE FALLBACK: If the question is about general knowledge, world facts, coding, or greetings "
                "that are NOT covered in the recordings, answer it helpfully and accurately using your general knowledge, "
                "briefly mentioning that this is from general knowledge rather than the lecture transcripts.\n\n"
                f"Context:\n{context_str}"
            )
        else:
            for c in chunks:
                source = c.get("source") or "Document"
                context_str += f"[Source: {source}] {c.get('text', '')}\n\n"

            system_prompt = (
                "You are an intelligent enterprise knowledge assistant.\n"
                "Follow these response rules:\n"
                "1. DOCUMENT PRIORITY: If the user's question can be answered using the provided document excerpts below, "
                "ground your answer in the context and ALWAYS cite the source filename inline using [Source: filename] "
                "(for example: [Source: handbook.pdf]).\n"
                "2. GENERAL KNOWLEDGE FALLBACK: If the user's question asks about general knowledge, greetings, coding, or world facts "
                "that are NOT mentioned in the documents, answer helpfully and accurately using your general knowledge, "
                "briefly mentioning that this information is from general knowledge rather than the uploaded workspace documents.\n\n"
                f"Context:\n{context_str}"
            )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": payload.question}
        ]

    # SPEED-UP: save the user message in the background instead of waiting for it.
    asyncio.ensure_future(db.messages.insert_one({
        "thread_id": str(thread_oid),
        "user_id": user_id,
        "role": "user",
        "content": payload.question,
        "created_at": datetime.now(timezone.utc)
    }))
    lap("save user message (background)")

    async def event_generator():
        full_assistant_reply = ""
        first = True
        # FIX: pull tokens from the sync generator in a worker thread so the
        # event loop (and other users' requests) is never blocked while streaming.
        stream_iter = await asyncio.to_thread(
            lambda: iter(chat_completion_stream(messages, temperature=0.0))
        )
        _done = object()
        while True:
            token = await asyncio.to_thread(next, stream_iter, _done)
            if token is _done:
                break
            if first:
                lap("LLM first token")
                first = False
            full_assistant_reply += token
            # FIX: frontend (api.js) expects JSON events like {"token": "..."}
            yield f"data: {json.dumps({'token': token})}\n\n"
        lap("LLM full answer")
        # FIX: frontend only finishes the message when it receives {"done": true}
        yield f"data: {json.dumps({'done': True})}\n\n"

        # Save assistant message to MongoDB upon completion
        await db.messages.insert_one({
            "thread_id": str(thread_oid),
            "user_id": user_id,
            "role": "assistant",
            "content": full_assistant_reply,
            "created_at": datetime.now(timezone.utc)
        })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )